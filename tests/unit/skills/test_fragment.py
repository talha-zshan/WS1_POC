"""Unit tests for the skill fragment loader (chatbot.skills.fragment)."""
from __future__ import annotations

from pathlib import Path

import pytest

from chatbot.skills.fragment import load_fragment

_VALID = """---
name: direct-answer
version: 1.0.0
---
Answer directly and concisely.
"""


def _write(tmp_path: Path, text: str, name: str = "frag.md") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_name_version_and_body(tmp_path: Path) -> None:
    fragment = load_fragment(_write(tmp_path, _VALID))
    assert fragment.name == "direct-answer"
    assert fragment.version == "1.0.0"
    assert fragment.body == "Answer directly and concisely."


def test_body_is_stripped_of_surrounding_whitespace(tmp_path: Path) -> None:
    text = "---\nname: x\nversion: 1.0.0\n---\n\n\n   Body here.   \n\n"
    fragment = load_fragment(_write(tmp_path, text))
    assert fragment.body == "Body here."


def test_raises_when_frontmatter_is_missing(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="frontmatter"):
        load_fragment(_write(tmp_path, "Just a body, no frontmatter.\n"))


def test_raises_when_name_is_missing(tmp_path: Path) -> None:
    text = "---\nversion: 1.0.0\n---\nBody.\n"
    with pytest.raises(ValueError, match="name"):
        load_fragment(_write(tmp_path, text))


def test_raises_when_version_is_missing(tmp_path: Path) -> None:
    text = "---\nname: x\n---\nBody.\n"
    with pytest.raises(ValueError, match="version"):
        load_fragment(_write(tmp_path, text))


def test_raises_when_name_is_an_unsafe_path_segment(tmp_path: Path) -> None:
    # A name becomes a filename + trace token, so a traversal-style name must be
    # rejected at the parse boundary (security).
    text = "---\nname: ../escape\nversion: 1.0.0\n---\nBody.\n"
    with pytest.raises(ValueError, match="unsafe"):
        load_fragment(_write(tmp_path, text))
