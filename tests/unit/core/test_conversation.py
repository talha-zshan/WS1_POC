"""Unit tests for the immutable Conversation record."""
from __future__ import annotations

from chatbot.core.conversation import Conversation, Message
from chatbot.core.state import ConversationState


def test_new_conversation_defaults_to_idle_and_empty() -> None:
    conversation = Conversation(conversation_id="c-1")
    assert conversation.state is ConversationState.IDLE
    assert conversation.history == ()
    assert conversation.active_strategy is None
    assert conversation.pending_plan_id is None


def test_add_message_returns_a_new_record_without_mutating_the_original() -> None:
    # Arrange
    original = Conversation(conversation_id="c-1")

    # Act
    updated = original.add_message(Message(role="user", content="hi"))

    # Assert — immutability
    assert original.history == ()
    assert updated.history == (Message(role="user", content="hi"),)


def test_next_turn_number_counts_user_messages() -> None:
    conversation = (
        Conversation(conversation_id="c-1")
        .add_message(Message(role="user", content="q1"))
        .add_message(Message(role="assistant", content="a1"))
    )
    assert conversation.next_turn_number == 2


def test_with_state_returns_a_new_record() -> None:
    original = Conversation(conversation_id="c-1")
    busy = original.with_state(ConversationState.BUSY)
    assert original.state is ConversationState.IDLE
    assert busy.state is ConversationState.BUSY


def test_with_active_strategy_and_pending_plan() -> None:
    conversation = (
        Conversation(conversation_id="c-1")
        .with_active_strategy("fast")
        .with_pending_plan_id("plan-9")
    )
    assert conversation.active_strategy == "fast"
    assert conversation.pending_plan_id == "plan-9"
