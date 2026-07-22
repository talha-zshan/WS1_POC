"""Unit tests for GET /api/conversations[/{id}] — the recents/history read API.

Offline: a ConversationStore + PlanStore over tmp dirs, seeded directly, behind a
TestClient. Confirms the recents list (recency order, preview, count), the
single-conversation load (including resolving a paused conversation's plan), and
the corrupt-file / 404 / 422 boundaries.
"""
from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from chatbot.core.conversation import Conversation, Message
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState
from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan, StoredStep
from chatbot.web.app import create_app
from chatbot.web.conversations import ConversationService


def _client(tmp_path: Path) -> tuple[TestClient, ConversationStore, PlanStore]:
    store = ConversationStore(tmp_path / "conversations")
    plans = PlanStore(tmp_path / "plans")
    service = ConversationService(store=store, plan_store=plans)
    return TestClient(create_app(conversation_service=service)), store, plans


def _save(store: ConversationStore, cid: str, *turns: tuple[str, str]) -> None:
    conversation = Conversation(conversation_id=cid)
    for role, content in turns:
        conversation = conversation.add_message(Message(role=role, content=content))
    store.save(conversation)


def test_empty_store_lists_nothing(tmp_path: Path) -> None:
    client, _, _ = _client(tmp_path)
    assert client.get("/api/conversations").json() == {"conversations": []}


def test_list_orders_by_recency_with_preview_and_count(tmp_path: Path) -> None:
    client, store, _ = _client(tmp_path)
    _save(store, "chat-old", ("user", "the older one"), ("assistant", "ok"))
    time.sleep(0.01)  # ensure a distinct mtime
    _save(store, "chat-new", ("user", "the newer one"))

    listing = client.get("/api/conversations").json()["conversations"]
    assert [c["id"] for c in listing] == ["chat-new", "chat-old"]  # newest first
    assert listing[0]["preview"] == "the newer one"
    assert listing[1]["message_count"] == 2


def test_preview_falls_back_when_no_user_message(tmp_path: Path) -> None:
    client, store, _ = _client(tmp_path)
    _save(store, "chat-x", ("assistant", "hello"))  # no user turn
    assert client.get("/api/conversations").json()["conversations"][0][
        "preview"
    ] == "New conversation"


def test_list_skips_a_malformed_file_instead_of_500(tmp_path: Path) -> None:
    # valid JSON but the wrong shape (missing keys) — a plausible partial-write /
    # schema-drift corruption. It must be skipped, not take down the whole list.
    client, store, _ = _client(tmp_path)
    _save(store, "chat-good", ("user", "hi"))
    (tmp_path / "conversations" / "chat-bad.json").write_text(
        '{"conversation_id": "chat-bad"}', encoding="utf-8"
    )
    listing = client.get("/api/conversations")
    assert listing.status_code == 200
    assert [c["id"] for c in listing.json()["conversations"]] == ["chat-good"]


def test_get_returns_the_full_history(tmp_path: Path) -> None:
    client, store, _ = _client(tmp_path)
    _save(store, "chat-1", ("user", "hi"), ("assistant", "hello there"))
    body = client.get("/api/conversations/chat-1").json()
    assert body["conversation_id"] == "chat-1"
    assert body["state"] == "idle"
    assert body["plan"] is None
    assert body["awaiting_approval"] is False
    assert body["messages"] == [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello there"},
    ]


def test_get_resolves_the_plan_for_a_paused_conversation(tmp_path: Path) -> None:
    client, store, plans = _client(tmp_path)
    plans.save(
        StoredPlan(
            plan_id="plan-1",
            conversation_id="chat-paused",
            created_at_turn=1,
            status="proposed",
            summary="do the migration",
            steps=(
                StoredStep(
                    id=1,
                    agent="researcher",
                    task="read the repo",
                    required=True,
                    depends_on=(),
                ),
            ),
        )
    )
    store.save(
        Conversation(
            conversation_id="chat-paused",
            state=ConversationState.AWAITING_INPUT,
            history=(Message(role="user", content="plan it"),),
            pending_plan_id="plan-1",
        )
    )
    body = client.get("/api/conversations/chat-paused").json()
    assert body["awaiting_approval"] is True
    assert body["plan"]["plan_id"] == "plan-1"
    assert body["plan"]["summary"] == "do the migration"
    assert body["plan"]["steps"][0]["agent"] == "researcher"


def test_get_corrupt_conversation_degrades_to_404(tmp_path: Path) -> None:
    client, _, _ = _client(tmp_path)
    (tmp_path / "conversations").mkdir(parents=True, exist_ok=True)
    (tmp_path / "conversations" / "chat-bad.json").write_text(
        '{"conversation_id": "chat-bad"}', encoding="utf-8"
    )
    assert client.get("/api/conversations/chat-bad").status_code == 404


def test_get_unknown_conversation_is_404(tmp_path: Path) -> None:
    client, _, _ = _client(tmp_path)
    assert client.get("/api/conversations/chat-missing").status_code == 404


def test_get_invalid_id_is_422(tmp_path: Path) -> None:
    # a dot is disallowed by validate_identifier but is still a single path
    # segment, so it reaches the handler and is rejected at the boundary (422).
    client, _, _ = _client(tmp_path)
    assert client.get("/api/conversations/bad.id").status_code == 422
