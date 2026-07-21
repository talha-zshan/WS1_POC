"""Unit tests for the flagship live-tool wiring (offline, fakes only).

Registration is config-driven at the server level (config/mcp.yaml); the per-server
tool wrappers stay hand-written. McpClient is lazy, so build_live_tools assembles
its wrappers without spawning Docker — these stay fully offline.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from chatbot.core.live_tools import (
    build_live_execution_tools,
    build_live_tools,
    github_toolset,
)
from chatbot.tools.interface import AccessMode, ActionTool, ExecutionTool
from chatbot.tools.mcp_config import McpConfig
from chatbot.tools.sandbox import DockerSandbox
from tests.helpers import FakeMcpClient

_GITHUB_YAML = """
    version: "test"
    servers:
      github:
        command: docker
        args: [run, -i, --rm, -e, GITHUB_PERSONAL_ACCESS_TOKEN, img@sha256:abc, stdio]
        required_env: [GITHUB_PERSONAL_ACCESS_TOKEN]
"""


def _cfg(tmp_path: Path, body: str) -> McpConfig:
    path = tmp_path / "mcp.yaml"
    path.write_text(textwrap.dedent(body))
    return McpConfig.from_file(path)


# --- per-server toolset (github) -----------------------------------------


def test_github_read_tools_are_read_only() -> None:
    read_tools, _ = github_toolset(FakeMcpClient())
    assert [tool.name for tool in read_tools] == ["github_get_file_contents"]
    assert all(tool.access_mode is AccessMode.READ for tool in read_tools)


def test_github_action_tools_are_exactly_the_gated_writes() -> None:
    # K.1 revision: the sandbox moved to the writer's execution toolset — the
    # lead's action bundle is writes ONLY (least privilege on the write seam).
    _, action_tools = github_toolset(FakeMcpClient())
    assert [tool.name for tool in action_tools] == [
        "github_create_branch",
        "github_push_files",
        "github_create_pull_request",
    ]
    assert all(tool.access_mode is AccessMode.WRITE for tool in action_tools)
    # every write is an ActionTool (records a linked ActionTaken) and none is
    # an ExecutionTool (the shape the loop refuses outright — gate bypass)
    assert all(isinstance(tool, ActionTool) for tool in action_tools)
    assert not any(isinstance(tool, ExecutionTool) for tool in action_tools)


# --- config-driven assembler ---------------------------------------------


def test_build_live_tools_assembles_configured_servers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # McpClient is lazy (no Docker spawn at construction) so this stays offline.
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "x")
    read_tools, action_tools = build_live_tools(_cfg(tmp_path, _GITHUB_YAML))
    assert [tool.name for tool in read_tools] == ["github_get_file_contents"]
    assert [tool.name for tool in action_tools] == [
        "github_create_branch",
        "github_push_files",
        "github_create_pull_request",
    ]


def test_build_live_tools_fails_fast_on_unregistered_server(tmp_path: Path) -> None:
    cfg = _cfg(
        tmp_path,
        """
        version: "test"
        servers:
          mystery:
            command: docker
            args: [run]
        """,
    )
    with pytest.raises(ValueError, match="no registered toolset"):
        build_live_tools(cfg)


def test_build_live_tools_requires_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_PERSONAL_ACCESS_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="GITHUB_PERSONAL_ACCESS_TOKEN"):
        build_live_tools(_cfg(tmp_path, _GITHUB_YAML))


# --- execution tools (unchanged — sandbox, not an MCP server) -------------


def test_live_execution_tools_are_the_sandbox() -> None:
    sandbox = DockerSandbox()
    assert build_live_execution_tools(sandbox=sandbox) == (sandbox,)


def test_default_sandbox_is_constructed_offline() -> None:
    # no docker daemon in unit tests: construction must not touch it
    tools = build_live_execution_tools()
    assert len(tools) == 1
    assert isinstance(tools[0], DockerSandbox)
