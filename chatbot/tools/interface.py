from __future__ import annotations

from enum import Enum
from typing import Any, Protocol, runtime_checkable

from chatbot.tracing.schema import ExecutionEvent, ExternalDataAccess


class AccessMode(Enum):
    READ = "read"
    EXECUTE = "execute"
    GENERATE = "generate"
    # Changes a real external system (commit, open PR, create ticket). Legal in
    # WS1 only for the deep agent under a human-approved plan (Decision K); the
    # TraceBuilder gates every write-mode record behind an explicit write-gate.
    WRITE = "write"


class Tool(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def description(self) -> str: ...

    @property
    def input_schema(self) -> dict[str, Any]: ...

    @property
    def access_mode(self) -> AccessMode: ...

    # Trace metadata: what the trace's tool_calls block records for this tool.
    @property
    def tool_type(self) -> str: ...

    @property
    def source(self) -> str: ...

    def call(self, params: dict[str, Any]) -> dict[str, Any]: ...


@runtime_checkable
class ExternalDataTool(Protocol):
    """A Tool that reads from an external system.

    The react loop records an ``ExternalDataAccess`` for each such call so the
    audit shows which system was touched and how much was read. Local tools (e.g.
    the skill tool) do not implement this, so ``isinstance(tool, ExternalDataTool)``
    is the loop's test for "should I also record external access?".
    """

    def describe_access(
        self, *, params: dict[str, Any], result: dict[str, Any], at: str
    ) -> ExternalDataAccess: ...


@runtime_checkable
class ExecutionTool(Tool, Protocol):
    """A Tool that runs code in the sandbox rather than reading external data.

    The loop records an ``ExecutionEvent`` (not a ToolCall) for each such call,
    so the "ran code but changed nothing real" boundary stays machine-checkable
    (TRACE_SCHEMA: ``execution_events`` is a separate block from ``tool_calls``).
    Detected by ``isinstance(tool, ExecutionTool)``, mirroring how the loop
    detects an :class:`ExternalDataTool`.

    The loop owns ref allocation and the output blob; the tool owns the sandbox
    facts (id/image, resource limits, command, exit code, outcome, output
    hashes, duration) and assembles them into the event. ``describe_execution``
    must build an event with ``access_mode="execute"`` and ``network="none"`` —
    the TraceBuilder enforces this when recording (invariant 4).

    ``call_raised`` is ``True`` when the tool's own ``call`` raised before
    producing a result (the sandbox never ran). The tool must map that to
    ``outcome="could_not_run"`` (a step *failure*), distinct from a clean run
    that reported failures (``outcome="completed_with_failures"``, a step
    *success*) — the loop cannot infer this from the result shape alone.
    """

    def describe_execution(
        self,
        *,
        params: dict[str, Any],
        result: dict[str, Any],
        at: str,
        ref: str,
        output_ref: str | None,
        invoked_by_agent: str,
        step_id: int | None,
        iteration: int,
        call_raised: bool,
    ) -> ExecutionEvent: ...
