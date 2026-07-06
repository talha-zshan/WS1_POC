"""Unit tests for the strategy and tool registries (the extension seams)."""
from __future__ import annotations

from typing import Any

import pytest

from chatbot.core.registries import StrategyRegistry, ToolRegistry
from chatbot.strategies.base import StrategyContext, StrategyResult
from chatbot.tools.interface import AccessMode


class _Strategy:
    @property
    def name(self) -> str:
        return "fast"

    def execute(self, context: StrategyContext) -> StrategyResult:
        return StrategyResult(response="ok")


class _Tool:
    @property
    def name(self) -> str:
        return "file_reader"

    @property
    def description(self) -> str:
        return "reads a file"

    @property
    def tool_type(self) -> str:
        return "builtin"

    @property
    def source(self) -> str:
        return "test"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.READ

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        return {}


def test_strategy_registry_register_get_and_list() -> None:
    registry = StrategyRegistry()
    registry.register(_Strategy())
    assert registry.get("fast") is not None
    assert registry.list_names() == ["fast"]


def test_strategy_registry_get_missing_returns_none() -> None:
    assert StrategyRegistry().get("nope") is None


def test_tool_registry_register_get_and_list() -> None:
    registry = ToolRegistry()
    registry.register(_Tool())
    assert registry.get("file_reader") is not None
    assert registry.list_names() == ["file_reader"]


def test_tool_registry_get_missing_returns_none() -> None:
    assert ToolRegistry().get("nope") is None


def test_strategy_registry_rejects_duplicate_name() -> None:
    registry = StrategyRegistry()
    registry.register(_Strategy())
    with pytest.raises(ValueError):
        registry.register(_Strategy())


def test_tool_registry_rejects_duplicate_name() -> None:
    registry = ToolRegistry()
    registry.register(_Tool())
    with pytest.raises(ValueError):
        registry.register(_Tool())
