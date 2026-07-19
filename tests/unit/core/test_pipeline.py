"""Integration tests for the pipeline orchestration and trace guarantees."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from chatbot.core.conversation import Conversation
from chatbot.core.conversation_agent import ConversationAgent
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.dispatcher import Dispatcher
from chatbot.core.pipeline import Pipeline, build_pipeline
from chatbot.core.registries import StrategyRegistry
from chatbot.core.router import RouteDecision
from chatbot.core.state import ConversationState
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.strategies.base import (
    ApprovalIntent,
    StrategyContext,
    StrategyResult,
)
from chatbot.tracing.schema import Principal
from chatbot.tracing.store import TraceStore
from tests.helpers import (
    CANNED_ANSWER,
    HAIKU_MODEL_ID,
    FakeLLMClient,
    build_fast_strategy,
    build_router,
    build_skill_registry,
)

# The fast strategy resolves to this model; the classifier resolves to Haiku.
# A fast request therefore prices two distinct models into one trace.
_SONNET_MODEL_ID = "claude-sonnet-4-6"
# The deep-agent lead's model, sourced from config like HAIKU_MODEL_ID.
DEEP_MODEL_ID = ModelResolver.from_file().resolve("deep_agent").model_id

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


class _ReactEcho:
    """A minimal strategy named 'react' for routing tests (no LLM call)."""

    @property
    def name(self) -> str:
        return "react"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(response=f"react handled: {context.user_message}")


class _AttachmentToFastRouter:
    """Mis-routes an attachment to fast — to exercise the route-validation safety
    net. The real router never does this (attachments go to react)."""

    def route(
        self,
        conversation: Conversation,
        *,
        message: str,
        has_attachments: bool,
    ) -> RouteDecision:
        return RouteDecision(
            accepted=True,
            strategy_name="fast",
            reason="forced fast (test)",
            method="classifier",
            is_continuation=False,
            pending_plan_id=None,
            route_label="fast",
        )


class _NoStrategyRouter:
    """Router that accepts but names no strategy — a corrupt AWAITING_INPUT."""

    def route(
        self,
        conversation: Conversation,
        *,
        message: str,
        has_attachments: bool,
    ) -> RouteDecision:
        return RouteDecision(
            accepted=True,
            strategy_name=None,
            reason="corrupt continuation",
            method="continuation",
            is_continuation=True,
            pending_plan_id=None,
        )


def _trace(root: Path, trace_id: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(
        (root / "traces" / f"{trace_id}.json").read_text()
    )
    return loaded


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


def test_fast_request_records_the_classifier_cost(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # the Haiku classifier call is priced into the trace even though it is not a
    # strategy LLM call (F4).
    pipeline, root = make_pipeline(route="fast")

    result = pipeline.process(
        conversation_id="c-1", message="what is 2+2?", principal=principal
    )

    trace = _trace(root, result.trace_id)
    cost = trace["cost"]
    breakdown = cost["model_breakdown"]
    models = {b["model"] for b in breakdown}
    # both the classifier (Haiku) and the fast strategy (Sonnet) are priced into
    # the one trace — two distinct models, accumulated not overwritten (D6/F4).
    assert HAIKU_MODEL_ID in models  # classifier cost present
    assert _SONNET_MODEL_ID in models  # fast strategy cost present
    assert len(breakdown) == 2
    assert cost["total_input_tokens"] > 0


def test_low_confidence_routes_to_a_clarification_response(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline(route="react", confidence=0.2)

    result = pipeline.process(
        conversation_id="c-1", message="do the thing", principal=principal
    )

    assert "clarify" in result.response.lower() or "say a bit more" in result.response
    trace = _trace(root, result.trace_id)
    assert trace["routing"]["decision"] == "clarification"
    assert trace["routing"]["low_confidence_action"] == "clarify"
    assert trace["outcome"]["status"] == "success"
    # no strategy ran — no strategy LLM call
    assert trace["llm_calls"] == []
    # only the classifier (Haiku) is priced — no strategy model (F4)
    breakdown = trace["cost"]["model_breakdown"]
    assert {b["model"] for b in breakdown} == {HAIKU_MODEL_ID}
    assert len(breakdown) == 1
    # conversation stays IDLE (no work began)
    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    # both the user message and the clarification reply are recorded (Fix #1)
    assert len(conversation.history) == 2
    assert conversation.history[-1].role == "assistant"


def test_deep_request_dispatches_to_the_deep_agent_and_pauses(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # block 4e: a deep classification dispatches the REAL lead, which plans
    # with ONE LLM call and pauses for confirmation (AWAITING_INPUT).
    pipeline, root = make_pipeline(route="deep")

    result = pipeline.process(
        conversation_id="c-1", message="plan a big migration", principal=principal
    )

    trace = _trace(root, result.trace_id)
    assert trace["routing"]["decision"] == "deep"
    # exactly one strategy LLM call — the lead's planning call on opus
    assert [c["agent"] for c in trace["llm_calls"]] == ["lead"]
    assert trace["llm_calls"][0]["model_source"] == "strategy:deep_agent"
    assert trace["actions_taken"] == []
    # classifier (Haiku) + lead (opus) are both priced into the one trace
    breakdown = trace["cost"]["model_breakdown"]
    assert {b["model"] for b in breakdown} == {HAIKU_MODEL_ID, DEEP_MODEL_ID}
    # the trace plan block is populated and awaiting confirmation
    assert trace["plan"]["status"] == "proposed"
    assert trace["plan"]["phase"] == "awaiting_confirmation"
    # the conversation is paused with a pending plan to resume next turn
    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.AWAITING_INPUT
    assert conversation.active_strategy == "deep_agent"
    assert conversation.pending_plan_id is not None


def test_deep_continuation_turn_resumes_the_plan_and_completes(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # A paused deep agent resumes on the next turn (state-based continuation,
    # not re-classification): approval executes the plan (specialist +
    # synthesis) and completes back to IDLE, clearing the plan.
    pipeline, root = make_pipeline(route="deep")
    pipeline.process(
        conversation_id="c-1", message="plan a big migration", principal=principal
    )

    # D15: approval is an explicit structured intent, not any message; the
    # pipeline threads it through to the deep agent's confirmation dialogue.
    result = pipeline.process(
        conversation_id="c-1",
        message="looks good, go ahead",
        principal=principal,
        approval_intent=ApprovalIntent.APPROVE,
    )

    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    assert conversation.pending_plan_id is None
    assert conversation.active_strategy is None
    # the executed plan is in the trace: researcher step + lead synthesis,
    # complete, with the write gate having had nothing to write (no ActionTool)
    trace = _trace(root, result.trace_id)
    assert [c["agent"] for c in trace["llm_calls"]] == ["researcher", "lead"]
    assert trace["plan"]["status"] == "complete"
    assert trace["plan"]["approved_version"] == 1
    assert trace["actions_taken"] == []


def test_deep_continuation_without_approve_intent_does_not_execute(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # D15 footgun guard at the pipeline level: a continuation message with NO
    # approval intent must NOT execute the plan — it re-pauses (treated as a
    # refinement), so no message can silently open the write gate.
    pipeline, root = make_pipeline(route="deep")
    pipeline.process(
        conversation_id="c-1", message="plan a big migration", principal=principal
    )

    result = pipeline.process(
        conversation_id="c-1",
        message="actually, do it in Rust instead",
        principal=principal,
    )

    conversation = ConversationStore(root / "conversations").get("c-1")
    assert conversation is not None
    assert conversation.state is ConversationState.AWAITING_INPUT
    assert conversation.pending_plan_id is not None  # still paused, not cleared
    trace = _trace(root, result.trace_id)
    # the lead only revised the plan (no specialist/synthesis execution)
    assert trace["plan"]["status"] == "proposed"
    assert trace["actions_taken"] == []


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
    assert trace["outcome"]["status"] == "failure"
    assert trace["validation"][0]["halted"] is True
    assert trace["actions_taken"] == []


def test_attachment_is_deterministically_routed_to_react(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # An attachment routes to react with no classifier call (Decision J, §12.1);
    # route validation passes (react may receive files) and react is dispatched.
    pipeline, root = make_pipeline(strategy=_ReactEcho())

    result = pipeline.process(
        conversation_id="c-1",
        message="summarise this",
        principal=principal,
        attachments=[{"name": "a.pdf", "size_bytes": 10}],
    )

    assert "react handled" in result.response
    trace = _trace(root, result.trace_id)
    routing = trace["routing"]
    assert routing["decision"] == "react"
    assert routing["method"] == "deterministic"
    assert routing["deterministic_override"] == "attachment"
    # the deterministic pre-check skips the classifier entirely
    assert routing["classifier_model"] is None
    assert trace["actions_taken"] == []
    assert trace["outcome"]["status"] == "success"


def test_route_validation_halts_an_attachment_misrouted_to_fast(
    tmp_path: Path, principal: Principal
) -> None:
    # Defense in depth: even if routing mis-sends an attachment to fast, route
    # validation (§12.1) halts it with an honest failure before dispatch.
    registry = StrategyRegistry()
    registry.register(build_fast_strategy())
    pipeline = Pipeline(
        conversation_agent=ConversationAgent(
            ConversationStore(tmp_path / "conversations")
        ),
        router=_AttachmentToFastRouter(),  # type: ignore[arg-type]
        dispatcher=Dispatcher(registry),
        trace_store=TraceStore(tmp_path / "traces"),
        pricing=Pricing.from_file(),
        max_attachment_bytes=_TEN_MB,
    )

    result = pipeline.process(
        conversation_id="c-1",
        message="summarise this",
        principal=principal,
        attachments=[{"name": "a.pdf", "size_bytes": 10}],
    )

    assert "couldn't route" in result.response
    trace = _trace(tmp_path, result.trace_id)
    assert trace["outcome"]["status"] == "failure"
    assert any(
        v["stage"] == "route" and v["halted"] is True
        for v in trace["validation"]
    )
    assert trace["llm_calls"] == []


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
    assert trace["outcome"]["status"] == "failure"
    assert "boom" in str(trace["outcome"]["error"])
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
    assert trace["routing"]["decision"] == "rejected"
    assert trace["outcome"]["status"] == "rejected"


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
    summary = _trace(root, result.trace_id)["outcome"]["final_output_summary"]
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
        pricing=Pricing.from_file(),
        max_attachment_bytes=_TEN_MB,
    )

    # Act
    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    # Assert — caught by the top-level handler, trace still written
    trace = _trace(tmp_path, result.trace_id)
    assert trace["outcome"]["status"] == "failure"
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
        router=build_router(),
        dispatcher=Dispatcher(registry),
        trace_store=_FailingTraceStore(),  # type: ignore[arg-type]
        pricing=Pricing.from_file(),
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
        plans_dir=tmp_path / "plans",
        traces_dir=tmp_path / "traces",
        attachment_max_bytes=_TEN_MB,
        anthropic_api_key="not-used-fake-client",
        user_skills_dir=tmp_path / "user_skills",
        low_confidence_threshold=0.6,
    )
    # Inject a fake LLM client + a registry over the shipped skills so the
    # factory test stays offline.
    pipeline = build_pipeline(
        settings,
        llm_client=FakeLLMClient(),
        skill_registry=build_skill_registry(),
    )

    result = pipeline.process(
        conversation_id="c-1", message="hello", principal=principal
    )

    assert result.response == CANNED_ANSWER
    assert (tmp_path / "traces" / f"{result.trace_id}.json").exists()
