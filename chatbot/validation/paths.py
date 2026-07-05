"""External-write path validation (flagship guard, PRD §13).

The writer specialist's ``extract_files`` returns model-supplied paths
UNVALIDATED by documented contract; the sandbox already contains its own
filesystem-resolving guard (``sandbox._safe_target``). This module is the
matching guard for consumers with NO local filesystem to resolve against —
the GitHub write tools, where a path is a repo-relative string sent to an
external system. The check is purely textual and strict: anything that is
not a plain, already-normalised, forward-slash relative path is rejected
rather than repaired.
"""
from __future__ import annotations

import re
import unicodedata

# GitHub caps reference/path lengths far higher, but a model-generated path
# beyond this is noise or an attack, never a real file in a small POC repo.
_MAX_PATH_CHARS = 512

_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")


def check_relative_path(path: str) -> str | None:
    """Return ``None`` if ``path`` is a safe repo-relative path, else a reason.

    Safe means: non-empty, within length bounds, no control or format
    characters, no backslashes, not absolute (POSIX ``/``, UNC, or
    drive-letter), no home expansion, and composed only of plain segments —
    no empty, ``.``, or ``..`` segments. The reason string is short and
    human-readable; callers fold it into their own error alongside the
    offending path.

    "Control or format" rejects the whole Unicode Cc/Cf space, not just ASCII
    controls — a zero-width space (U+200B) or right-to-left override (U+202E)
    is invisible in a PR diff and could spoof what a reviewer thinks they are
    approving, so it is treated as an attack, not a real filename.
    """
    if not path:
        return "empty path"
    if len(path) > _MAX_PATH_CHARS:
        return f"path too long (over {_MAX_PATH_CHARS} characters)"
    if any(unicodedata.category(ch) in ("Cc", "Cf") for ch in path):
        return "control or format character in path"
    if "\\" in path:
        return "backslash in path (forward slashes only)"
    if path.startswith("/"):
        return "absolute path"
    if _DRIVE_PREFIX.match(path):
        return "absolute path (drive prefix)"
    if path.startswith("~"):
        return "home-directory path"
    for segment in path.split("/"):
        if not segment:
            return "empty path segment"
        if segment == ".":
            return "'.' segment (path must be normalised)"
        if segment == "..":
            return "'..' traversal segment"
    return None
