"""Unit tests for the three-level model resolver (PRD §10)."""
from __future__ import annotations

import pytest

from chatbot.models.resolver import ModelResolver

_CONFIG = {
    "default": "system-default-model",
    "strategies": {
        "fast": {"default": "fast-model"},
        "deep_agent": {
            "default": "deep-model",
            "agents": {"researcher": "researcher-model"},
        },
    },
}


def test_resolves_strategy_default() -> None:
    choice = ModelResolver(_CONFIG).resolve("fast")
    assert choice.model_id == "fast-model"
    assert choice.source == "strategy:fast"


def test_falls_back_to_system_default_for_unknown_strategy() -> None:
    choice = ModelResolver(_CONFIG).resolve("nope")
    assert choice.model_id == "system-default-model"
    assert choice.source == "system_default"


def test_agent_override_wins_over_strategy_default() -> None:
    choice = ModelResolver(_CONFIG).resolve("deep_agent", agent="researcher")
    assert choice.model_id == "researcher-model"
    assert choice.source == "agent:deep_agent.researcher"


def test_unconfigured_agent_falls_back_to_strategy_default() -> None:
    choice = ModelResolver(_CONFIG).resolve("deep_agent", agent="writer")
    assert choice.model_id == "deep-model"
    assert choice.source == "strategy:deep_agent"


def test_missing_system_default_is_rejected() -> None:
    with pytest.raises(ValueError, match="default"):
        ModelResolver({"strategies": {}})


def test_from_file_resolves_the_real_fast_model() -> None:
    choice = ModelResolver.from_file().resolve("fast")
    assert choice.model_id == "claude-sonnet-4-6"
    assert choice.source == "strategy:fast"
