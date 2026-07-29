"""Unit tests for the MCP client — now a sync facade over the ``mcp`` SDK.

WS1 talks to a locally-run MCP server (the GitHub MCP server, Decision K.1
option-b) through its OWN client — never the Anthropic SDK MCP connector, which
would run tools inside the API and break WS1's trace ownership. The client used to
be a hand-rolled JSON-RPC speaker; it is now :class:`McpClient`, a synchronous
facade over :class:`mcp.ClientSession` living in a background event-loop thread.

These units exercise the facade against a tiny local ``FastMCP`` server spawned as
a subprocess (offline: no Docker, no network — same spirit as the old
bash-subprocess robustness tests). The real github-mcp-server path is a separate
marked integration test. The protocol framing itself is now the SDK's
responsibility, so it is no longer tested here.
"""
from __future__ import annotations

import asyncio
import json
import sys
import textwrap
from concurrent.futures import Future
from pathlib import Path

import pytest
from mcp import StdioServerParameters

from chatbot.tools.mcp_client import (
    McpClient,
    McpError,
    extract_resource_text,
    extract_text_content,
)

# A minimal MCP server: one echo tool and one tool that raises (to exercise the
# server-reported tool-error path, which returns isError rather than raising).
_SERVER_SRC = textwrap.dedent(
    """
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("ws1-test-server")

    @server.tool()
    def echo(text: str) -> str:
        return text

    @server.tool()
    def boom() -> str:
        raise ValueError("kaboom")

    if __name__ == "__main__":
        server.run()
    """
)


@pytest.fixture
def server_params(tmp_path: Path) -> StdioServerParameters:
    script = tmp_path / "mcp_test_server.py"
    script.write_text(_SERVER_SRC)
    return StdioServerParameters(command=sys.executable, args=[str(script)])


def _client(server_params: StdioServerParameters) -> McpClient:
    return McpClient(server_params=server_params, read_timeout_s=15.0)


# --- handshake + lifecycle -----------------------------------------------


def test_server_version_is_none_until_first_use(
    server_params: StdioServerParameters,
) -> None:
    client = _client(server_params)
    try:
        assert client.server_version is None  # lazy: nothing spawned yet
        client.initialize()
        assert isinstance(client.server_version, str) and client.server_version
    finally:
        client.close()


def test_call_tool_auto_initializes_and_returns_the_result_dict(
    server_params: StdioServerParameters,
) -> None:
    client = _client(server_params)
    try:
        out = client.call_tool("echo", {"text": "hi"})
        assert out["isError"] is False
        assert extract_text_content(out) == "hi"
        # the handshake ran as a side effect of the first call
        assert client.server_version is not None
    finally:
        client.close()


def test_a_server_tool_error_sets_isError_without_raising(
    server_params: StdioServerParameters,
) -> None:
    client = _client(server_params)
    try:
        out = client.call_tool("boom", {})
        assert out["isError"] is True
        assert "kaboom" in extract_text_content(out)
    finally:
        client.close()


def test_close_resets_the_handshake_so_reuse_rehandshakes(
    server_params: StdioServerParameters,
) -> None:
    client = _client(server_params)
    try:
        assert extract_text_content(client.call_tool("echo", {"text": "a"})) == "a"
        client.close()
        assert client.server_version is None
        # a fresh server is spawned; the client must re-handshake and still work
        assert extract_text_content(client.call_tool("echo", {"text": "b"})) == "b"
    finally:
        client.close()


def test_client_is_a_context_manager(
    server_params: StdioServerParameters,
) -> None:
    with _client(server_params) as client:
        assert extract_text_content(client.call_tool("echo", {"text": "x"})) == "x"


def test_a_dead_session_is_respawned_on_the_next_call(
    server_params: StdioServerParameters,
) -> None:
    # A session that ends unexpectedly after init sets the _dead flag; the next
    # call must tear the dead loop down and re-spawn rather than hang.
    client = _client(server_params)
    try:
        assert extract_text_content(client.call_tool("echo", {"text": "a"})) == "a"
        client._dead.set()  # simulate an unexpected post-init session death
        # self-heals: a fresh server is spawned and the call succeeds
        assert extract_text_content(client.call_tool("echo", {"text": "b"})) == "b"
        assert not client._dead.is_set()
    finally:
        client.close()


