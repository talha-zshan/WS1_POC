from __future__ import annotations

from enum import Enum
from typing import Any, Protocol


class AccessMode(Enum):
    READ = "read"
    EXECUTE = "execute"
    GENERATE = "generate"


class Tool(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def description(self) -> str: ...

    @property
    def input_schema(self) -> dict[str, Any]: ...

    @property
    def access_mode(self) -> AccessMode: ...

    def call(self, params: dict[str, Any]) -> dict[str, Any]: ...
