"""Unit tests for cost computation from the versioned pricing table."""
from __future__ import annotations

from typing import Any

import pytest

from chatbot.models.pricing import Pricing

_TABLE: dict[str, Any] = {
    "version": "test-v1",
    "models": {
        "m": {"input_per_mtok": 3.0, "output_per_mtok": 15.0},
    },
}


def test_cost_is_computed_per_million_tokens() -> None:
    cost = Pricing("test-v1", _TABLE["models"]).cost_for("m", 1_000_000, 1_000_000)
    assert cost.estimated_cost_usd == 18.0  # 3 + 15
    assert cost.total_input_tokens == 1_000_000
    assert cost.total_output_tokens == 1_000_000
    assert cost.pricing_table_version == "test-v1"


def test_cost_records_a_model_breakdown() -> None:
    cost = Pricing("test-v1", _TABLE["models"]).cost_for("m", 100, 50)
    assert len(cost.model_breakdown) == 1
    assert cost.model_breakdown[0].model == "m"
    assert cost.model_breakdown[0].input_tokens == 100


def test_unknown_model_raises() -> None:
    with pytest.raises(ValueError, match="no pricing"):
        Pricing("test-v1", _TABLE["models"]).cost_for("unknown", 1, 1)


def test_from_file_prices_the_real_fast_model() -> None:
    pricing = Pricing.from_file()
    cost = pricing.cost_for("claude-sonnet-4-6", 1_000_000, 0)
    assert cost.estimated_cost_usd == 3.0
    assert cost.pricing_table_version
