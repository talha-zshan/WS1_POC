"""The router — reads conversation state FIRST, classifies only when IDLE (PRD §6).

Deliberately dumb: it never executes work, it only decides where a message goes.
Reading state before classifying is what lets a paused task resume correctly
instead of being treated as a new request.

Phase 1 note: the IDLE classifier is a stub that always returns ``"fast"`` (the
name of the registered strategy). Phase 2 replaces ``_classify`` with a real
cheap-model LLM classifier; nothing else here changes.
"""
from __future__ import annotations

from dataclasses import dataclass

from chatbot.core.conversation import Conversation
from chatbot.core.state import ConversationState
from chatbot.tracing.schema import RoutingAlternative

_DEFAULT_STRATEGY = "fast"


@dataclass(frozen=True)
class RouteDecision:
    accepted: bool
    strategy_name: str | None
    reason: str
    method: str
    is_continuation: bool
    pending_plan_id: str | None
    # Classifier/routing detail for the trace's Routing block (Block 3e/3f). All
    # default so the pre-classifier construction sites (busy / continuation /
    # stub) need no change (F1).
    confidence: float = 1.0
    classifier_model: str | None = None
    classifier_input_tokens: int = 0
    classifier_output_tokens: int = 0
    deterministic_override: str | None = None
    low_confidence_action: str | None = None
    alternatives: tuple[RoutingAlternative, ...] = ()
    # The authoritative label of this decision for the audit (e.g. "fast",
    # "react", "deep", "clarification"). When None the trace falls back to
    # strategy_name. Lets a non-dispatching decision (deep "under construction",
    # clarification) still record what was decided (F2).
    route_label: str | None = None


class Router:
    def route(self, conversation: Conversation) -> RouteDecision:
        state = conversation.state
        if state is ConversationState.BUSY:
            return RouteDecision(
                accepted=False,
                strategy_name=None,
                reason="conversation is busy with a running task",
                method="rejected",
                is_continuation=False,
                pending_plan_id=conversation.pending_plan_id,
            )
        if state is ConversationState.AWAITING_INPUT:
            return RouteDecision(
                accepted=True,
                strategy_name=conversation.active_strategy,
                reason=(
                    "continuation of a paused task; "
                    "routed back to the waiting strategy"
                ),
                method="continuation",
                is_continuation=True,
                pending_plan_id=conversation.pending_plan_id,
            )
        return RouteDecision(
            accepted=True,
            strategy_name=self._classify(conversation),
            reason="stub classifier routes all new requests to the fast strategy",
            method="stub",
            is_continuation=False,
            pending_plan_id=None,
        )

    def _classify(self, conversation: Conversation) -> str:
        # Phase 1 stub. Phase 2 replaces this with an LLM classifier.
        return _DEFAULT_STRATEGY
