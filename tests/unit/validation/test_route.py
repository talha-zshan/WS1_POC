"""Unit tests for route validation (PRD §13 check #2)."""
from __future__ import annotations

from chatbot.validation.route import validate_route


def test_fast_without_attachment_passes() -> None:
    check = validate_route(strategy_name="fast", has_attachments=False, at="t0")
    assert check.stage == "route"
    assert check.result == "pass"
    assert check.halted is False
    assert "attachment_routes_to_react" in check.checks


def test_attachment_routed_to_fast_fails_and_halts() -> None:
    check = validate_route(strategy_name="fast", has_attachments=True, at="t0")
    assert check.result == "fail"
    assert check.halted is True
    assert any("react" in f for f in check.findings)


def test_attachment_routed_to_react_passes() -> None:
    check = validate_route(strategy_name="react", has_attachments=True, at="t0")
    assert check.result == "pass"
    assert check.halted is False
