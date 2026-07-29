"""MCP client — a sync facade over the official ``mcp`` Python SDK.

WS1 reaches an MCP server (the GitHub MCP server) by spawning it as a local
subprocess and speaking MCP over its stdio — using the official SDK's
:class:`mcp.ClientSession` over :func:`mcp.client.stdio.stdio_client`, NOT the
Anthropic SDK's MCP connector (which would execute the tools inside the API and
break WS1's ownership of the trace). The tool call still round-trips through
*this* process, so every MCP call lands in WS1's own tool_calls / actions_taken
blocks — the property that matters is preserved; only the protocol plumbing moved
from a hand-rolled JSON-RPC speaker to the SDK.

The SDK is async (anyio); WS1's pipeline is synchronous. :class:`McpClient` is the
bridge: a synchronous facade over a :class:`mcp.ClientSession` that lives inside a
single long-running worker coroutine on a background event-loop thread. The
session's async context managers are entered AND exited within that one worker
task (anyio task groups forbid crossing tasks), and synchronous ``call_tool``
requests are marshalled to it over a queue. One request in flight at a time, which
matches WS1's single-conversation design.

Robustness posture (carried from the block-4b hand-rolled client): a hung server
must not wedge the request. Each ``call_tool`` is bounded by the SDK's own
``read_timeout_seconds``; ``initialize`` is bounded by ``asyncio.wait_for``; every
SDK/transport failure surfaces as :class:`McpError` so the react loop's
never-raises contract can turn it into an observation. Secrets are never logged —
the PAT reaches the server via ``docker run -e`` (the value stays off the argv).
"""
from __future__ import annotations

import asyncio
import logging
import threading
from concurrent.futures import Future, InvalidStateError
from concurrent.futures import TimeoutError as FuturesTimeout
from contextlib import AsyncExitStack
from datetime import timedelta
from typing import Any, Protocol

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError as _SdkMcpError
from mcp.types import CallToolResult

logger = logging.getLogger(__name__)

# Per-call bound: a slow/hung tool call degrades into an McpError rather than
# wedging the request (same 60s posture as the hand-rolled client).
_READ_TIMEOUT_S = 60.0
# How long close() waits for the worker to unwind the session before it stops
# the loop and joins the thread.
_CLOSE_TIMEOUT_S = 10.0
# A small margin so the caller-side wait outlives the SDK's own per-call timeout,
# letting the worker surface a precise McpError instead of a bare caller timeout.
_CALL_WAIT_MARGIN_S = 5.0

# One work item on the worker's queue: (result_future, tool_name, arguments).
# ``None`` is the shutdown sentinel.
_WorkItem = tuple["Future[dict[str, Any]]", str, dict[str, Any]]


class McpError(Exception):
    """A tool error, or a transport-level failure, from the MCP server."""


def _as_mcp_error(context: str, exc: BaseException) -> McpError:
    """Fold any SDK/transport exception into WS1's McpError (no secret leak)."""
    if isinstance(exc, McpError):
        return exc
    if isinstance(exc, _SdkMcpError):
        # The SDK error's ``.error.message`` is the server-supplied text.
        detail = getattr(getattr(exc, "error", None), "message", None) or str(exc)
        return McpError(f"{context} failed: {detail}")
    return McpError(f"{context} failed: {exc}")


def _resolve(
    future: Future[dict[str, Any]],
    *,
    result: dict[str, Any] | None = None,
    error: BaseException | None = None,
) -> None:
    """Set a result/exception on a call future, tolerating a caller that left.

    A caller that timed out cancels its future; setting on it then raises
    :class:`InvalidStateError`, which we swallow — the worker just discards the
    outcome of a call nobody is waiting for.
    """
    try:
        if error is not None:
            future.set_exception(error)
        else:
            assert result is not None
            future.set_result(result)
    except InvalidStateError:
        pass


def _result_to_dict(result: CallToolResult) -> dict[str, Any]:
    """Convert the SDK's typed result to the dict shape WS1 tools consume.

    ``by_alias=True`` yields ``isError`` (not ``is_error``) and text blocks as
    ``{"type": "text", "text": ...}`` — exactly what :func:`extract_text_content`
    and the read/write tools already expect. ``mode="json"`` keeps every value
    JSON-native (an embedded resource's ``uri`` is a pydantic ``AnyUrl``, which
    would otherwise reach the react loop's ``json.dumps`` of the observation as a
    non-serialisable object).
    """
    return {
        "content": [
            block.model_dump(by_alias=True, mode="json") for block in result.content
        ],
        "isError": bool(result.isError),
    }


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


