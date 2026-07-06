"""Unit tests for the Router (state first; deterministic pre-check; classifier)."""
from __future__ import annotations

from chatbot.core.conversation import Conversation
from chatbot.core.router import RouteDecision
from chatbot.core.state import ConversationState
from tests.helpers import build_router


def _route(
    conversation: Conversation,
    *,
    message: str = "hello",
    has_attachments: bool = False,
) -> RouteDecision:
    return build_router().route(
        conversation, message=message, has_attachments=has_attachments
    )


def test_busy_conversation_is_rejected_without_classifying() -> None:
    conversation = Conversation(conversation_id="c-1", state=ConversationState.BUSY)
    decision = _route(conversation)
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
    decision = _route(conversation)
    assert decision.accepted is True
    assert decision.strategy_name == "deep_agent"
    assert decision.is_continuation is True
    assert decision.method == "continuation"
    assert decision.pending_plan_id == "plan-7"


def test_attachment_is_a_deterministic_route_to_react_without_the_classifier() -> None:
    decision = _route(Conversation(conversation_id="c-1"), has_attachments=True)
    assert decision.strategy_name == "react"
    assert decision.method == "deterministic"
    assert decision.deterministic_override == "attachment"
    assert decision.route_label == "react"


def test_idle_request_is_classified_to_fast() -> None:
    decision = build_router(route="fast").route(
        Conversation(conversation_id="c-1"),
        message="what is 2+2?",
        has_attachments=False,
    )
    assert decision.accepted is True
    assert decision.strategy_name == "fast"
    assert decision.method == "classifier"
    assert decision.route_label == "fast"
    assert decision.classifier_model is not None


def test_idle_request_is_classified_to_react() -> None:
    decision = build_router(route="react").route(
        Conversation(conversation_id="c-1"),
        message="find open bugs",
        has_attachments=False,
    )
    assert decision.strategy_name == "react"
    assert decision.route_label == "react"


def test_deep_routes_to_the_deep_agent_strategy() -> None:
    # block 4-seam: a "deep" classification now dispatches to the deep_agent
    # strategy (the under-construction stub is gone). The audit label stays the
    # classifier's "deep"; the dispatch target is the registered strategy name.
    decision = build_router(route="deep").route(
        Conversation(conversation_id="c-1"),
        message="plan a migration",
        has_attachments=False,
    )
    assert decision.accepted is True
    assert decision.strategy_name == "deep_agent"
    assert decision.route_label == "deep"


def test_low_confidence_routes_to_clarification() -> None:
    decision = build_router(route="react", confidence=0.2).route(
        Conversation(conversation_id="c-1"),
        message="do the thing",
        has_attachments=False,
    )
    assert decision.accepted is True
    assert decision.strategy_name is None
    assert decision.route_label == "clarification"
    assert decision.low_confidence_action == "clarify"


def test_low_confidence_deep_route_clarifies_rather_than_recording_deep() -> None:
    # the confidence guard fires before the deep guard: a low-confidence "deep"
    # classification becomes a clarification, not an under-construction deep.
    decision = build_router(route="deep", confidence=0.2).route(
        Conversation(conversation_id="c-1"),
        message="maybe plan something big?",
        has_attachments=False,
    )
    assert decision.route_label == "clarification"
    assert decision.low_confidence_action == "clarify"
    assert decision.strategy_name is None


def test_classifier_token_usage_is_carried_on_the_decision() -> None:
    decision = build_router(route="fast").route(
        Conversation(conversation_id="c-1"), message="hi", has_attachments=False
    )
    # the fake classifier reports non-zero usage so the pipeline can price it
    assert decision.classifier_input_tokens > 0
