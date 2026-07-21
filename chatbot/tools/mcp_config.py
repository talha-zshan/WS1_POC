"""Config-driven MCP server registry — connection specs as data (config/mcp.yaml).

Only the *connection* to each stdio MCP server lives here (command / args / env).
The tool wrappers stay hand-written in code and are mapped to a server in
``chatbot/core/live_tools.py`` — a universal, config-driven wrapper was
deliberately not built (it can't be designed well from a single server). Mirrors
the ``config/models.yaml`` resolver pattern: static YAML, loaded once, no runtime
discovery.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from mcp import StdioServerParameters

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_CONFIG = _ROOT_DIR / "config" / "mcp.yaml"


class McpConfig:
    """The declared stdio MCP servers, loaded from ``config/mcp.yaml``."""

    def __init__(self, config: dict[str, Any]) -> None:
        servers = config.get("servers")
        if not isinstance(servers, dict):
            raise ValueError("mcp config has no 'servers' mapping")
        self._servers: dict[str, Any] = dict(servers)

    @classmethod
    def from_file(cls, path: Path = _DEFAULT_CONFIG) -> McpConfig:
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict):
            raise ValueError(f"mcp config must be a mapping: {path}")
        return cls(data)

    def server_names(self) -> tuple[str, ...]:
        return tuple(self._servers)

    def _server(self, name: str) -> dict[str, Any]:
        if name not in self._servers:
            raise ValueError(f"unknown MCP server: {name!r}")
        spec = self._servers[name]
        if not isinstance(spec, dict):
            raise ValueError(f"MCP server {name!r} must be a mapping")
        return spec

    def _string_list(self, name: str, field: str) -> list[str]:
        """A server's list-of-strings field, tolerating an absent/null value.

        A present-but-null YAML field (``args:`` with nothing after it) parses to
        ``None``; degrade it to ``[]`` rather than raising a raw TypeError. A
        scalar where a list is expected is a config error we name clearly.
        """
        value = self._server(name).get(field) or []
        if not isinstance(value, list):
            raise ValueError(f"MCP server {name!r} field {field!r} must be a list")
        return [str(item) for item in value]

    def require_env(self, name: str) -> None:
        """Fail fast if any of a server's ``required_env`` vars is unset.

        The message names only the missing variable — never its (absent) value.
        """
        for var in self._string_list(name, "required_env"):
            if not os.environ.get(var):
                raise RuntimeError(
                    f"{var} is not set; cannot start the {name!r} MCP server"
                )

    def build_server_params(self, name: str) -> StdioServerParameters:
        """Build the stdio launch spec for a server (full env forwarded).

        The whole process environment is passed through so a ``docker run -e VAR``
        arg picks the secret up from the daemon env — the value stays off the argv.
        """
        spec = self._server(name)
        command = spec.get("command")
        if not isinstance(command, str) or not command:
            raise ValueError(f"MCP server {name!r} has no 'command'")
        return StdioServerParameters(
            command=command,
            args=self._string_list(name, "args"),
            env=dict(os.environ),
        )
