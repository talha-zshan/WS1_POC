"""Factory for WS1's GitHub MCP client (Decision K.1, option b).

WS1 runs the github-mcp-server as its OWN subprocess and talks to it over stdio,
so every GitHub call lands in WS1's trace. This module builds that client; the
read/write tools take the client as a dependency. The connection spec (the docker
argv + the digest-pinned image) lives in ``config/mcp.yaml`` under the ``github``
server — not hardcoded here. The PAT is read from the environment and passed
through to the container via ``docker run -e`` — never hardcoded, never logged
(secret management waived for the POC per Decision K, but the no-hardcode rule
still holds).
"""
from __future__ import annotations

import os
from pathlib import Path

from chatbot.tools.mcp_client import McpClient
from chatbot.tools.mcp_config import McpConfig

GITHUB_PAT_ENV = "GITHUB_PERSONAL_ACCESS_TOKEN"
_SERVER_NAME = "github"


def load_pat_from_dotenv(root: Path) -> None:
    """Lift the PAT from ``<root>/.env`` into ``os.environ`` if absent.

    Pydantic settings read ``.env`` into the Settings object but NOT into the
    process env, and the MCP subprocess receives the PAT via ``docker run -e`` —
    which forwards the value the CLI sees in ``os.environ``. This lifts it there
    (only if not already set) so a live run started from the web server or a demo
    reaches the container. The value is never printed or logged.
    """
    if os.environ.get(GITHUB_PAT_ENV):
        return
    from dotenv import dotenv_values

    value = dotenv_values(root / ".env").get(GITHUB_PAT_ENV)
    if value:
        os.environ[GITHUB_PAT_ENV] = value


def build_github_mcp_client(config: McpConfig | None = None) -> McpClient:
    """Spawn the local github-mcp-server and return a client speaking to it.

    The connection spec comes from ``config/mcp.yaml`` (the ``github`` server);
    ``config`` is injectable for tests. Raises ``RuntimeError`` (with no secret in
    the message) if a required env var (the PAT) is absent.
    """
    cfg = config or McpConfig.from_file()
    cfg.require_env(_SERVER_NAME)
    # Params carry env=dict(os.environ) so `docker run -e GITHUB_...` forwards the
    # token; the value never lands on the command line.
    return McpClient(server_params=cfg.build_server_params(_SERVER_NAME))
