"""Model resolution — static, config-driven, three-level (PRD §10).

Resolution order: ``agent override → strategy default → system default``.
Only the strategy level is populated today, but the resolver walks all three
levels from day one so per-agent selection later is a config edit, not a
rewrite. No dynamic/runtime model choice ever happens here — the model is fixed
by ``config/models.yaml`` and recorded (with its source) in every LLM call.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_CONFIG = _ROOT_DIR / "config" / "models.yaml"


@dataclass(frozen=True)
class ModelChoice:
    """The resolved model plus where in the hierarchy it came from."""

    model_id: str
    source: str


class ModelResolver:
    """Resolves a model id by walking agent → strategy → system default."""

    def __init__(self, config: dict[str, Any]) -> None:
        default = config.get("default")
        if not default:
            raise ValueError("models config has no system 'default'")
        self._default: str = str(default)
        self._strategies: dict[str, Any] = dict(config.get("strategies", {}))

    @classmethod
    def from_file(cls, path: Path = _DEFAULT_CONFIG) -> ModelResolver:
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict):
            raise ValueError(f"models config must be a mapping: {path}")
        return cls(data)

    @property
    def system_default(self) -> str:
        """The system-default model id — used by the router classifier (PRD §10)."""
        return self._default

    def resolve(self, strategy: str, agent: str | None = None) -> ModelChoice:
        strategy_config = self._strategies.get(strategy, {})

        if agent is not None:
            agents = strategy_config.get("agents", {})
            agent_model = agents.get(agent)
            if agent_model:
                return ModelChoice(str(agent_model), f"agent:{strategy}.{agent}")

        strategy_model = strategy_config.get("default")
        if strategy_model:
            return ModelChoice(str(strategy_model), f"strategy:{strategy}")

        return ModelChoice(self._default, "system_default")
