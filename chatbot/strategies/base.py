"""The Strategy interface — the contract every execution strategy implements.

A strategy is a closed unit: given a context, it produces a response. The
per-request trace is owned and written by the pipeline (so a trace is guaranteed
even if a strategy raises); a strategy returns only its response.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from chatbot.core.state import ConversationState


@dataclass(frozen=True)
class StrategyContext:
    conversation_id: str
    user_message: str
    conversation_history: tuple[dict[str, Any], ...]
    attachments: tuple[dict[str, Any], ...]
    user_id: str


@dataclass(frozen=True)
class StrategyResult:
    response: str
    # The conversation state the pipeline should transition to after this
    # strategy returns. Fast and ReAct always finish IDLE; the deep agent will
    # return AWAITING_INPUT (needs the user) or BUSY (still running) in later
    # phases. Defaulted so existing strategies need no change. (Decision D1)
    next_state: ConversationState = ConversationState.IDLE


class Strategy(Protocol):
    @property
    def name(self) -> str: ...

    def execute(self, context: StrategyContext) -> StrategyResult: ...
