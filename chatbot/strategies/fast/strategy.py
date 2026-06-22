"""Fast strategy — Phase 1 spine placeholder.

Intentionally trivial: it echoes the input so the full pipeline and trace can be
proven end to end without any model call. Phase 2 replaces the body of
``execute`` with the real fast path (composed skills + one LLM call, no tools);
the name and interface stay the same, so nothing downstream changes.
"""
from __future__ import annotations

from chatbot.strategies.base import StrategyContext, StrategyResult


class FastStrategy:
    @property
    def name(self) -> str:
        return "fast"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(response=f"echo: {context.user_message}")
