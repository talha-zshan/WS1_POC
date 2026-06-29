from __future__ import annotations

from enum import Enum
from typing import Any, Protocol, runtime_checkable

from chatbot.tracing.schema import ExternalDataAccess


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
