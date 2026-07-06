"""MCP client — WS1's OWN stdio/JSON-RPC speaker (Decision K.1, option b).

WS1 reaches an MCP server (the GitHub MCP server) by spawning it as a local
subprocess and speaking newline-delimited JSON-RPC 2.0 over its stdio — NOT
through the Anthropic SDK's MCP connector, which would execute the tools inside
the API and break WS1's ownership of the trace. Owning the client is what lets
every MCP tool call land in WS1's own tool_calls / actions_taken blocks.

The client is deliberately small and synchronous: one request in flight at a
time, responses matched by JSON-RPC id, server-initiated notifications skipped.
The transport is injected behind :class:`McpTransport` so the client unit-tests
offline; :class:`StdioTransport` is the real subprocess implementation, exercised
by a marked integration test.

Robustness posture (block-4b review): a hung or misbehaving server must not
wedge the request or grow memory without bound. Every read is bounded by a
timeout and a line-size cap; the unmatched-message skip loop is capped; every
transport-level failure surfaces as :class:`McpError` (with the server's stderr
tail folded in for diagnosis) so the react loop's never-raises contract can
turn it into an observation.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import queue
import subprocess
import tempfile
import threading
from typing import IO, Any, Protocol

logger = logging.getLogger(__name__)

# The MCP protocol revision WS1 advertises in the handshake. Pinned, not
# negotiated, for the POC — the github-mcp-server supports it.
_PROTOCOL_VERSION = "2024-11-05"
_CLIENT_NAME = "ws1"
_CLIENT_VERSION = "0.1.0"
_PROC_STOP_TIMEOUT_S = 5.0
# Bounds against a hung/misbehaving server (see the module docstring).
_READ_TIMEOUT_S = 60.0
_MAX_LINE_CHARS = 10_000_000  # ~10MB of JSON per response line
_MAX_SKIPPED_MESSAGES = 100  # unmatched messages tolerated per request
_STDERR_TAIL_CHARS = 2_000


class McpError(Exception):
    """A JSON-RPC error response, or a transport-level failure, from the server."""


def extract_text_content(result: dict[str, Any]) -> str:
    """Concatenate the text of an MCP result's ``content`` blocks.

    Shared by every WS1 tool that interprets a ``tools/call`` result — the
    ``content`` block shape is MCP-generic, not tool-specific.
    """
    blocks = result.get("content")
    if not isinstance(blocks, list):
        return ""
    parts = [
        block["text"]
        for block in blocks
        if isinstance(block, dict) and isinstance(block.get("text"), str)
    ]
    return "".join(parts)


class McpTransport(Protocol):
    """A bidirectional, line-delimited JSON-RPC channel to one MCP server."""

    def send(self, message: dict[str, Any]) -> None: ...

    def receive(self) -> dict[str, Any]: ...

    def close(self) -> None: ...


class McpClient:
    """Synchronous JSON-RPC 2.0 client over an injected :class:`McpTransport`.

    Usable as a context manager: ``with build_github_mcp_client() as client:``
    guarantees the transport (and its subprocess) is torn down.
    """

    def __init__(
        self,
        *,
        transport: McpTransport,
        protocol_version: str = _PROTOCOL_VERSION,
        client_name: str = _CLIENT_NAME,
        client_version: str = _CLIENT_VERSION,
    ) -> None:
        self._transport = transport
        self._protocol_version = protocol_version
        self._client_name = client_name
        self._client_version = client_version
        self._next_id = 0
        self._initialized = False
        self._server_version: str | None = None

    def __enter__(self) -> McpClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def server_version(self) -> str | None:
        """The server's reported version (for the trace's mcp_server_versions)."""
        return self._server_version

    def initialize(self) -> None:
        """Perform the MCP handshake. Idempotent — a second call is a no-op."""
        if self._initialized:
            return
        result = self._request(
            "initialize",
            {
                "protocolVersion": self._protocol_version,
                "capabilities": {},
                "clientInfo": {
                    "name": self._client_name,
                    "version": self._client_version,
                },
            },
        )
        server_info = result.get("serverInfo")
        if isinstance(server_info, dict) and server_info.get("version") is not None:
            self._server_version = str(server_info["version"])
        # The spec requires an "initialized" notification once the handshake
        # response is in hand; it carries no id and expects no response.
        self._notify("notifications/initialized", {})
        self._initialized = True

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke one MCP tool, auto-initialising on first use.

        Returns the raw ``tools/call`` result (``content`` blocks + ``isError``);
        the WS1 tool wrapping this decides how to interpret it. Raises
        :class:`McpError` on a JSON-RPC error.
        """
        self.initialize()
        return self._request("tools/call", {"name": name, "arguments": arguments})

    def close(self) -> None:
        """Close the transport and reset the handshake state.

        Resetting ``_initialized`` means a client reused after ``close`` (a lazy
        transport would spawn a fresh subprocess) re-handshakes instead of
        skipping ``initialize`` against a server that never saw one.
        """
        self._transport.close()
        self._initialized = False
        self._server_version = None

    def _request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self._next_id += 1
        request_id = self._next_id
        self._transport.send(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        )
        # Read until the response carrying our id arrives; skip anything else
        # (notifications have no id; an out-of-band message has a different one).
        # The skip loop is capped so a server streaming endless notifications
        # cannot spin this request forever.
        skipped = 0
        while True:
            message = self._transport.receive()
            if message.get("id") != request_id:
                skipped += 1
                if skipped >= _MAX_SKIPPED_MESSAGES:
                    raise McpError(
                        f"{method}: gave up after skipping "
                        f"{_MAX_SKIPPED_MESSAGES} unmatched messages"
                    )
                continue
            if "error" in message:
                error = message["error"]
                detail = (
                    error.get("message", error)
                    if isinstance(error, dict)
                    else error
                )
                raise McpError(f"{method} failed: {detail}")
            result = message.get("result")
            return result if isinstance(result, dict) else {}

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        # A notification is a request without an id — fire-and-forget.
        self._transport.send({"jsonrpc": "2.0", "method": method, "params": params})


