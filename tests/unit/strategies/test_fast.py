"""Unit tests for the Phase 1 fast strategy (trivial echo placeholder)."""
from __future__ import annotations

from chatbot.strategies.base import StrategyContext
from chatbot.strategies.fast.strategy import FastStrategy


def test_name_is_fast() -> None:
    assert FastStrategy().name == "fast"


def test_execute_echoes_the_user_message() -> None:
    context = StrategyContext(
        conversation_id="c-1",
        user_message="how many cm in 5 meters",
        conversation_history=(),
        attachments=(),
        user_id="u-1",
    )
    result = FastStrategy().execute(context)
    assert result.response == "echo: how many cm in 5 meters"
