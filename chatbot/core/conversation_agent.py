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
        self,
        conversation: Conversation,
        text: str,
        *,
        state: ConversationState,
        pending_plan_id: str | None = None,
    ) -> Conversation:
        updated = conversation.add_message(
            Message(role="assistant", content=text)
        ).with_state(state)
        if state is ConversationState.IDLE:
            # terminal: drop the active strategy AND any pending plan, so the next
            # message is treated as a fresh request, not a continuation.
            return updated.with_active_strategy(None).with_pending_plan_id(None)
        # paused/busy: carry the pending plan id (if any) so the next turn resumes.
        return updated.with_pending_plan_id(pending_plan_id)

    def to_idle(self, conversation: Conversation) -> Conversation:
        # Symmetric with the IDLE branch of record_response: clear BOTH the active
        # strategy and any pending plan. This is the error-recovery reset, so a
        # crash mid-deep-agent must not leave a dangling pending_plan_id that a
        # later fresh request would mistake for a continuation.
        return (
            conversation.with_state(ConversationState.IDLE)
            .with_active_strategy(None)
            .with_pending_plan_id(None)
        )

    def save(self, conversation: Conversation) -> None:
        self._store.save(conversation)
