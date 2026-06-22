"""Unit tests for the Router (reads state first; classifies only when IDLE)."""
from __future__ import annotations

from chatbot.core.conversation import Conversation
from chatbot.core.router import Router
from chatbot.core.state import ConversationState


def test_idle_request_is_classified_to_fast_by_the_stub() -> None:
    decision = Router().route(Conversation(conversation_id="c-1"))
    assert decision.accepted is True
    assert decision.strategy_name == "fast"
    assert decision.method == "stub"
    assert decision.is_continuation is False


def test_busy_conversation_is_rejected_without_classifying() -> None:
    conversation = Conversation(
        conversation_id="c-1", state=ConversationState.BUSY
    )
    decision = Router().route(conversation)
    assert decision.accepted is False
    assert decision.strategy_name is None
    assert decision.method == "rejected"


def test_awaiting_input_routes_back_to_the_waiting_strategy() -> None:
    conversation = Conversation(
        conversation_id="c-1",
        state=ConversationState.AWAITING_INPUT,
        active_strategy="deep_agent",
        pending_plan_id="plan-7",
    )
    decision = Router().route(conversation)
    assert decision.accepted is True
    assert decision.strategy_name == "deep_agent"
    assert decision.is_continuation is True
    assert decision.method == "continuation"
    assert decision.pending_plan_id == "plan-7"
