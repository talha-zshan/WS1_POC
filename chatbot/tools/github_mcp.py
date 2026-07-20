"""Factory for WS1's GitHub MCP client (Decision K.1, option b).

WS1 runs the github-mcp-server as its OWN subprocess and talks to it over stdio,
so every GitHub call lands in WS1's trace. This module builds that client; the
read/write tools take the client as a dependency. The PAT is read from the
environment and passed through to the container via ``docker run -e`` — never
hardcoded, never logged (secret management waived for the POC per Decision K, but
the no-hardcode rule still holds).
"""
from __future__ import annotations

import os
from pathlib import Path

from mcp import StdioServerParameters

from chatbot.tools.mcp_client import McpClient

GITHUB_PAT_ENV = "GITHUB_PERSONAL_ACCESS_TOKEN"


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
# Pinned by digest (security review, block 4b): this container receives the PAT,
# so an unpinned tag would let a repointed :latest exfiltrate it silently. To
# update: `docker pull ghcr.io/github/github-mcp-server:latest` then
# `docker inspect --format '{{index .RepoDigests 0}}' <image>` and paste here.
_IMAGE = (
    "ghcr.io/github/github-mcp-server"
    "@sha256:e25564dccc9110a70a77b9df560cbde11aa392fcb5f08b9abe5c4ebc6d146ea4"
)
# The container reads the PAT from its own env (the `-e VAR` form forwards the
# value the daemon sees), so the secret never appears on the argv.
_DOCKER_ARGS = ("run", "-i", "--rm", "-e", GITHUB_PAT_ENV, _IMAGE, "stdio")


def build_github_mcp_client() -> McpClient:
    """Spawn the local github-mcp-server and return a client speaking to it.

    Raises ``RuntimeError`` (with no secret in the message) if the PAT is absent.
    """
    if not os.environ.get(GITHUB_PAT_ENV):
        raise RuntimeError(
            f"{GITHUB_PAT_ENV} is not set; cannot start the GitHub MCP server"
        )
    # Pass the current environment through so `docker run -e GITHUB_...` forwards
    # the token; we do not place it on the command line.
    server_params = StdioServerParameters(
        command="docker", args=list(_DOCKER_ARGS), env=dict(os.environ)
    )
    return McpClient(server_params=server_params)
