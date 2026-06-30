"""Deep-agent lead — block 4-seam STUB (PRD §5/§7).

This is the walking-skeleton stand-in for the deep agent's lead. It proves the
*seam* the real lead will fill, not the intelligence:

  turn 1  — propose a (fake) plan, persist it, and pause for confirmation
            (AWAITING_INPUT + pending_plan_id).
  turn 2  — a continuation IS the approval (Decision K.1): mark the plan approved
            and complete (IDLE), clearing the pending plan.

The stub makes no LLM calls and never opens the trace write gate, so a deep
request still records ``llm_calls == []`` / ``actions_taken == []``. The real lead
— LLM-driven planning, specialist delegation, the gated GitHub write path — lands
at block 4e; this strategy is what lets the dispatch/state/plan-store plumbing be
built and tested first.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from chatbot.core.state import ConversationState
from chatbot.strategies.base import StrategyContext, StrategyResult
from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan

_AGENT = "deep_agent"

_PROPOSE_RESPONSE = (
    "Here's my plan: I'll research the request, build the change, and open a PR "
    "for it. Reply to confirm and I'll proceed."
)
_COMPLETE_RESPONSE = "Plan approved — completed. (deep-agent skeleton)"
_LOST_PLAN_RESPONSE = (
    "I lost track of the plan we were discussing. Could you restate the request?"
)


class DeepAgentStrategy:
    def __init__(self, *, plan_store: PlanStore) -> None:
        self._plans = plan_store

    @property
    def name(self) -> str:
        return _AGENT

    def execute(self, context: StrategyContext) -> StrategyResult:
        if context.pending_plan_id is None:
            return self._propose_plan(context)
        return self._resume_plan(context, context.pending_plan_id)

    def _propose_plan(self, context: StrategyContext) -> StrategyResult:
        plan = StoredPlan(
            plan_id=f"plan-{uuid.uuid4()}",
            conversation_id=context.conversation_id,
            status="proposed",
            summary=context.user_message,
            created_at_turn=_turn_number(context.conversation_history),
        )
        self._plans.save(plan)
        return StrategyResult(
            response=_PROPOSE_RESPONSE,
            next_state=ConversationState.AWAITING_INPUT,
            pending_plan_id=plan.plan_id,
        )

    def _resume_plan(
        self, context: StrategyContext, plan_id: str
    ) -> StrategyResult:
        plan = self._plans.get(plan_id)
        if plan is None:
            # the conversation points at a plan we can't load: fail back to IDLE
            # rather than wedging it in AWAITING_INPUT forever.
            return StrategyResult(
                response=_LOST_PLAN_RESPONSE, next_state=ConversationState.IDLE
            )
        self._plans.save(
            replace(
                plan,
                status="approved",
                approved_at_turn=_turn_number(context.conversation_history),
            )
        )
        return StrategyResult(
            response=_COMPLETE_RESPONSE,
            next_state=ConversationState.IDLE,
            pending_plan_id=None,
        )


def _turn_number(history: Sequence[dict[str, Any]]) -> int:
    """1-based turn number = count of user messages (the current one included)."""
    return sum(1 for m in history if m.get("role") == "user")