def test_drain_queue_fails_pending_calls_and_ignores_the_sentinel() -> None:
    # The death path (worker finally) drains still-queued calls with an McpError
    # so they fail fast instead of hanging until their per-call timeout.
    queue: asyncio.Queue[object] = asyncio.Queue()
    pending_a: Future[dict[str, object]] = Future()
    pending_b: Future[dict[str, object]] = Future()
    queue.put_nowait((pending_a, "echo", {}))
    queue.put_nowait(None)  # shutdown sentinel — must be skipped, not resolved
    queue.put_nowait((pending_b, "echo", {}))

    McpClient._drain_queue(queue, McpError("dead"))

    assert isinstance(pending_a.exception(), McpError)
    assert isinstance(pending_b.exception(), McpError)
    assert queue.empty()


def test_a_bad_server_command_raises_mcp_error() -> None:
    # a process that is not an MCP server and exits immediately -> the SDK reports
    # the closed connection, which the facade surfaces as McpError (not a hang).
    params = StdioServerParameters(
        command=sys.executable, args=["-c", "import sys; sys.exit(1)"]
    )
    client = McpClient(server_params=params, read_timeout_s=5.0)
    try:
        with pytest.raises(McpError):
            client.call_tool("echo", {"text": "x"})
    finally:
        client.close()


# --- extract_text_content (shared MCP content-block helper) ---------------


def test_extract_text_content_concatenates_text_blocks() -> None:
    result = {
        "content": [
            {"type": "text", "text": "hello "},
            {"type": "image", "data": "..."},
            {"type": "text", "text": "world"},
        ]
    }
    assert extract_text_content(result) == "hello world"


def test_extract_text_content_is_empty_for_missing_or_bad_content() -> None:
    assert extract_text_content({}) == ""
    assert extract_text_content({"content": "not-a-list"}) == ""
    assert extract_text_content({"content": [{"type": "text", "text": 3}]}) == ""


def test_extract_text_content_ignores_embedded_resource_bodies() -> None:
    # The two extractors are deliberately separate: a caller that wants the
    # server's message must not silently receive a whole file body as well.
    result = {
        "content": [
            {"type": "text", "text": "downloaded"},
            {"type": "resource", "resource": {"uri": "u", "text": "BODY"}},
        ]
    }
    assert extract_text_content(result) == "downloaded"


# --- extract_resource_text (embedded-resource bodies; Decision D16) -------


def test_extract_resource_text_concatenates_embedded_resource_bodies() -> None:
    result = {
        "content": [
            {"type": "text", "text": "metadata only"},
            {"type": "resource", "resource": {"uri": "a", "text": "one\n"}},
            {"type": "resource", "resource": {"uri": "b", "text": "two\n"}},
        ]
    }
    assert extract_resource_text(result) == "one\ntwo\n"


def test_extract_resource_text_is_empty_for_missing_or_bad_content() -> None:
    assert extract_resource_text({}) == ""
    assert extract_resource_text({"content": "not-a-list"}) == ""
    assert extract_resource_text({"content": [{"type": "text", "text": "x"}]}) == ""
    # a binary (blob) resource carries no text — not renderable, so not returned
    assert (
        extract_resource_text(
            {"content": [{"type": "resource", "resource": {"blob": "AAA="}}]}
        )
        == ""
    )
    # a malformed resource field must degrade, never raise
    assert (
        extract_resource_text({"content": [{"type": "resource", "resource": "nope"}]})
        == ""
    )


def test_a_result_dict_is_plain_json_serialisable(
    server_params: StdioServerParameters,
) -> None:
    # The SDK's typed models (e.g. AnyUrl on a resource uri) must be dumped to
    # JSON-native values: the react loop blobs whole tool results into the trace.
    with _client(server_params) as client:
        json.dumps(client.call_tool("echo", {"text": "x"}))
