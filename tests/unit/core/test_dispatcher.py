"""Unit tests for the Dispatcher (resolve by name, then execute)."""
from __future__ import annotations

import pytest

from chatbot.core.dispatcher import Dispatcher, UnknownStrategyError
from chatbot.core.registries import StrategyRegistry
from chatbot.strategies.base import StrategyContext, StrategyResult
from tests.helpers import make_trace_builder


class _StubStrategy:
    @property
    def name(self) -> str:
        return "stub"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(response=f"handled: {context.user_message}")


def _context() -> StrategyContext:
    return StrategyContext(
        conversation_id="c-1",
        user_message="hi",
        conversation_history=(),
        attachments=(),
        user_id="u-1",
        trace=make_trace_builder(),
    )


def test_dispatch_resolves_and_executes_the_registered_strategy() -> None:
    registry = StrategyRegistry()
    registry.register(_StubStrategy())
    result = Dispatcher(registry).dispatch("stub", _context())
    assert result.response == "handled: hi"


def test_dispatch_raises_for_an_unregistered_strategy() -> None:
    with pytest.raises(UnknownStrategyError):
        Dispatcher(StrategyRegistry()).dispatch("missing", _context())
