"""The conversation agent — the SINGLE WRITER of conversation state (PRD §6/§7).

Not an LLM: pure plumbing. It loads/saves the conversation and is the only place
that transitions state. Every method returns a new ``Conversation`` (immutable);
``save`` is the only side effect. Keeping all state writes here is what makes the
router safe to stay dumb and the state machine auditable.
"""
from __future__ import annotations

from chatbot.core.conversation import Conversation, Message
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState


class ConversationAgent:
    def __init__(self, store: ConversationStore) -> None:
        self._store = store

    def load(self, conversation_id: str) -> Conversation:
        return self._store.get_or_create(conversation_id)

    def record_user_message(
        self, conversation: Conversation, text: str
    ) -> Conversation:
        return conversation.add_message(Message(role="user", content=text))

    def begin_strategy(
        self, conversation: Conversation, strategy_name: str
    ) -> Conversation:
        return conversation.with_state(ConversationState.BUSY).with_active_strategy(
            strategy_name
        )

    def record_response(
        self, conversation: Conversation, text: str, *, state: ConversationState
    ) -> Conversation:
        updated = conversation.add_message(
            Message(role="assistant", content=text)
        ).with_state(state)
        if state is ConversationState.IDLE:
            return updated.with_active_strategy(None)
        return updated

    def to_idle(self, conversation: Conversation) -> Conversation:
        return conversation.with_state(ConversationState.IDLE).with_active_strategy(
            None
        )

    def save(self, conversation: Conversation) -> None:
        self._store.save(conversation)
