"""Small formatting helpers shared by the pipeline and strategies.

Kept separate so trace-facing summarisation has a single definition rather than
being copied into each strategy (DRY) — the react and deep-agent strategies
reuse it in later phases.
"""
from __future__ import annotations

_SUMMARY_LIMIT = 120


def summarise(text: str, *, limit: int = _SUMMARY_LIMIT) -> str:
    """Truncate ``text`` to ``limit`` chars for a trace summary field."""
    if len(text) <= limit:
        return text
    return text[:limit] + "..."
