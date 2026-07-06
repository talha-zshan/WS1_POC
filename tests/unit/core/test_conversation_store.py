"""Unit tests for the flat-JSON ConversationStore."""
from __future__ import annotations

from pathlib import Path

import pytest

from chatbot.core.conversation import Conversation, Message
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState


def test_get_returns_none_for_unknown_conversation(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path)
    assert store.get("missing") is None


def test_get_or_create_returns_a_fresh_idle_conversation(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path)
    conversation = store.get_or_create("c-1")
    assert conversation.conversation_id == "c-1"
    assert conversation.state is ConversationState.IDLE


def test_save_then_get_round_trips_all_fields(tmp_path: Path) -> None:
    # Arrange
    store = ConversationStore(tmp_path)
    conversation = Conversation(
        conversation_id="c-1",
        state=ConversationState.AWAITING_INPUT,
        history=(
            Message(role="user", content="hi"),
            Message(role="assistant", content="echo: hi"),
        ),
        pending_plan_id="plan-3",
        active_strategy="deep_agent",
    )

    # Act
    store.save(conversation)
    loaded = store.get("c-1")

    # Assert
    assert loaded == conversation


def test_save_creates_the_directory_if_missing(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path / "does" / "not" / "exist")
    store.save(Conversation(conversation_id="c-1"))
    assert store.get("c-1") is not None


def test_path_traversal_conversation_id_is_rejected(tmp_path: Path) -> None:
    # A crafted id must not let writes/reads escape the store directory.
    store = ConversationStore(tmp_path)
    with pytest.raises(ValueError):
        store.save(Conversation(conversation_id="../../tmp/pwned"))
    with pytest.raises(ValueError):
        store.get("../../etc/passwd")
