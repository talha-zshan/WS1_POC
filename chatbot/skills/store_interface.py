"""Source-agnostic user-skill store (PRD §11.2, Decision A).

User skills live outside the source tree as data, keyed by ``user_id`` and read
fresh at each request through a narrow interface. The read path never knows or
cares where the data comes from — for the POC it is a local directory
(``LocalSkillStore``); a future remote source (a repo, a database) drops in
behind the same ``SkillStore`` protocol without touching any caller.

``user_skill_dir`` is the shared containment guard used by both the read store
and the ingest write path: it maps ``(root, user_id)`` to a per-user directory,
or ``None`` when the ``user_id`` is empty or would escape the store root. This
keeps a hostile or malformed ``user_id`` from ever resolving to the store root or
somewhere outside it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from chatbot.skills.fragment import SkillFragment, load_fragments


class SkillStore(Protocol):
    def get_user_skills(self, user_id: str) -> tuple[SkillFragment, ...]: ...


def user_skill_dir(root: Path, user_id: str) -> Path | None:
    """Per-user directory under ``root``, or ``None`` if ``user_id`` is unsafe.

    Returns ``None`` for an empty ``user_id`` (which would otherwise resolve to
    the store root) or one that escapes the root via traversal (``../x``).
    """
    if not user_id:
        return None
    root_resolved = root.resolve()
    candidate = (root / user_id).resolve()
    if candidate == root_resolved or not candidate.is_relative_to(root_resolved):
        return None
    return candidate


class LocalSkillStore:
    """Reads user skills from ``<root>/<user_id>/*.md`` on the local disk."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def get_user_skills(self, user_id: str) -> tuple[SkillFragment, ...]:
        directory = user_skill_dir(self._root, user_id)
        if directory is None:
            return ()
        return load_fragments(directory)
