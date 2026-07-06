"""Unit tests for the MCP client (block 4b).

WS1 talks to a locally-run MCP server (the GitHub MCP server, Decision K.1
option-b) through its OWN stdio/JSON-RPC client — never the Anthropic SDK MCP
connector, which would run tools inside the API and break WS1's trace ownership.

The client units inject a fake transport so no MCP server is involved; the
real-server path (StdioTransport against the github-mcp-server image) is a
marked integration test. The StdioTransport robustness units at the bottom use
trivial local subprocesses (bash/sleep) — offline and fast, no docker. The
client is a thin, synchronous JSON-RPC 2.0 speaker: one request in flight at a
time, responses matched by id, notifications skipped — with every read bounded
(timeout, line-size cap, unmatched-message cap) so a hung or misbehaving server
degrades into an McpError instead of wedging the request.
"""
from __future__ import annotations

from typing import Any

import pytest

from chatbot.tools.mcp_client import (
    McpClient,
    McpError,
    StdioTransport,
    extract_text_content,
)


class _FakeTransport:
    """A scripted JSON-RPC channel: records sends, replies to the last request.

    For each request it receives, it echoes that request's id into a response
    drawn from ``results``/``errors`` keyed by method. ``extra`` messages (e.g. a
    notification with no id) are yielded before the matching response so the
    client's id-matching skip logic is exercised.
    """

    def __init__(
        self,
        *,
        results: dict[str, Any] | None = None,
        errors: dict[str, dict[str, Any]] | None = None,
        extra_before: list[dict[str, Any]] | None = None,
    ) -> None:
        self.sent: list[dict[str, Any]] = []
        self.closed = False
        self._results = results or {}
        self._errors = errors or {}
        self._extra_before = list(extra_before or [])
        self._queue: list[dict[str, Any]] = []

    def send(self, message: dict[str, Any]) -> None:
        self.sent.append(message)
        # Notifications carry no id and expect no response.
        if "id" not in message:
            return
        msg_id = message["id"]
        method = message["method"]
        # surface any pre-response noise first (no id, or a mismatched id)
        self._queue.extend(self._extra_before)
        self._extra_before = []
        if method in self._errors:
            self._queue.append(
                {"jsonrpc": "2.0", "id": msg_id, "error": self._errors[method]}
            )
        else:
            self._queue.append(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": self._results.get(method, {}),
                }
            )

    def receive(self) -> dict[str, Any]:
        return self._queue.pop(0)

    def close(self) -> None:
        self.closed = True

    def requests(self, method: str) -> list[dict[str, Any]]:
        return [m for m in self.sent if m.get("method") == method]


_INIT_RESULT = {
    "protocolVersion": "2024-11-05",
    "serverInfo": {"name": "github-mcp-server", "version": "1.2.3"},
    "capabilities": {"tools": {}},
}


def _client(**kwargs: Any) -> tuple[McpClient, _FakeTransport]:
    transport = _FakeTransport(**kwargs)
    return McpClient(transport=transport), transport


# --- handshake -----------------------------------------------------------


def test_initialize_performs_the_handshake_and_records_server_version() -> None:
    client, transport = _client(results={"initialize": _INIT_RESULT})
    client.initialize()

    init = transport.requests("initialize")
    assert len(init) == 1
    assert init[0]["jsonrpc"] == "2.0"
    assert "id" in init[0]
    # the spec requires an "initialized" notification after the response
    notes = transport.requests("notifications/initialized")
    assert len(notes) == 1
    assert "id" not in notes[0]  # a notification carries no id
    assert client.server_version == "1.2.3"


def test_initialize_is_idempotent() -> None:
    client, transport = _client(results={"initialize": _INIT_RESULT})
    client.initialize()
    client.initialize()
    assert len(transport.requests("initialize")) == 1


# --- tools/call ----------------------------------------------------------


def test_call_tool_auto_initializes_then_sends_tools_call() -> None:
    result = {"content": [{"type": "text", "text": "ok"}], "isError": False}
    client, transport = _client(
        results={"initialize": _INIT_RESULT, "tools/call": result}
    )

    out = client.call_tool("get_file_contents", {"owner": "o", "repo": "r"})

    # auto-initialised before the first tools/call
    assert len(transport.requests("initialize")) == 1
    call = transport.requests("tools/call")
    assert len(call) == 1
    assert call[0]["params"] == {
        "name": "get_file_contents",
        "arguments": {"owner": "o", "repo": "r"},
    }
    assert out == result


