"""Unit tests for user-skill ingestion (chatbot.skills.ingest)."""
from __future__ import annotations

from pathlib import Path

import pytest

from chatbot.skills.ingest import add_user_skill, remove_user_skill
from chatbot.skills.registry import SkillRegistry
from chatbot.skills.store_interface import LocalSkillStore

_FRAGMENT = "---\nname: {name}\nversion: {version}\n---\n{body}\n"


def _source(tmp_path: Path, name: str, version: str = "1.0.0", body: str = "B") -> Path:
    path = tmp_path / "incoming.md"
    path.write_text(
        _FRAGMENT.format(name=name, version=version, body=body), encoding="utf-8"
    )
    return path


def _add(tmp_path: Path, store_root: Path, name: str, *, user_id: str = "u-1") -> None:
    add_user_skill(
        source=_source(tmp_path, name), user_id=user_id, store_root=store_root
    )


def test_copies_a_valid_skill_into_the_users_store(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    source = _source(tmp_path, "tone")

    fragment = add_user_skill(source=source, user_id="u-1", store_root=store_root)

    assert fragment.name == "tone"
    assert (store_root / "u-1" / "tone.md").exists()


def test_ingested_skill_is_read_back_by_the_store(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "tone")

    fragments = LocalSkillStore(store_root).get_user_skills("u-1")
    assert [f.name for f in fragments] == ["tone"]


def test_ingested_skill_is_composed_by_the_registry(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "tone")

    registry = SkillRegistry.with_defaults(LocalSkillStore(store_root))
    _, resolved = registry.resolve("fast", "u-1")

    assert "user:tone" in resolved.composition_order


def test_re_adding_a_skill_updates_it(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    add_user_skill(
        source=_source(tmp_path, "tone", version="1.0.0"),
        user_id="u-1",
        store_root=store_root,
    )
    add_user_skill(
        source=_source(tmp_path, "tone", version="2.0.0"),
        user_id="u-1",
        store_root=store_root,
    )

    fragments = LocalSkillStore(store_root).get_user_skills("u-1")
    assert len(fragments) == 1
    assert fragments[0].version == "2.0.0"  # updated in place


def test_rejects_a_malformed_skill_file(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    bad = tmp_path / "bad.md"
    bad.write_text("no frontmatter here", encoding="utf-8")

    with pytest.raises(ValueError):
        add_user_skill(source=bad, user_id="u-1", store_root=store_root)
    assert not (store_root / "u-1").exists()  # nothing written


def test_rejects_a_missing_source_file(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    with pytest.raises(FileNotFoundError):
        add_user_skill(
            source=tmp_path / "nope.md", user_id="u-1", store_root=store_root
        )


def test_rejects_a_user_id_that_escapes_the_root(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    source = _source(tmp_path, "tone")

    with pytest.raises(ValueError, match="user_id"):
        add_user_skill(source=source, user_id="../escape", store_root=store_root)
    assert not (store_root.parent / "escape").exists()  # nothing written outside


def test_rejects_an_empty_user_id(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    with pytest.raises(ValueError, match="user_id"):
        add_user_skill(
            source=_source(tmp_path, "tone"), user_id="", store_root=store_root
        )


def test_rejects_a_skill_whose_name_escapes_the_user_dir(tmp_path: Path) -> None:
    # The skill name is attacker-controlled (frontmatter). A traversal name must
    # be rejected before any write, so it cannot land outside the user dir.
    store_root = tmp_path / "store"
    malicious = tmp_path / "evil.md"
    malicious.write_text(
        _FRAGMENT.format(name="../escape", version="1.0.0", body="X"),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unsafe"):
        add_user_skill(source=malicious, user_id="u-1", store_root=store_root)
    assert not (store_root / "escape.md").exists()  # nothing written outside


def test_remove_deletes_an_existing_skill(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "tone")

    removed = remove_user_skill(name="tone", user_id="u-1", store_root=store_root)

    assert removed is True
    assert not (store_root / "u-1" / "tone.md").exists()


def test_remove_returns_false_when_skill_is_absent(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "keep")

    removed = remove_user_skill(name="ghost", user_id="u-1", store_root=store_root)

    assert removed is False
    assert (store_root / "u-1" / "keep.md").exists()  # unrelated skill untouched


def test_remove_makes_the_read_path_stop_seeing_the_skill(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "tone")
    remove_user_skill(name="tone", user_id="u-1", store_root=store_root)

    registry = SkillRegistry.with_defaults(LocalSkillStore(store_root))
    _, resolved = registry.resolve("fast", "u-1")

    assert resolved.user_skills == ()
    assert "user:tone" not in resolved.composition_order


def test_remove_rejects_a_user_id_that_escapes_the_root(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    with pytest.raises(ValueError, match="user_id"):
        remove_user_skill(name="tone", user_id="../escape", store_root=store_root)


def test_remove_rejects_an_empty_user_id(tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    with pytest.raises(ValueError, match="user_id"):
        remove_user_skill(name="tone", user_id="", store_root=store_root)


def test_remove_rejects_an_unsafe_skill_name(tmp_path: Path) -> None:
    # remove's name comes straight from caller input, so a traversal name must
    # be rejected before it becomes a path segment (security).
    store_root = tmp_path / "store"
    _add(tmp_path, store_root, "keep")

    with pytest.raises(ValueError, match="skill name"):
        remove_user_skill(name="../keep", user_id="u-1", store_root=store_root)
    assert (store_root / "u-1" / "keep.md").exists()  # nothing deleted
