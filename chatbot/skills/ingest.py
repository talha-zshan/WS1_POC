"""User-skill ingestion — the POC write path (PRD §11.2, Decision F, Stage 2).

This module lives entirely OUTSIDE the request pipeline. It never touches the
LLM or the trace; it just copies validated skill files into the local user-skill
store that the read path (``LocalSkillStore``) later reads. It exists to prove
the store is genuinely source-agnostic and additive: a write path can drop a new
user skill in with zero change to the Stage 1 read path.

It is deliberately minimal for the POC — a parse-check plus the shared
containment guard, no validation/security review gate (that is the deferred Q1
contribution-policy question, PRD §11.3).
"""
from __future__ import annotations

from pathlib import Path

from chatbot.skills.fragment import (
    SkillFragment,
    is_valid_skill_name,
    load_fragment,
    parse_fragment,
)
from chatbot.skills.store_interface import user_skill_dir


def add_user_skill(*, source: Path, user_id: str, store_root: Path) -> SkillFragment:
    """Copy a validated skill file into ``<store_root>/<user_id>/<name>.md``.

    The file is parse-checked first (``FileNotFoundError`` if missing,
    ``ValueError`` if malformed) so a bad fragment never reaches the store. The
    stored file is named by the skill's own name, so re-adding a skill with the
    same name updates it in place. Raises ``ValueError`` for an unsafe
    ``user_id``. Returns the parsed fragment.
    """
    fragment = load_fragment(source)
    directory = _require_user_dir(store_root, user_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{fragment.name}.md"
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return fragment


def add_user_skill_content(
    *, content: str, user_id: str, store_root: Path
) -> SkillFragment:
    """Ingest a skill from in-memory ``content`` — the web/UI write path.

    Same guarantees as :func:`add_user_skill` but without a file on disk: the
    content is parse-checked first (``ValueError`` if malformed), then written to
    ``<store_root>/<user_id>/<name>.md`` (re-adding a same-named skill updates it
    in place). Raises ``ValueError`` for an unsafe ``user_id`` or skill name.
    """
    fragment = parse_fragment(content, source=f"<user_skill:{user_id}>")
    directory = _require_user_dir(store_root, user_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{fragment.name}.md"
    target.write_text(content, encoding="utf-8")
    return fragment


def remove_user_skill(*, name: str, user_id: str, store_root: Path) -> bool:
    """Delete ``<store_root>/<user_id>/<name>.md`` if present.

    Returns ``True`` if a file was removed, ``False`` if it was already absent.
    Raises ``ValueError`` for an unsafe ``user_id`` or ``name``. Write-path only
    — the read path simply stops seeing the fragment on the next request.
    """
    directory = _require_user_dir(store_root, user_id)
    # ``name`` is caller-supplied (demo / CLI), not parsed from a fragment, so it
    # must be validated here before it becomes a path segment.
    if not is_valid_skill_name(name):
        raise ValueError(f"invalid skill name: {name!r}")
    target = directory / f"{name}.md"
    if target.exists():
        target.unlink()
        return True
    return False


def _require_user_dir(store_root: Path, user_id: str) -> Path:
    directory = user_skill_dir(store_root, user_id)
    if directory is None:
        raise ValueError(f"invalid user_id: {user_id!r}")
    return directory
