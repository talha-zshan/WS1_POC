"""Skill registry — assembles the three tiers and resolves the system prompt.

The registry is the single seam the fast strategy talks to. It knows where each
tier lives:

* **strategy** skills ship with the code under ``strategies/<name>/skills/``
* **org** skills ship with the code under ``skills/org/``
* **user** skills come from the source-agnostic ``SkillStore`` (PRD §11.2)

``resolve`` reads all three and hands them to the composer. The per-tier
accessors are public so callers (and demos) can inspect a single tier without
composing the whole prompt. ``with_defaults`` wires the shipped dev-controlled
paths relative to this package — never the current working directory — so it
behaves identically regardless of where the process was started.
"""
from __future__ import annotations

from pathlib import Path

from chatbot.skills.composer import compose
from chatbot.skills.fragment import SkillFragment, load_fragments
from chatbot.skills.store_interface import SkillStore
from chatbot.tracing.schema import SkillsResolved

_PACKAGE_DIR = Path(__file__).resolve().parent


class SkillRegistry:
    def __init__(
        self,
        *,
        strategies_root: Path,
        org_dir: Path,
        store: SkillStore | None = None,
    ) -> None:
        self._strategies_root = strategies_root
        self._org_dir = org_dir
        self._store = store

    @classmethod
    def with_defaults(cls, store: SkillStore | None = None) -> SkillRegistry:
        """Wire the shipped strategy + org skill directories (package-relative)."""
        return cls(
            strategies_root=_PACKAGE_DIR.parent / "strategies",
            org_dir=_PACKAGE_DIR / "org",
            store=store,
        )

    def strategy_skills(self, strategy: str) -> tuple[SkillFragment, ...]:
        return load_fragments(self._strategies_root / strategy / "skills")

    def org_skills(self) -> tuple[SkillFragment, ...]:
        return load_fragments(self._org_dir)

    def user_skills(self, user_id: str) -> tuple[SkillFragment, ...]:
        if self._store is None:
            return ()
        return self._store.get_user_skills(user_id)

    def resolve(self, strategy: str, user_id: str) -> tuple[str, SkillsResolved]:
        """Compose the system prompt for ``strategy`` and ``user_id``."""
        return compose(
            self.strategy_skills(strategy),
            self.org_skills(),
            self.user_skills(user_id),
        )

    def resolve_always_on(self, strategy: str) -> tuple[str, SkillsResolved]:
        """Compose only the always-on tiers (strategy + org).

        react/deep pull user skills on demand via the skill tool (D10), so the
        user tier is intentionally empty here — ``user_skills`` in the resulting
        ``SkillsResolved`` is ``()``. Fast, by contrast, uses :meth:`resolve` to
        inject all three tiers always-on.
        """
        return compose(self.strategy_skills(strategy), self.org_skills(), ())
