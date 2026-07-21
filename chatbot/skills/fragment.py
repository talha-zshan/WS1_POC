"""Skill fragments — a single composable instruction unit (PRD §11).

A fragment is a Markdown file with a YAML frontmatter header carrying its
identity (``name`` + ``version``) and a body holding the instruction text the
model receives. Fragments are the atoms the composer concatenates, in a fixed
tier order, into the system prompt (see ``composer.py``).

The loader is deliberately strict: a fragment missing its frontmatter, name, or
version is a malformed authoring error and fails fast rather than silently
contributing an unidentifiable instruction to an audited prompt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

# Frontmatter: a leading ``---`` fenced YAML block, then the body. Non-greedy so
# a ``---`` inside the body does not terminate the header early. MULTILINE so the
# closing ``---`` is matched as its own line, which also admits an empty block
# (``---\n---``) — that then fails on the missing ``name`` with a precise error.
_FRONTMATTER = re.compile(
    r"\A\s*---[ \t]*\n(.*?)\n?^---[ \t]*$\n?(.*)\Z", re.DOTALL | re.MULTILINE
)

# A skill name becomes a filename (``<name>.md``) and a trace token
# (``<tier>:<name>``), so it must be a single safe path segment — no separators,
# no ``..`` traversal, no leading dot. This is the parse-boundary guard that
# keeps an attacker-authored ``name`` from escaping the user-skill directory.
_NAME = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]*\Z")

# The optional discovery index (D13): a short, author- or agent-written blurb the
# skill tool shows so react/deep can judge relevance WITHOUT loading the body.
# Capped so the catalog the agent scans stays cheap and the signal stays crisp.
_MAX_DESCRIPTION_CHARS = 200


def is_valid_skill_name(name: str) -> bool:
    """True if ``name`` is a safe single path segment / trace token."""
    return bool(_NAME.match(name)) and ".." not in name


@dataclass(frozen=True)
class SkillFragment:
    name: str
    version: str
    body: str
    # Optional one-line discovery blurb (D13). Empty when the fragment predates
    # the field; the write path fills it (author-provided or agent-generated).
    description: str = ""


def load_fragment(path: Path) -> SkillFragment:
    """Parse one ``.md`` fragment file into a ``SkillFragment``.

    Raises ``FileNotFoundError`` if the file is missing and ``ValueError`` if the
    frontmatter is absent or missing ``name`` / ``version``.
    """
    return parse_fragment(path.read_text(encoding="utf-8"), source=str(path))


def parse_fragment(text: str, *, source: str) -> SkillFragment:
    """Parse fragment ``text`` into a ``SkillFragment`` (``source`` labels errors).

    The in-memory counterpart of :func:`load_fragment`, for a write path that
    ingests skill content submitted directly (e.g. the web UI) without a file on
    disk. Raises ``ValueError`` if the frontmatter is absent or missing
    ``name`` / ``version``, or the name is unsafe.
    """
    metadata, body = _split_frontmatter(text, source)

    name = metadata.get("name")
    version = metadata.get("version")
    if not name:
        raise ValueError(f"skill fragment missing 'name': {source}")
    if not version:
        raise ValueError(f"skill fragment missing 'version': {source}")
    if not is_valid_skill_name(str(name)):
        raise ValueError(f"skill fragment has an unsafe 'name' {name!r}: {source}")
    description = metadata.get("description")
    description_text = (
        str(description).strip()[:_MAX_DESCRIPTION_CHARS] if description else ""
    )
    return SkillFragment(
        name=str(name),
        version=str(version),
        body=body.strip(),
        description=description_text,
    )


def load_fragments(directory: Path) -> tuple[SkillFragment, ...]:
    """Load every ``*.md`` fragment in ``directory``, sorted by filename.

    Sorting gives a deterministic composition order. A missing directory is not
    an error — a tier with no fragments simply contributes nothing.
    """
    if not directory.is_dir():
        return ()
    paths = sorted(directory.glob("*.md"), key=lambda p: p.name)
    return tuple(load_fragment(path) for path in paths)


def _split_frontmatter(text: str, source: str) -> tuple[dict[str, object], str]:
    match = _FRONTMATTER.match(text)
    if match is None:
        raise ValueError(f"skill fragment missing YAML frontmatter: {source}")
    metadata = yaml.safe_load(match.group(1)) or {}
    if not isinstance(metadata, dict):
        raise ValueError(f"skill fragment frontmatter must be a mapping: {source}")
    return metadata, match.group(2)
