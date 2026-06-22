"""Unit tests for the ConversationAgent (single writer of state)."""
from __future__ import annotations

from pathlib import Path

from chatbot.core.conversation_agent import ConversationAgent
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState


def _agent(tmp_path: Path) -> ConversationAgent:
    return ConversationAgent(ConversationStore(tmp_path))


def test_load_returns_idle_conversation_for_new_id(tmp_path: Path) -> None:
    agent = _agent(tmp_path)
    conversation = agent.load("c-1")
    assert conversation.state is ConversationState.IDLE


def test_record_user_message_appends_a_user_turn(tmp_path: Path) -> None:
    agent = _agent(tmp_path)
    conversation = agent.load("c-1")
    conversation = agent.record_user_message(conversation, "hello")
    assert conversation.history[-1].role == "user"
    assert conversation.history[-1].content == "hello"


def test_begin_strategy_marks_busy_and_records_active_strategy(
    tmp_path: Path,
) -> None:
    agent = _agent(tmp_path)
    conversation = agent.begin_strategy(agent.load("c-1"), "fast")
    assert conversation.state is ConversationState.BUSY
    assert conversation.active_strategy == "fast"


def test_record_response_to_idle_appends_assistant_and_clears_strategy(
    tmp_path: Path,
) -> None:
    agent = _agent(tmp_path)
    conversation = agent.begin_strategy(agent.load("c-1"), "fast")
    conversation = agent.record_response(
        conversation, "echo: hi", state=ConversationState.IDLE
    )
    assert conversation.history[-1].role == "assistant"
    assert conversation.state is ConversationState.IDLE
    assert conversation.active_strategy is None


def test_record_response_keeps_strategy_when_not_idle(tmp_path: Path) -> None:
    # A paused task (AWAITING_INPUT) keeps its active strategy for the next turn.
    agent = _agent(tmp_path)
    conversation = agent.begin_strategy(agent.load("c-1"), "deep_agent")
    conversation = agent.record_response(
        conversation, "need more input", state=ConversationState.AWAITING_INPUT
    )
    assert conversation.state is ConversationState.AWAITING_INPUT
    assert conversation.active_strategy == "deep_agent"
    assert conversation.history[-1].role == "assistant"


def test_to_idle_resets_state_and_strategy(tmp_path: Path) -> None:
    agent = _agent(tmp_path)
    conversation = agent.begin_strategy(agent.load("c-1"), "fast")
    conversation = agent.to_idle(conversation)
    assert conversation.state is ConversationState.IDLE
    assert conversation.active_strategy is None


def test_save_persists_via_the_store(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path)
    agent = ConversationAgent(store)
    conversation = agent.record_user_message(agent.load("c-1"), "hi")
    agent.save(conversation)
    assert store.get("c-1") == conversation
