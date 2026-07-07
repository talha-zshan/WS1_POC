"""Unit tests for the web server wiring (showcase live-tools toggle).

``build_web_app`` is the production uvicorn entrypoint. It must pass the
``live_external_tools`` setting through to ``build_pipeline`` — OFF by default so
the default server, units, and CLI stay fully offline — and only touch ``.env``
for the PAT when live tools are actually requested. These tests monkeypatch
``build_pipeline`` so nothing real is spawned.
"""
from __future__ import annotations

from typing import Any

import pytest

import chatbot.web.server as server


@pytest.fixture
def spy_build_pipeline(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Replace build_pipeline with a spy that records its kwargs."""
    captured: dict[str, Any] = {}

    def _fake(settings: Any, **kwargs: Any) -> object:
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(server, "build_pipeline", _fake)
    # ChatService construction only stores its collaborators — a dummy pipeline
    # is fine for wiring tests (no request is processed here).
    monkeypatch.setattr(server, "ChatService", lambda **_: object())
    monkeypatch.setattr(server, "create_app", lambda **_: object())
    return captured


def test_offline_by_default_does_not_go_live(
    monkeypatch: pytest.MonkeyPatch, spy_build_pipeline: dict[str, Any]
) -> None:
    monkeypatch.setattr(server.settings, "live_external_tools", False)
    loaded: list[object] = []
    monkeypatch.setattr(
        "chatbot.tools.github_mcp.load_pat_from_dotenv",
        lambda root: loaded.append(root),
    )

    server.build_web_app()

    assert spy_build_pipeline["live_external_tools"] is False
    # the offline path must NOT touch .env for the PAT — guards against a future
    # refactor moving the loader outside the live-tools guard.
    assert loaded == []


def test_live_flag_is_passed_through_and_loads_the_pat(
    monkeypatch: pytest.MonkeyPatch, spy_build_pipeline: dict[str, Any]
) -> None:
    monkeypatch.setattr(server.settings, "live_external_tools", True)
    loaded: list[object] = []
    # patch the lazily-imported PAT loader at its source so no .env is read
    monkeypatch.setattr(
        "chatbot.tools.github_mcp.load_pat_from_dotenv",
        lambda root: loaded.append(root),
    )

    server.build_web_app()

    assert spy_build_pipeline["live_external_tools"] is True
    assert loaded, "the PAT loader must run before building live tools"
