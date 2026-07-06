"""Shared fixtures for the WS1 test suite."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from chatbot.core.pipeline import Pipeline
from chatbot.strategies.base import Strategy
from chatbot.tracing.schema import Principal

_TEN_MB = 10 * 1024 * 1024


@pytest.fixture
def principal() -> Principal:
    return Principal(
        user_id="u-1",
        org_id="org-1",
        team_id="team-1",
        roles=("analyst",),
        session_id="sess-1",
    )


@pytest.fixture
def make_pipeline(
    tmp_path: Path,
) -> Callable[..., tuple[Pipeline, Path]]:
    """Return a factory building a spine pipeline rooted at a temp dir.

    The factory returns ``(pipeline, root)`` so tests can read the written
    trace and conversation files.
    """
    from chatbot.core.conversation_agent import ConversationAgent
    from chatbot.core.conversation_store import ConversationStore
    from chatbot.core.dispatcher import Dispatcher
    from chatbot.core.registries import StrategyRegistry
    from chatbot.models.pricing import Pricing
    from chatbot.tracing.store import TraceStore
    from tests.helpers import (
        build_deep_agent_strategy,
        build_fast_strategy,
        build_router,
    )

    def _make(
        strategy: Strategy | None = None,
        max_attachment_bytes: int = _TEN_MB,
        route: str = "fast",
        confidence: float = 0.95,
    ) -> tuple[Pipeline, Path]:
        registry = StrategyRegistry()
        registry.register(
            strategy if strategy is not None else build_fast_strategy()
        )
        # the deep-agent stub is always available so a route="deep" pipeline can
        # dispatch it; harmless to the fast/react/clarification tests.
        registry.register(build_deep_agent_strategy(tmp_path / "plans"))
        agent = ConversationAgent(ConversationStore(tmp_path / "conversations"))
        pipeline = Pipeline(
            conversation_agent=agent,
            router=build_router(route=route, confidence=confidence),
            dispatcher=Dispatcher(registry),
            trace_store=TraceStore(tmp_path / "traces"),
            pricing=Pricing.from_file(),
            max_attachment_bytes=max_attachment_bytes,
        )
        return pipeline, tmp_path

    return _make
