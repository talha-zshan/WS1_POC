"""Unit tests for the local user-skill store (chatbot.skills.store_interface)."""
from __future__ import annotations

from pathlib import Path

from chatbot.skills.store_interface import LocalSkillStore

_FRAGMENT = "---\nname: {name}\nversion: 1.0.0\n---\n{body}\n"


def _write_user_skill(root: Path, user_id: str, name: str, body: str = "B") -> None:
    user_dir = root / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / f"{name}.md").write_text(
        _FRAGMENT.format(name=name, body=body), encoding="utf-8"
    )


def test_returns_empty_when_user_has_no_directory(tmp_path: Path) -> None:
    store = LocalSkillStore(tmp_path)
    assert store.get_user_skills("nobody") == ()


def test_returns_empty_when_user_directory_is_empty(tmp_path: Path) -> None:
    (tmp_path / "u-1").mkdir()
    store = LocalSkillStore(tmp_path)
    assert store.get_user_skills("u-1") == ()


def test_loads_all_user_fragments_sorted_by_filename(tmp_path: Path) -> None:
    _write_user_skill(tmp_path, "u-1", "bravo")
    _write_user_skill(tmp_path, "u-1", "alpha")
    store = LocalSkillStore(tmp_path)

    names = [f.name for f in store.get_user_skills("u-1")]
    assert names == ["alpha", "bravo"]  # sorted by filename for determinism


def test_ignores_non_markdown_files(tmp_path: Path) -> None:
    _write_user_skill(tmp_path, "u-1", "real")
    (tmp_path / "u-1" / "notes.txt").write_text("ignore me", encoding="utf-8")
    store = LocalSkillStore(tmp_path)

    assert [f.name for f in store.get_user_skills("u-1")] == ["real"]


def test_users_are_isolated_by_id(tmp_path: Path) -> None:
    _write_user_skill(tmp_path, "u-1", "mine")
    store = LocalSkillStore(tmp_path)

    assert [f.name for f in store.get_user_skills("u-1")] == ["mine"]
    assert store.get_user_skills("u-2") == ()


def test_user_id_that_escapes_the_root_reads_nothing(tmp_path: Path) -> None:
    # A traversal-style user_id must not read outside the store root (security).
    secret_dir = tmp_path.parent / "secret"
    secret_dir.mkdir(exist_ok=True)
    (secret_dir / "leak.md").write_text(
        _FRAGMENT.format(name="leak", body="X"), encoding="utf-8"
    )
    store = LocalSkillStore(tmp_path)

    assert store.get_user_skills("../secret") == ()


def test_empty_user_id_reads_nothing(tmp_path: Path) -> None:
    # An empty user_id must not resolve to the store root itself (security).
    _write_user_skill(tmp_path, "u-1", "mine")
    store = LocalSkillStore(tmp_path)

    assert store.get_user_skills("") == ()
