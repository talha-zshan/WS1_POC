"""Unit tests for POST /api/chat (D14-b).

The chat endpoint drives the pipeline and, when the deep agent pauses, surfaces
a structured plan card so the UI can render it with an Approve button. Everything
runs offline: the pipeline is wired with a fake LLM client (the deep path plans
with DEFAULT_PLAN_JSON and executes the researcher + synthesis on canned text).
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.pipeline import Pipeline
from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan
from chatbot.web.app import create_app
from chatbot.web.chat import ChatService
from tests.helpers import make_principal

MakePipeline = Callable[..., tuple[Pipeline, Path]]


def _client(make_pipeline: MakePipeline, *, route: str) -> TestClient:
    pipeline, root = make_pipeline(route=route)
    service = ChatService(
        pipeline=pipeline,
        conversation_store=ConversationStore(root / "conversations"),
        plan_store=PlanStore(root / "plans"),
        principal=make_principal(),
    )
    return TestClient(create_app(chat_service=service))


def _post(client: TestClient, conversation_id: str, message: str) -> dict:
    response = client.post(
        "/api/chat", json={"conversation_id": conversation_id, "message": message}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_fast_message_replies_idle_with_no_plan(make_pipeline: MakePipeline) -> None:
    client = _client(make_pipeline, route="fast")
    body = _post(client, "c-1", "why am I getting this error?")
    assert body["response"]
    assert body["trace_id"]
    assert body["state"] == "idle"
    assert body["plan"] is None
    assert body["awaiting_approval"] is False


def test_deep_request_returns_a_plan_card_awaiting_approval(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="deep")
    body = _post(client, "c-1", "plan and run a big migration")
    assert body["state"] == "awaiting_input"
    assert body["awaiting_approval"] is True
    assert body["pending_plan_id"]
    plan = body["plan"]
    assert plan is not None
    assert plan["plan_id"] == body["pending_plan_id"]
    assert plan["summary"]
    assert plan["steps"], "the plan card must carry the steps to render"


def test_plan_steps_expose_agent_task_and_dependencies(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="deep")
    step = _post(client, "c-1", "plan a migration")["plan"]["steps"][0]
    assert set(step) == {"id", "agent", "task", "required", "depends_on"}
    assert step["agent"]
    assert step["task"]


def test_approving_resumes_the_plan_and_completes(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="deep")
    _post(client, "c-1", "plan a migration")
    # any next message on a paused conversation IS the approval (continuation).
    body = _post(client, "c-1", "looks good, go ahead")
    assert body["state"] == "idle"
    assert body["plan"] is None
    assert body["pending_plan_id"] is None
    assert body["awaiting_approval"] is False
    assert body["response"]


def test_unsafe_conversation_id_is_rejected(make_pipeline: MakePipeline) -> None:
    # the id becomes a filename in the stores; a traversal id must never reach
    # the filesystem — the boundary rejects it with 422, not a 500.
    client = _client(make_pipeline, route="fast")
    response = client.post(
        "/api/chat", json={"conversation_id": "../../etc/passwd", "message": "hi"}
    )
    assert response.status_code == 422


def test_overlong_conversation_id_is_rejected(make_pipeline: MakePipeline) -> None:
    # an unbounded all-alnum id passes the charset guard but would blow the OS
    # path limit at write time — the length cap rejects it at the boundary.
    client = _client(make_pipeline, route="fast")
    response = client.post(
        "/api/chat", json={"conversation_id": "a" * 200, "message": "hi"}
    )
    assert response.status_code == 422


def _stream_frames(
    client: TestClient, conversation_id: str, message: str
) -> list[dict]:
    """POST to the SSE stream and collect the parsed `data:` frames."""
    frames: list[dict] = []
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"conversation_id": conversation_id, "message": message},
    ) as response:
        assert response.status_code == 200, response.read()
        assert "text/event-stream" in response.headers["content-type"]
        for line in response.iter_lines():
            if line.startswith("data: "):
                frames.append(json.loads(line[len("data: ") :]))
    return frames


def test_stream_of_a_fast_turn_shows_activity_then_a_result(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="fast")
    frames = _stream_frames(client, "c-1", "why the error?")
    # even the single-call fast path emits a 'thinking' milestone so the UI
    # isn't blank, then the final result frame
    assert frames[0] == {"type": "progress", "kind": "thinking"}
    assert frames[-1]["type"] == "result"
    assert frames[-1]["data"]["state"] == "idle"
    assert frames[-1]["data"]["plan"] is None


def test_stream_of_a_deep_turn_emits_progress_then_result(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="deep")
    frames = _stream_frames(client, "c-1", "plan a migration")
    types = [f["type"] for f in frames]
    # the deep propose turn streams a plan_proposed milestone, then the result
    assert "progress" in types
    assert types[-1] == "result"
    progress = [f for f in frames if f["type"] == "progress"]
    assert progress[0]["kind"] == "plan_proposed"
    result = frames[-1]["data"]
    assert result["awaiting_approval"] is True
    assert result["plan"]["steps"]


def test_stream_rejects_an_unsafe_conversation_id(
    make_pipeline: MakePipeline,
) -> None:
    client = _client(make_pipeline, route="fast")
    response = client.post(
        "/api/chat/stream",
        json={"conversation_id": "../../etc/passwd", "message": "hi"},
    )
    assert response.status_code == 422


class _BrokenPlanStore(PlanStore):
    """A plan store whose reads fail — stands in for a corrupt plan file."""

    def get(self, plan_id: str) -> StoredPlan | None:
        raise ValueError(f"corrupt plan file for {plan_id}")


def test_a_failed_plan_reload_degrades_instead_of_500(
    make_pipeline: MakePipeline,
) -> None:
    # The deep agent pauses and the pipeline persists the plan fine, but the
    # web layer's reload of it fails (corrupt file). The turn already ran, so we
    # degrade — no plan card, not awaiting — rather than 500 the response.
    pipeline, root = make_pipeline(route="deep")
    service = ChatService(
        pipeline=pipeline,
        conversation_store=ConversationStore(root / "conversations"),
        plan_store=_BrokenPlanStore(root / "plans"),
        principal=make_principal(),
    )
    client = TestClient(create_app(chat_service=service))
    body = _post(client, "c-1", "plan a migration")
    assert body["state"] == "awaiting_input"  # the conversation still paused
    assert body["plan"] is None  # but the plan couldn't be rendered
    assert body["awaiting_approval"] is False
    assert body["response"]
