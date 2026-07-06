"""Unit tests for the trace hashing helpers."""
from __future__ import annotations

from chatbot.tracing.hashing import hash_bytes, hash_json, hash_text


def test_hash_text_returns_sha256_prefixed_64_hex() -> None:
    # Act
    digest = hash_text("hello")

    # Assert
    assert digest.startswith("sha256:")
    assert len(digest) == len("sha256:") + 64


def test_hash_text_is_deterministic_for_same_input() -> None:
    assert hash_text("same input") == hash_text("same input")


def test_hash_text_differs_for_different_input() -> None:
    assert hash_text("one") != hash_text("two")


def test_hash_bytes_matches_known_sha256_of_empty_input() -> None:
    # sha256("") is a well-known constant
    expected = "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert hash_bytes(b"") == expected


def test_hash_json_is_independent_of_key_order() -> None:
    # Arrange
    a = {"x": 1, "y": 2}
    b = {"y": 2, "x": 1}

    # Act / Assert
    assert hash_json(a) == hash_json(b)


def test_hash_json_differs_for_different_content() -> None:
    assert hash_json({"x": 1}) != hash_json({"x": 2})


def test_hash_json_handles_nested_structures() -> None:
    obj = {"a": [1, 2, {"b": "c"}], "d": None}
    assert hash_json(obj).startswith("sha256:")
