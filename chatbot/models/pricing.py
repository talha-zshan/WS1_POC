"""Cost computation from a versioned pricing table (PRD §10, §15).

Turns token usage into a trace ``Cost``. The pricing table is a versioned
companion to ``models.yaml`` so every recorded cost is reproducible: the
``pricing_table_version`` lands in the trace alongside the dollar figure.

Fail-fast: a model with no pricing entry raises rather than silently recording
a zero cost — an unpriced model is a config gap we want to notice.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from chatbot.tracing.schema import Cost, ModelBreakdown

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_CONFIG = _ROOT_DIR / "config" / "pricing.yaml"
_TOKENS_PER_MILLION = 1_000_000


class Pricing:
    """Per-model token pricing, loaded from a versioned table."""

    def __init__(self, version: str, models: dict[str, Any]) -> None:
        self._version = version
        self._models = models

    @classmethod
    def from_file(cls, path: Path = _DEFAULT_CONFIG) -> Pricing:
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict):
            raise ValueError(f"pricing config must be a mapping: {path}")
        return cls(version=str(data.get("version", "")), models=data.get("models", {}))

    @property
    def version(self) -> str:
        return self._version

    def cost_for(self, model: str, input_tokens: int, output_tokens: int) -> Cost:
        rates = self._models.get(model)
        if rates is None:
            raise ValueError(f"no pricing entry for model: {model!r}")

        usd = (
            input_tokens / _TOKENS_PER_MILLION * float(rates["input_per_mtok"])
            + output_tokens / _TOKENS_PER_MILLION * float(rates["output_per_mtok"])
        )
        return Cost(
            total_input_tokens=input_tokens,
            total_output_tokens=output_tokens,
            estimated_cost_usd=round(usd, 6),
            pricing_table_version=self._version,
            model_breakdown=(
                ModelBreakdown(
                    model=model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                ),
            ),
        )