def extract_resource_text(result: dict[str, Any]) -> str:
    """Concatenate the text of an MCP result's EMBEDDED RESOURCE blocks.

    A server may answer with the payload itself in an ``EmbeddedResource``
    (``{"type": "resource", "resource": {"uri": ..., "text": ...}}``) and leave
    only a status line in the plain text blocks — which is exactly how the
    github-mcp-server returns a file (Decision D16). This is the counterpart to
    :func:`extract_text_content`, kept separate so a caller that wants the
    server's *message* never silently receives a whole file body as well.

    Binary resources carry ``blob`` (base64) rather than ``text``; they have no
    renderable text and are skipped. Note that an empty return is AMBIGUOUS — it
    means either "no text-carrying resource" or "a resource whose text is
    genuinely empty". A caller that must tell those apart (a 0-byte file is not
    a binary file) has to inspect the blocks itself.
    """
    blocks = result.get("content")
    if not isinstance(blocks, list):
        return ""
    parts = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        resource = block.get("resource")
        if isinstance(resource, dict) and isinstance(resource.get("text"), str):
            parts.append(resource["text"])
    return "".join(parts)


class McpToolClient(Protocol):
    """The narrow client surface WS1 tools depend on (source-agnostic seam).

    A GitHub read/write tool only ever needs to invoke a tool and read the raw
    result; injecting this Protocol (not a concrete class) lets the tools
    unit-test over a simple fake — mirroring the JiraSource Protocol seam.
    """

    @property
    def server_version(self) -> str | None: ...

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


