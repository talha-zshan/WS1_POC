"""Router config loader — the classifier's per-route shape grounding as data.

``config/router.yaml`` holds one SHAPE description per route: supplementary
grounding that helps the cheap classifier answer Decision J's Q1/Q2 rubric. The
rubric itself stays in :mod:`chatbot.core.classifier` — only the tunable
per-route copy is config. Mirrors the ``config/models.yaml`` / ``config/mcp.yaml``
pattern: static YAML, loaded once at pipeline construction, no runtime discovery.

This module deliberately knows nothing about which route names are valid — it
loads and type-checks the mapping, and the classifier (which owns the route
vocabulary) validates coverage. That keeps the dependency one-way.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_CONFIG = _ROOT_DIR / "config" / "router.yaml"


class RouterConfig:
    """The router's classifier config, loaded from ``config/router.yaml``."""

    def __init__(self, config: dict[str, Any]) -> None:
        shapes = config.get("strategy_shapes")
        if not isinstance(shapes, dict):
            raise ValueError("router config has no 'strategy_shapes' mapping")
        cleaned: dict[str, str] = {}
        for route, text in shapes.items():
            # YAML would happily read `yes:` as the boolean True; stringifying
            # that would defer the failure to the classifier's route-coverage
            # check, which then names the wrong layer and loses the bad key.
            if not isinstance(route, str):
                raise ValueError(f"router config route key must be a string: {route!r}")
            # A present-but-null entry (`fast:` with nothing after it) parses to
            # None; that is a config error worth naming, not an empty prompt line.
            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"router config shape for {route!r} must be a non-empty string"
                )
            cleaned[route] = " ".join(text.split())
        self._strategy_shapes = cleaned

    @classmethod
    def from_file(cls, path: Path = _DEFAULT_CONFIG) -> RouterConfig:
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict):
            raise ValueError(f"router config must be a mapping: {path}")
        return cls(data)

    @property
    def strategy_shapes(self) -> dict[str, str]:
        """Route name -> its shape description (a copy; callers cannot mutate)."""
        return dict(self._strategy_shapes)
