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

_DEFAULT_STRATEGY = "fast"


@dataclass(frozen=True)
class RouteDecision:
    accepted: bool
    strategy_name: str | None
    reason: str
    method: str
    is_continuation: bool
    pending_plan_id: str | None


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
