"""Unit tests for the deep-agent STUB lead (block 4-seam walking skeleton).

The stub proves the seam, not the intelligence: turn 1 proposes a (fake) plan and
pauses for confirmation (AWAITING_INPUT + pending_plan_id); a continuation turn is
treated as approval (Decision K.1) and completes (IDLE). It makes no LLM calls and
never opens the write gate — the real lead lands at block 4e.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from chatbot.core.state import ConversationState
from chatbot.strategies.base import StrategyContext
from chatbot.strategies.deep_agent.plan_store import PlanStore
from chatbot.strategies.deep_agent.strategy import DeepAgentStrategy
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import make_trace_builder


def _context(
    *,
    pending_plan_id: str | None = None,
    trace: TraceBuilder | None = None,
    history: tuple[dict[str, Any], ...] = (),
) -> StrategyContext:
    user_turn = {"role": "user", "content": "build me a dashboard UI"}
    return StrategyContext(
        conversation_id="c-1",
        user_message="build me a dashboard UI",
        conversation_history=history or (user_turn,),
        attachments=(),
        user_id="u-1",
        trace=trace or make_trace_builder(),
        pending_plan_id=pending_plan_id,
    )


def _strategy(tmp_path: Path) -> DeepAgentStrategy:
    return DeepAgentStrategy(plan_store=PlanStore(tmp_path / "plans"))


def test_strategy_name_is_deep_agent(tmp_path: Path) -> None:
    assert _strategy(tmp_path).name == "deep_agent"


def test_turn_one_proposes_a_plan_and_pauses_for_confirmation(tmp_path: Path) -> None:
    store = PlanStore(tmp_path / "plans")
    strategy = DeepAgentStrategy(plan_store=store)

    result = strategy.execute(_context(pending_plan_id=None))

    assert result.next_state is ConversationState.AWAITING_INPUT
    assert result.pending_plan_id is not None
    # the lead persisted the proposed plan so the next turn can resume it
    stored = store.get(result.pending_plan_id)
    assert stored is not None
    assert stored.status == "proposed"
    assert stored.conversation_id == "c-1"


def test_turn_one_makes_no_llm_calls_and_opens_no_write_gate(tmp_path: Path) -> None:
    builder = make_trace_builder()
    strategy = _strategy(tmp_path)

    strategy.execute(_context(pending_plan_id=None, trace=builder))

    # the stub reasons by fiat — no model call, and it never writes externally
    assert builder.write_gate_open is False
    trace = builder.finalise()
    assert trace.llm_calls == ()
    assert trace.actions_taken == ()


def test_continuation_is_treated_as_approval_and_completes(tmp_path: Path) -> None:
    store = PlanStore(tmp_path / "plans")
    strategy = DeepAgentStrategy(plan_store=store)
    # turn 1 — propose
    first = strategy.execute(_context(pending_plan_id=None))
    plan_id = first.pending_plan_id
    assert plan_id is not None

    # turn 2 — the user's reply IS the approval (Decision K.1)
    second = strategy.execute(_context(pending_plan_id=plan_id))

    assert second.next_state is ConversationState.IDLE
    assert second.pending_plan_id is None
    approved = store.get(plan_id)
    assert approved is not None
    assert approved.status == "approved"


def test_continuation_with_a_missing_plan_fails_gracefully_to_idle(
    tmp_path: Path,
) -> None:
    strategy = _strategy(tmp_path)
    result = strategy.execute(_context(pending_plan_id="plan-gone"))
    # no plan to resume: return to IDLE rather than wedging the conversation
    assert result.next_state is ConversationState.IDLE
    assert result.pending_plan_id is None
