"""Live external toolset for the flagship deep-agent journey.

``build_pipeline`` is offline by default — unit tests and the plain CLI never
need Docker, a PAT, or the network. The flagship journey does: the researcher
reads the repo through WS1's own GitHub MCP client, and the lead's plan steps
run the sandbox and the three gated GitHub writes. This module builds those
two toolsets from one shared MCP client; ``build_pipeline`` wires them only
when explicitly asked (``live_external_tools=True``), so going live is always
a deliberate choice that fails fast when the PAT or Docker is absent.
"""
from __future__ import annotations

from chatbot.tools.github_read_tool import GitHubReadTool
from chatbot.tools.github_write_tool import (
    GitHubCreateBranchTool,
    GitHubCreatePullRequestTool,
    GitHubPushFilesTool,
)
from chatbot.tools.interface import Tool
from chatbot.tools.mcp_client import McpClient
from chatbot.tools.sandbox import DockerSandbox


def build_live_read_tools(client: McpClient) -> tuple[Tool, ...]:
    """READ tools shared by researcher, reviewer, and lead steps."""
    return (GitHubReadTool(client=client),)


def build_live_action_tools(
    client: McpClient, *, sandbox: DockerSandbox | None = None
) -> tuple[Tool, ...]:
    """The lead-step toolset: the sandbox plus the three gated GitHub writes.

    The write tools stay behind the loop's write gate regardless of being
    wired here — wiring grants nothing until a hash-verified plan approval
    opens the gate. ``sandbox`` is injectable for offline tests; the default
    builds the real Docker-backed one (construction is offline-safe, the
    docker SDK loads lazily at first run).
    """
    return (
        sandbox or DockerSandbox(),
        GitHubCreateBranchTool(client=client),
        GitHubPushFilesTool(client=client),
        GitHubCreatePullRequestTool(client=client),
    )
