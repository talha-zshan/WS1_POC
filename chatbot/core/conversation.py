"""The conversation record — state + history, persisted across turns (PRD §14).

Immutable: every change returns a new ``Conversation`` (the conversation agent
is the single writer, and immutability keeps state transitions explicit and
side-effect-free).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from chatbot.core.state import ConversationState


@dataclass(frozen=True)
class Message:
    role: str  # "user" | "assistant"
    content: str


@dataclass(frozen=True)
class Conversation:
    conversation_id: str
    state: ConversationState = ConversationState.IDLE
    history: tuple[Message, ...] = ()
    pending_plan_id: str | None = None
    active_strategy: str | None = None

    @property
    def next_turn_number(self) -> int:
        """1-based turn number for the next user message."""
        return sum(1 for m in self.history if m.role == "user") + 1

    def add_message(self, message: Message) -> Conversation:
        return replace(self, history=(*self.history, message))

    def with_state(self, state: ConversationState) -> Conversation:
        return replace(self, state=state)

    def with_active_strategy(self, active_strategy: str | None) -> Conversation:
        return replace(self, active_strategy=active_strategy)

    def with_pending_plan_id(self, pending_plan_id: str | None) -> Conversation:
        return replace(self, pending_plan_id=pending_plan_id)
