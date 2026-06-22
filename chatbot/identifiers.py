"""Identifier validation — a small leaf utility with no dependencies.

Identifiers like ``conversation_id`` and ``trace_id`` end up as filenames in the
stores. Anything user-influenced must be validated before it touches the
filesystem, or a value like ``"../../etc/passwd"`` could escape the store
directory (path traversal). Allowed: letters, digits, underscore, hyphen.
"""
from __future__ import annotations

import re

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]+$")


def validate_identifier(value: str, *, kind: str = "identifier") -> str:
    """Return ``value`` if it is a safe identifier, else raise ``ValueError``.

    Safe means non-empty and composed only of ``[A-Za-z0-9_-]`` — which rules
    out path separators and ``.``/``..`` traversal segments.
    """
    if not _SAFE_IDENTIFIER.fullmatch(value):
        raise ValueError(f"unsafe {kind}: {value!r}")
    return value