class StdioTransport:
    """Spawns an MCP server subprocess and speaks JSON-RPC over its stdio.

    ``command`` is the full argv (e.g. ``["docker", "run", "-i", "--rm", "-e",
    "GITHUB_PERSONAL_ACCESS_TOKEN", "ghcr.io/github/github-mcp-server", "stdio"]``)
    and ``env`` the environment to launch it with — the caller is responsible for
    reading any secret (the PAT) from its own environment and passing it through;
    nothing here hardcodes or logs it. The process is spawned lazily on first I/O
    and torn down on :meth:`close`.

    stdout is drained by a daemon reader thread into a bounded-wait queue:
    ``readline()`` has no timeout, and ``select()`` cannot see a line already
    sitting in the TextIOWrapper's buffer, so a blocking thread plus
    ``queue.get(timeout=...)`` is the reliable way to bound a read. stderr goes
    to a temp file (not PIPE — an undrained pipe can deadlock the server; not
    DEVNULL — startup failures need diagnostics) and its tail is folded into
    error messages.
    """

    def __init__(
        self,
        command: list[str],
        *,
        env: dict[str, str] | None = None,
        read_timeout_s: float = _READ_TIMEOUT_S,
        stop_timeout_s: float = _PROC_STOP_TIMEOUT_S,
        max_line_chars: int = _MAX_LINE_CHARS,
    ) -> None:
        self._command = list(command)
        self._env = dict(env) if env is not None else None
        self._read_timeout_s = read_timeout_s
        self._stop_timeout_s = stop_timeout_s
        self._max_line_chars = max_line_chars
        self._process: subprocess.Popen[str] | None = None
        # queue items: a line (possibly unterminated, see receive) or None on EOF
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._stderr_file: IO[bytes] | None = None

    def _proc(self) -> subprocess.Popen[str]:
        if self._process is None:
            # lives as long as the subprocess (closed in close()), so a with-
            # block cannot scope it.
            self._stderr_file = tempfile.TemporaryFile()  # noqa: SIM115
            self._lines = queue.Queue()  # fresh queue per spawn: no stale EOF
            self._process = subprocess.Popen(  # noqa: S603 - argv list, no shell
                self._command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self._stderr_file,
                text=True,
                bufsize=1,  # line-buffered, matching the line-delimited protocol
                env=self._env,
            )
            threading.Thread(
                target=self._read_lines, args=(self._process,), daemon=True
            ).start()
        return self._process

    def _read_lines(self, proc: subprocess.Popen[str]) -> None:
        """Reader-thread body: pump stdout lines into the queue until EOF."""
        stdout = proc.stdout
        assert stdout is not None
        while True:
            try:
                # the size cap bounds memory against a server streaming an
                # endless line; an over-cap read comes back without "\n" and
                # receive() rejects it.
                line = stdout.readline(self._max_line_chars)
            except Exception:  # pipe closed mid-read during teardown
                line = ""
            if not line:
                self._lines.put(None)  # EOF sentinel
                return
            self._lines.put(line)

    def send(self, message: dict[str, Any]) -> None:
        proc = self._proc()
        assert proc.stdin is not None
        try:
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()
        except (OSError, ValueError) as exc:  # broken pipe / closed file
            raise McpError(
                f"could not write to the MCP server: {exc}{self._stderr_tail()}"
            ) from exc

    def receive(self) -> dict[str, Any]:
        self._proc()
        try:
            line = self._lines.get(timeout=self._read_timeout_s)
        except queue.Empty:
            raise McpError(
                f"no response from the MCP server within {self._read_timeout_s}s"
            ) from None
        if line is None:
            raise McpError(f"MCP server closed the connection{self._stderr_tail()}")
        if not line.endswith("\n"):
            # over the size cap, or the stream was cut mid-line — either way the
            # newline-delimited protocol was broken.
            raise McpError(
                "MCP server sent an oversized or truncated line "
                f"(cap {self._max_line_chars} chars)"
            )
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as exc:
            raise McpError(f"MCP server sent invalid JSON: {exc}") from exc
        if not isinstance(parsed, dict):
            raise McpError(f"expected a JSON-RPC object, got {type(parsed).__name__}")
        return parsed

    def _stderr_tail(self) -> str:
        """The server's recent stderr, folded into error messages for diagnosis."""
        if self._stderr_file is None:
            return ""
        try:
            self._stderr_file.seek(0, os.SEEK_END)
            size = self._stderr_file.tell()
            self._stderr_file.seek(max(0, size - _STDERR_TAIL_CHARS))
            tail = self._stderr_file.read().decode("utf-8", errors="replace").strip()
        except Exception:
            return ""
        return f"; server stderr: {tail}" if tail else ""

    def close(self) -> None:
        if self._process is not None:
            proc = self._process
            self._process = None
            if proc.stdin is not None:
                with contextlib.suppress(Exception):
                    proc.stdin.close()
            try:
                proc.terminate()
                proc.wait(timeout=self._stop_timeout_s)
            except subprocess.TimeoutExpired:
                # terminate ignored (e.g. docker not forwarding SIGTERM): kill,
                # or the subprocess would be orphaned with nothing to reap it.
                logger.warning(
                    "MCP server ignored terminate; killing (argv[0]=%s)",
                    self._command[0],
                )
                with contextlib.suppress(Exception):
                    proc.kill()
                    proc.wait(timeout=self._stop_timeout_s)
            except Exception:
                logger.exception("error stopping the MCP server subprocess")
        if self._stderr_file is not None:
            with contextlib.suppress(Exception):
                self._stderr_file.close()
            self._stderr_file = None
