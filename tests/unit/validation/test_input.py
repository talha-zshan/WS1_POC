"""Unit tests for input validation."""
from __future__ import annotations

from chatbot.validation.input import validate_input

_TEN_MB = 10 * 1024 * 1024


def test_non_empty_text_passes() -> None:
    checkpoint = validate_input(
        input_text="how many cm in 5 meters",
        attachments=(),
        max_attachment_bytes=_TEN_MB,
        at="t0",
    )
    assert checkpoint.result == "pass"
    assert checkpoint.halted is False
    assert checkpoint.stage == "input"


def test_empty_text_without_attachments_fails_and_halts() -> None:
    checkpoint = validate_input(
        input_text="   ",
        attachments=(),
        max_attachment_bytes=_TEN_MB,
        at="t0",
    )
    assert checkpoint.result == "fail"
    assert checkpoint.halted is True
    assert checkpoint.findings


def test_empty_text_with_an_attachment_is_well_formed() -> None:
    checkpoint = validate_input(
        input_text="",
        attachments=({"name": "a.pdf", "size_bytes": 10},),
        max_attachment_bytes=_TEN_MB,
        at="t0",
    )
    assert checkpoint.result == "pass"


def test_oversized_attachment_fails_and_halts() -> None:
    checkpoint = validate_input(
        input_text="see attached",
        attachments=({"name": "big.bin", "size_bytes": _TEN_MB + 1},),
        max_attachment_bytes=_TEN_MB,
        at="t0",
    )
    assert checkpoint.result == "fail"
    assert checkpoint.halted is True
    assert any("over the" in f for f in checkpoint.findings)


def test_checks_do_not_include_type_gating() -> None:
    # PRD §12.1: no attachment type gate in WS1.
    checkpoint = validate_input(
        input_text="hi", attachments=(), max_attachment_bytes=_TEN_MB, at="t0"
    )
    assert "attachment_type_allowed" not in checkpoint.checks