class McpClient:
    """Synchronous facade over an :class:`mcp.ClientSession` (SDK-backed).

    Usable as a context manager: ``with build_github_mcp_client() as client:``
    guarantees the session (and its subprocess) is torn down. The background loop
    thread and session are started lazily on first ``initialize``/``call_tool``
    and rebuilt after ``close`` — so a reused client re-handshakes against a
    freshly spawned server.
    """

    def __init__(
        self,
        *,
        server_params: StdioServerParameters,
        read_timeout_s: float = _READ_TIMEOUT_S,
    ) -> None:
        self._server_params = server_params
        self._read_timeout_s = read_timeout_s
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._queue: asyncio.Queue[_WorkItem | None] | None = None
        self._closed_future: Future[None] | None = None
        self._started = False
        self._server_version: str | None = None
        # Set by the worker if the session ends unexpectedly after init — the
        # next call then tears the dead session down and re-spawns a fresh one
        # instead of enqueuing onto a queue nobody drains.
        self._dead = threading.Event()

    def __enter__(self) -> McpClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def server_version(self) -> str | None:
        """The server's reported version (for the trace's mcp_server_versions)."""
        return self._server_version

    def initialize(self) -> None:
        """Spawn the server and perform the MCP handshake. Idempotent."""
        self._start()

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke one MCP tool, auto-initialising on first use.

        Returns the raw ``tools/call`` result (``content`` blocks + ``isError``);
        the WS1 tool wrapping this decides how to interpret it. Raises
        :class:`McpError` on any tool or transport failure.
        """
        self._start()
        result: Future[dict[str, Any]] = Future()
        # Hold the lock across the enqueue too, so a concurrent close() cannot
        # stop-and-close the loop in the gap and turn call_soon_threadsafe into a
        # raw "Event loop is closed" RuntimeError. The enqueue is non-blocking.
        with self._lock:
            loop = self._loop
            queue = self._queue
            if loop is None or queue is None:
                raise McpError(f"{name} failed: MCP client is not running")
            loop.call_soon_threadsafe(queue.put_nowait, (result, name, arguments))
        try:
            return result.result(timeout=self._read_timeout_s + _CALL_WAIT_MARGIN_S)
        except FuturesTimeout as exc:
            # Mark the call abandoned so the worker skips it if still queued (it
            # may already be in flight — a bounded RPC cannot un-send a request).
            result.cancel()
            raise McpError(
                f"{name} failed: no response within "
                f"{self._read_timeout_s + _CALL_WAIT_MARGIN_S}s"
            ) from exc

    def close(self) -> None:
        """Tear down the session, stop the loop, and reset for reuse."""
        with self._lock:
            self._teardown_locked()

    # -- internals ---------------------------------------------------------

    def _teardown_locked(self) -> None:
        """Stop the worker/loop and reset all transient state. Caller holds the lock.

        Works for both a clean shutdown and a dead session: a live worker is
        asked to unwind via the sentinel; a dead one has already unwound, so the
        sentinel is a no-op and the loop is simply stopped. The loop is always
        ``close()``d to release its selector/self-pipe file descriptors (else
        each close+reuse cycle would leak them).
        """
        loop = self._loop
        if loop is not None:
            if self._started and self._queue is not None:
                loop.call_soon_threadsafe(self._queue.put_nowait, None)
            if self._closed_future is not None:
                try:
                    self._closed_future.result(timeout=_CLOSE_TIMEOUT_S)
                except Exception:  # noqa: BLE001 - teardown is best-effort
                    logger.warning("MCP session did not unwind cleanly on close")
            loop.call_soon_threadsafe(loop.stop)
            if self._thread is not None:
                self._thread.join(timeout=_CLOSE_TIMEOUT_S)
            loop.close()
        self._loop = None
        self._thread = None
        self._queue = None
        self._closed_future = None
        self._started = False
        self._server_version = None
        self._dead.clear()

    def _abort_start(
        self, loop: asyncio.AbstractEventLoop, thread: threading.Thread
    ) -> None:
        """Stop the loop, join its thread, and reset state after a failed start.

        The worker may have published ``self._queue`` / set ``self._dead`` while
        failing to initialise; clear them so the next ``_start`` builds cleanly.
        """
        loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout=_CLOSE_TIMEOUT_S)
        loop.close()
        self._queue = None
        self._server_version = None
        self._dead.clear()

    def _start(self) -> None:
        """Start the loop thread + session worker and block until initialised.

        A previously-started session that died after init is torn down and
        re-spawned here, so a client self-heals on the next call.
        """
        with self._lock:
            if self._started and not self._dead.is_set():
                return
            if self._loop is not None:  # a dead session to clear before re-spawn
                self._teardown_locked()
            loop = asyncio.new_event_loop()
            thread = threading.Thread(
                target=loop.run_forever, name="mcp-client-loop", daemon=True
            )
            thread.start()
            ready: Future[None] = Future()
            closed: Future[None] = Future()
            asyncio.run_coroutine_threadsafe(
                self._session_worker(ready, closed), loop
            )
            try:
                ready.result(timeout=self._read_timeout_s)
            except FuturesTimeout as exc:
                self._abort_start(loop, thread)
                raise McpError(
                    f"MCP server did not initialise within {self._read_timeout_s}s"
                ) from exc
            except McpError:
                self._abort_start(loop, thread)
                raise
            # self._queue was published by the worker before it resolved `ready`.
            self._loop = loop
            self._thread = thread
            self._closed_future = closed
            self._started = True
            self._dead.clear()

    async def _session_worker(
        self, ready: Future[None], closed: Future[None]
    ) -> None:
        """Own the session for its whole lifetime and serve calls off the queue.

        Entering and exiting the session's async context managers here (never
        across ``run_coroutine_threadsafe`` boundaries) satisfies anyio's
        same-task requirement for its task groups.
        """
        clean = False
        queue: asyncio.Queue[_WorkItem | None] = asyncio.Queue()
        self._queue = queue
        try:
            async with AsyncExitStack() as stack:
                read, write = await stack.enter_async_context(
                    stdio_client(self._server_params)
                )
                session = await stack.enter_async_context(ClientSession(read, write))
                try:
                    init = await asyncio.wait_for(
                        session.initialize(), self._read_timeout_s
                    )
                except (Exception, asyncio.TimeoutError) as exc:  # noqa: UP041
                    ready.set_exception(_as_mcp_error("initialize", exc))
                    return
                self._server_version = (
                    init.serverInfo.version if init.serverInfo else None
                )
                ready.set_result(None)
                clean = await self._serve(session, queue)
        except Exception as exc:  # noqa: BLE001 - any failure -> McpError
            # Log unconditionally: a failure AFTER init would otherwise vanish
            # (ready is already resolved) and silently wedge the client.
            logger.exception("MCP session worker failed")
            if not ready.done():
                ready.set_exception(_as_mcp_error("connect", exc))
        finally:
            if not clean:
                # The session ended without a clean shutdown sentinel: mark it
                # dead so the next call re-spawns, and fail any queued calls now
                # rather than let them hang until their per-call timeout.
                self._dead.set()
                self._drain_queue(queue, McpError("MCP session ended unexpectedly"))
            if not closed.done():
                closed.set_result(None)

    async def _serve(
        self,
        session: ClientSession,
        queue: asyncio.Queue[_WorkItem | None],
    ) -> bool:
        """Process work items until the shutdown sentinel. Returns True if clean."""
        timeout = timedelta(seconds=self._read_timeout_s)
        while True:
            item = await queue.get()
            if item is None:  # shutdown sentinel from close()
                return True
            result_future, name, arguments = item
            if result_future.done():  # caller already timed out and moved on
                continue
            try:
                call_result = await session.call_tool(
                    name, arguments, read_timeout_seconds=timeout
                )
                _resolve(result_future, result=_result_to_dict(call_result))
            except Exception as exc:  # noqa: BLE001 - every failure -> McpError
                _resolve(result_future, error=_as_mcp_error(name, exc))

    @staticmethod
    def _drain_queue(
        queue: asyncio.Queue[_WorkItem | None], error: McpError
    ) -> None:
        """Fail every still-queued call (runs on the loop thread, in the finally)."""
        while True:
            try:
                item = queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            if item is not None:
                _resolve(item[0], error=error)
