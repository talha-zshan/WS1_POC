"""Unit tests for the skill registry (chatbot.skills.registry)."""
from __future__ import annotations

from pathlib import Path

from chatbot.skills.registry import SkillRegistry
from chatbot.skills.store_interface import LocalSkillStore

_FRAGMENT = "---\nname: {name}\nversion: 1.0.0\n---\n{body}\n"


def _write_user_skill(root: Path, user_id: str, name: str) -> None:
    user_dir = root / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / f"{name}.md").write_text(
        _FRAGMENT.format(name=name, body="U"), encoding="utf-8"
    )


def test_resolves_strategy_and_org_with_empty_user_tier() -> None:
    registry = SkillRegistry.with_defaults()  # no store -> empty user tier

    _, resolved = registry.resolve("fast", "u-1")

    assert [r.name for r in resolved.strategy_skills] == ["direct-answer"]
    assert [r.name for r in resolved.org_skills] == ["communication-standard"]
    assert resolved.user_skills == ()


def test_includes_user_skills_from_the_store(tmp_path: Path) -> None:
    _write_user_skill(tmp_path, "u-1", "my-preference")
    registry = SkillRegistry.with_defaults(LocalSkillStore(tmp_path))

    _, resolved = registry.resolve("fast", "u-1")

    assert [r.name for r in resolved.user_skills] == ["my-preference"]
    assert "user:my-preference" in resolved.composition_order


def test_unknown_strategy_has_no_strategy_skills() -> None:
    registry = SkillRegistry.with_defaults()

    _, resolved = registry.resolve("does-not-exist", "u-1")

    assert resolved.strategy_skills == ()
    assert [r.name for r in resolved.org_skills] == ["communication-standard"]


def test_default_paths_resolve_the_shipped_fast_and_org_skills() -> None:
    registry = SkillRegistry.with_defaults()

    assert [f.name for f in registry.strategy_skills("fast")] == ["direct-answer"]
    assert [f.name for f in registry.org_skills()] == ["communication-standard"]