def test_call_tool_assigns_unique_increasing_ids() -> None:
    result = {"content": [], "isError": False}
    client, transport = _client(
        results={"initialize": _INIT_RESULT, "tools/call": result}
    )
    client.call_tool("a", {})
    client.call_tool("b", {})
    ids = [m["id"] for m in transport.requests("tools/call")]
    assert len(set(ids)) == 2
    assert ids[1] != ids[0]


def test_call_tool_skips_a_notification_and_matches_by_id() -> None:
    result = {"content": [{"type": "text", "text": "done"}], "isError": False}
    client, transport = _client(
        results={"initialize": _INIT_RESULT, "tools/call": result},
        # a server-log notification (no id) arrives before the real response
        extra_before=[{"jsonrpc": "2.0", "method": "notifications/message"}],
    )
    out = client.call_tool("x", {})
    assert out == result


def test_call_tool_raises_mcp_error_on_jsonrpc_error() -> None:
    client, transport = _client(
        results={"initialize": _INIT_RESULT},
        errors={"tools/call": {"code": -32602, "message": "bad params"}},
    )
    with pytest.raises(McpError, match="bad params"):
        client.call_tool("x", {})


def test_request_gives_up_after_too_many_unmatched_messages() -> None:
    # a server streaming endless notifications must not spin the request
    # forever — the skip loop is capped (block-4b review).
    class _NoisyTransport:
        def send(self, message: dict[str, Any]) -> None:
            pass

        def receive(self) -> dict[str, Any]:
            return {"jsonrpc": "2.0", "method": "notifications/message"}

        def close(self) -> None:
            pass

    client = McpClient(transport=_NoisyTransport())
    with pytest.raises(McpError, match="unmatched"):
        client.initialize()


# --- lifecycle -----------------------------------------------------------


def test_close_closes_the_transport() -> None:
    client, transport = _client(results={"initialize": _INIT_RESULT})
    client.close()
    assert transport.closed is True


def test_close_resets_the_handshake_so_reuse_rehandshakes() -> None:
    # a lazy transport respawns its subprocess after close; the fresh server
    # has never seen an initialize, so the client must re-handshake too.
    client, transport = _client(results={"initialize": _INIT_RESULT})
    client.call_tool("a", {})
    client.close()
    assert client.server_version is None
    client.call_tool("b", {})
    assert len(transport.requests("initialize")) == 2


def test_client_is_a_context_manager_that_closes_on_exit() -> None:
    transport = _FakeTransport(results={"initialize": _INIT_RESULT})
    with McpClient(transport=transport) as client:
        client.initialize()
    assert transport.closed is True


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


# --- StdioTransport robustness (trivial local subprocesses, no docker) ----


def test_receive_times_out_when_the_server_never_responds() -> None:
    transport = StdioTransport(["sleep", "5"], read_timeout_s=0.1)
    try:
        with pytest.raises(McpError, match="within"):
            transport.receive()
    finally:
        transport.close()


def test_receive_surfaces_stderr_when_the_server_dies() -> None:
    transport = StdioTransport(["bash", "-c", "echo boom >&2; exit 1"])
    try:
        with pytest.raises(McpError, match="boom"):
            transport.receive()
    finally:
        transport.close()


def test_receive_rejects_an_oversized_line() -> None:
    # a line at the cap without a newline means the server broke the
    # line-delimited protocol (or streamed past the memory bound).
    transport = StdioTransport(
        ["bash", "-c", "printf aaaaaaaaaa"], max_line_chars=5
    )
    try:
        with pytest.raises(McpError, match="oversized"):
            transport.receive()
    finally:
        transport.close()


def test_receive_rejects_invalid_json() -> None:
    transport = StdioTransport(["bash", "-c", "echo not-json"])
    try:
        with pytest.raises(McpError, match="invalid JSON"):
            transport.receive()
    finally:
        transport.close()


def test_send_raises_mcp_error_when_the_server_is_gone() -> None:
    transport = StdioTransport(["bash", "-c", "exit 0"])
    proc = transport._proc()
    proc.wait()  # the reader of our stdin pipe is definitely gone
    try:
        with pytest.raises(McpError, match="could not write"):
            # two writes: the first may land in the pipe buffer before the
            # broken pipe surfaces on flush.
            transport.send({"jsonrpc": "2.0", "id": 1, "method": "x"})
            transport.send({"jsonrpc": "2.0", "id": 2, "method": "x"})
    finally:
        transport.close()


def test_close_kills_a_process_that_ignores_terminate() -> None:
    transport = StdioTransport(
        ["bash", "-c", "trap '' TERM; sleep 30"], stop_timeout_s=0.2
    )
    proc = transport._proc()
    transport.close()
    assert proc.poll() is not None  # killed, not orphaned
