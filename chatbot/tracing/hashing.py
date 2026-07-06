"""SHA-256 helpers for tamper-evident trace fields.

Every hash in the trace is rendered as ``sha256:<hex>`` so the algorithm is
self-describing in the audit record. JSON is hashed canonically (sorted keys,
no insignificant whitespace) so the same logical content always yields the same
digest regardless of field order.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

_PREFIX = "sha256:"


def hash_bytes(data: bytes) -> str:
    """Return ``sha256:<hex>`` for raw bytes."""
    return _PREFIX + hashlib.sha256(data).hexdigest()


def hash_text(text: str) -> str:
    """Return ``sha256:<hex>`` for a UTF-8 string."""
    return hash_bytes(text.encode("utf-8"))


def hash_json(obj: Any) -> str:
    """Return ``sha256:<hex>`` for a JSON-serialisable object.

    Keys are sorted and separators are compact so the digest depends only on
    the logical content, not on dict ordering or formatting.
    """
    canonical = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hash_text(canonical)
