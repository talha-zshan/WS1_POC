"""Unit tests for the GitHub MCP client factory (config-sourced connection).

The factory now reads its connection spec from config/mcp.yaml (injectable here).
It must fail fast without the PAT and otherwise build a (lazy) client without
spawning Docker.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from chatbot.tools.github_mcp import build_github_mcp_client
from chatbot.tools.mcp_client import McpClient
from chatbot.tools.mcp_config import McpConfig

_GITHUB_YAML = """
    version: "test"
    servers:
      github:
        command: docker
        args: [run, -i, --rm, -e, GITHUB_PERSONAL_ACCESS_TOKEN, img@sha256:abc, stdio]
        required_env: [GITHUB_PERSONAL_ACCESS_TOKEN]
"""


def _cfg(tmp_path: Path) -> McpConfig:
    path = tmp_path / "mcp.yaml"
    path.write_text(textwrap.dedent(_GITHUB_YAML))
    return McpConfig.from_file(path)


def test_build_github_client_requires_the_pat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_PERSONAL_ACCESS_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="GITHUB_PERSONAL_ACCESS_TOKEN"):
        build_github_mcp_client(_cfg(tmp_path))


def test_build_github_client_constructs_lazily_from_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "x")
    client = build_github_mcp_client(_cfg(tmp_path))
    # constructed lazily — no Docker spawn until the first call
    assert isinstance(client, McpClient)
    assert client.server_version is None
