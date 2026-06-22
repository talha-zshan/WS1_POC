from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class StrategyContext:
    conversation_id: str
    user_message: str
    conversation_history: list[dict[str, Any]]
    attachments: list[dict[str, Any]]
    user_id: str


@dataclass(frozen=True)
class StrategyResult:
    response: str
    trace: dict[str, Any]


class Strategy(Protocol):
    @property
    def name(self) -> str: ...

    def execute(self, context: StrategyContext) -> StrategyResult: ...
