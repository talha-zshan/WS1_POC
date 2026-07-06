"""Unit tests for external-write path validation (flagship guard a).

The writer's ``extract_files`` returns model-supplied paths UNVALIDATED by
contract; any consumer that hands them to an external system (the GitHub
write tools) must reject unsafe shapes first. ``check_relative_path`` is that
guard: a pure textual check — no filesystem — returning ``None`` for a safe
repo-relative path or a short rejection reason otherwise.
"""
from __future__ import annotations

import pytest

from chatbot.validation.paths import check_relative_path


@pytest.mark.parametrize(
    "path",
    [
        "app.py",
        "src/app.py",
        "a/b/c/d/e.txt",
        "docs/release notes.md",  # spaces inside a segment are legal
        "src/__init__.py",
        "a-b_c.1.py",
        ".github/workflows/ci.yml",  # dotfile segment is not a "." segment
        "..hidden/notes.md",  # leading dots in a NAME are not traversal
    ],
)
def test_safe_relative_paths_are_accepted(path: str) -> None:
    assert check_relative_path(path) is None


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/etc/passwd",
        "//server/share",
        "C:\\Windows\\system32",
        "C:/Windows/system32",
        "src\\app.py",  # any backslash: Windows-separator smuggling
        "~",
        "~/notes.md",
        "..",
        "../escape.py",
        "a/../../b",
        "src/..",
        "a\x00b",
        "a\nb.py",
        "a\x85b.py",  # C1 control (NEL)
        "a\u200bb.py",  # zero-width space (Cf) — invisible in a PR diff
        "src/\u202eyp.txt",  # right-to-left override (Cf) — filename spoofing
        ".",
        "./app.py",  # "." segments: non-normalised, reject rather than guess
        "a/./b",
        "a//b",  # empty segment
        "a/",  # trailing slash = empty final segment
    ],
)
def test_unsafe_paths_are_rejected_with_a_reason(path: str) -> None:
    reason = check_relative_path(path)
    assert isinstance(reason, str)
    assert reason  # non-empty human-readable reason


def test_overlong_path_is_rejected() -> None:
    reason = check_relative_path("a/" * 300 + "f.py")
    assert isinstance(reason, str)
    assert "long" in reason
