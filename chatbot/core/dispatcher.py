"""The dispatcher — resolves a strategy by name and calls ``execute`` (PRD §3.2).

It knows nothing about what happens inside a strategy. This is the plug-and-play
seam: adding a strategy means registering it, not editing this file.
"""
from __future__ import annotations

from chatbot.core.registries import StrategyRegistry
from chatbot.strategies.base import StrategyContext, StrategyResult


class UnknownStrategyError(Exception):
    """Raised when no strategy is registered under the requested name."""


class Dispatcher:
    def __init__(self, registry: StrategyRegistry) -> None:
        self._registry = registry

    def dispatch(
        self, strategy_name: str, context: StrategyContext
    ) -> StrategyResult:
        strategy = self._registry.get(strategy_name)
        if strategy is None:
            raise UnknownStrategyError(
                f"no strategy registered under name: {strategy_name!r}"
            )
        return strategy.execute(context)
