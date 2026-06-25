"""Integration tests for the pipeline orchestration and trace guarantees."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

from chatbot.core.conversation import Conversation
from chatbot.core.conversation_agent import ConversationAgent
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.dispatcher import Dispatcher
from chatbot.core.pipeline import Pipeline, build_pipeline
from chatbot.core.registries import StrategyRegistry
from chatbot.core.router import RouteDecision, Router
from chatbot.core.state import ConversationState
from chatbot.strategies.base import StrategyContext, StrategyResult
from chatbot.tracing.schema import Principal
from chatbot.tracing.store import TraceStore
from tests.helpers import (
    CANNED_ANSWER,
    FakeLLMClient,
    build_fast_strategy,
    build_skill_registry,
)

MakePipeline = Callable[..., tuple[Pipeline, Path]]

_TEN_MB = 10 * 1024 * 1024


class _BoomStrategy:
    @property
    def name(self) -> str:
        return "fast"

    def execute(self, context: StrategyContext) -> StrategyResult:
        raise RuntimeError("boom")


class _LongStrategy:
    @property
    def name(self) -> str:
        return "fast"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(response="x" * 500)


class _AwaitingStrategy:
    """A strategy that returns control to the user (deep-agent-style pause)."""

    @property
    def name(self) -> str:
        return "fast"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(
            response="need more info", next_state=ConversationState.AWAITING_INPUT
        )


class _FailingTraceStore:
    """A trace store whose write always fails (simulates a disk/IO error)."""

    def write(self, trace: object, blobs: object) -> Path:
        raise OSError("disk full")


class _NoStrategyRouter:
    """Router that accepts but names no strategy — a corrupt AWAITING_INPUT."""

    def route(self, conversation: Conversation) -> RouteDecision:
        return RouteDecision(
            accepted=True,
            strategy_name=None,
            reason="corrupt continuation",
            method="continuation",
            is_continuation=True,
            pending_plan_id=None,
        )


def _trace(root: Path, trace_id: str) -> dict[str, object]:
    return json.loads((root / "traces" / f"{trace_id}.json").read_text())


def test_happy_path_returns_response_and_marks_conversation_idle(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline()

    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    assert result.response == CANNED_ANSWER
    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    assert len(conversation.history) == 2


def test_pipeline_honours_strategy_next_state(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # Decision D1 — the pipeline transitions to the state the strategy returns,
    # not a hardcoded IDLE. A strategy can pause the conversation for the user.
    pipeline, root = make_pipeline(strategy=_AwaitingStrategy())

    pipeline.process(conversation_id="c-1", message="hello", principal=principal)

    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.AWAITING_INPUT
    # a non-IDLE return keeps the active strategy set (mid-flight)
    assert conversation.active_strategy == "fast"


def test_strategy_result_defaults_to_idle() -> None:
    # Existing strategies need no change — the new field is defaulted.
    assert StrategyResult(response="x").next_state is ConversationState.IDLE


def test_every_request_writes_exactly_one_trace(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline()
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )
    trace_files = list((root / "traces").glob("*.json"))
    assert len(trace_files) == 1
    assert trace_files[0].stem == result.trace_id


def test_validation_failure_still_writes_a_trace(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline()

    result = pipeline.process(
        conversation_id="c-1", message="   ", principal=principal
    )

    trace = _trace(root, result.trace_id)
    assert trace["outcome"]["status"] == "failure"  # type: ignore[index]
    assert trace["validation"][0]["halted"] is True  # type: ignore[index]
    assert trace["actions_taken"] == []


def test_attachment_routed_to_fast_is_halted_by_route_validation(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # The stub router sends everything to fast; an attachment must not be served
    # by fast (PRD §12.1). Route validation halts it with an honest failure.
    pipeline, root = make_pipeline()

    result = pipeline.process(
        conversation_id="c-1",
        message="summarise this",
        principal=principal,
        attachments=[{"name": "a.pdf", "size_bytes": 10}],
    )

    assert "couldn't route" in result.response
    trace = _trace(root, result.trace_id)
    assert trace["outcome"]["status"] == "failure"  # type: ignore[index]
    assert trace["actions_taken"] == []
    assert any(
        v["stage"] == "route" and v["halted"] is True  # type: ignore[index]
        for v in trace["validation"]  # type: ignore[index]
    )
    # no LLM call was made — we halted before dispatch
    assert trace["llm_calls"] == []  # type: ignore[index]


def test_unhandled_strategy_error_still_writes_a_trace_and_resets_idle(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # Arrange — a strategy that raises mid-execution
    pipeline, root = make_pipeline(strategy=_BoomStrategy())

    # Act
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    # Assert — trace on failure (top-level handler), conversation not stuck BUSY
    trace = _trace(root, result.trace_id)
    assert trace["outcome"]["status"] == "failure"  # type: ignore[index]
    assert "boom" in str(trace["outcome"]["error"])  # type: ignore[index]
    assert trace["actions_taken"] == []
    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    # the user message is preserved in history despite the error
    assert len(conversation.history) == 1
    assert conversation.history[0].role == "user"
    assert conversation.history[0].content == "hello"


def test_busy_conversation_is_rejected_and_traced(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # Arrange — leave the conversation BUSY before the request arrives
    pipeline, root = make_pipeline()
    store = ConversationStore(root / "conversations")
    store.save(
        Conversation(conversation_id="c-1", state=ConversationState.BUSY)
    )

    # Act
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    # Assert
    assert "still working" in result.response
    trace = _trace(root, result.trace_id)
    assert trace["routing"]["decision"] == "rejected"  # type: ignore[index]
    assert trace["outcome"]["status"] == "rejected"  # type: ignore[index]


def test_turn_number_increments_across_turns(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline()
    first = pipeline.process(
        conversation_id="c-1", message="one", principal=principal
    )
    second = pipeline.process(
        conversation_id="c-1", message="two", principal=principal
    )
    assert _trace(root, first.trace_id)["turn_number"] == 1
    assert _trace(root, second.trace_id)["turn_number"] == 2


def test_long_response_summary_is_truncated(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline(strategy=_LongStrategy())
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )
    summary = _trace(root, result.trace_id)["outcome"]["final_output_summary"]  # type: ignore[index]
    assert summary.endswith("...")
    assert len(summary) < 500


def test_router_accepting_without_a_strategy_is_handled_gracefully(
    tmp_path: Path, principal: Principal
) -> None:
    # Arrange — inject a router that accepts but names no strategy
    registry = StrategyRegistry()
    registry.register(build_fast_strategy())
    pipeline = Pipeline(
        conversation_agent=ConversationAgent(
            ConversationStore(tmp_path / "conversations")
        ),
        router=_NoStrategyRouter(),  # type: ignore[arg-type]
        dispatcher=Dispatcher(registry),
        trace_store=TraceStore(tmp_path / "traces"),
        max_attachment_bytes=_TEN_MB,
    )

    # Act
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    # Assert — caught by the top-level handler, trace still written
    trace = _trace(tmp_path, result.trace_id)
    assert trace["outcome"]["status"] == "failure"  # type: ignore[index]
    assert trace["actions_taken"] == []


def test_trace_write_failure_does_not_crash_the_request(
    tmp_path: Path, principal: Principal
) -> None:
    # An audit-write failure must not crash the caller or lose the response.
    registry = StrategyRegistry()
    registry.register(build_fast_strategy())
    pipeline = Pipeline(
        conversation_agent=ConversationAgent(
            ConversationStore(tmp_path / "conversations")
        ),
        router=Router(),
        dispatcher=Dispatcher(registry),
        trace_store=_FailingTraceStore(),  # type: ignore[arg-type]
        max_attachment_bytes=_TEN_MB,
    )

    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    assert result.response == CANNED_ANSWER
    assert result.trace_id  # we still know the id even though persistence failed


def test_build_pipeline_factory_wires_a_working_pipeline(
    tmp_path: Path, principal: Principal
) -> None:
    settings = SimpleNamespace(
        conversations_dir=tmp_path / "conversations",
        traces_dir=tmp_path / "traces",
        attachment_max_bytes=_TEN_MB,
        anthropic_api_key="not-used-fake-client",
        user_skills_dir=tmp_path / "user_skills",
    )
    # Inject a fake LLM client + a registry over the shipped skills so the
    # factory test stays offline.
    pipeline = build_pipeline(
        settings,  # type: ignore[arg-type]
        llm_client=FakeLLMClient(),
        skill_registry=build_skill_registry(),
    )

    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    assert result.response == CANNED_ANSWER
    assert (tmp_path / "traces" / f"{result.trace_id}.json").exists()
