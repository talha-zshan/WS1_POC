"""Unit tests for the flagship live-tool wiring (offline, fakes only)."""
from __future__ import annotations

from typing import Any

from chatbot.core.live_tools import (
    build_live_action_tools,
    build_live_execution_tools,
    build_live_read_tools,
)
from chatbot.tools.interface import AccessMode, ActionTool, ExecutionTool
from chatbot.tools.mcp_client import McpClient
from chatbot.tools.sandbox import DockerSandbox


class _NoopTransport:
    def send(self, message: dict[str, Any]) -> None:  # pragma: no cover
        raise AssertionError("wiring tests never talk to a server")

    def receive(self) -> dict[str, Any]:  # pragma: no cover
        raise AssertionError("wiring tests never talk to a server")

    def close(self) -> None:
        pass


def _client() -> McpClient:
    return McpClient(transport=_NoopTransport())


def test_live_read_tools_are_read_only() -> None:
    tools = build_live_read_tools(_client())
    assert [tool.name for tool in tools] == ["github_get_file_contents"]
    assert all(tool.access_mode is AccessMode.READ for tool in tools)


def test_live_action_tools_are_exactly_the_gated_writes() -> None:
    # K.1 revision: the sandbox moved to the writer's execution toolset — the
    # lead's action bundle is writes ONLY (least privilege on the write seam).
    tools = build_live_action_tools(_client())
    assert [tool.name for tool in tools] == [
        "github_create_branch",
        "github_push_files",
        "github_create_pull_request",
    ]
    assert all(tool.access_mode is AccessMode.WRITE for tool in tools)
    # every write is an ActionTool (records a linked ActionTaken) and none is
    # an ExecutionTool (the shape the loop refuses outright — gate bypass)
    assert all(isinstance(tool, ActionTool) for tool in tools)
    assert not any(isinstance(tool, ExecutionTool) for tool in tools)


def test_live_execution_tools_are_the_sandbox() -> None:
    sandbox = DockerSandbox()
    assert build_live_execution_tools(sandbox=sandbox) == (sandbox,)


def test_default_sandbox_is_constructed_offline() -> None:
    # no docker daemon in unit tests: construction must not touch it
    tools = build_live_execution_tools()
    assert len(tools) == 1
    assert isinstance(tools[0], DockerSandbox)
