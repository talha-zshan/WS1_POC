"""Live external toolset for the flagship deep-agent journey.

``build_pipeline`` is offline by default — unit tests and the plain CLI never
need Docker, a PAT, or the network. The flagship journey does: the researcher
reads the repo through WS1's own GitHub MCP client, the writer verifies its
code in the Docker sandbox (K.1 revision), and the lead's plan steps perform
the three gated GitHub writes. This module builds those toolsets (read /
execute / action) from one shared MCP client; ``build_pipeline`` wires them
only when explicitly asked (``live_external_tools=True``), so going live is
always a deliberate choice that fails fast when the PAT or Docker is absent.
"""
from __future__ import annotations

from chatbot.tools.github_read_tool import GitHubReadTool
from chatbot.tools.github_write_tool import (
    GitHubCreateBranchTool,
    GitHubCreatePullRequestTool,
    GitHubPushFilesTool,
)
from chatbot.tools.interface import Tool
from chatbot.tools.mcp_client import McpToolClient
from chatbot.tools.sandbox import DockerSandbox


def build_live_read_tools(client: McpToolClient) -> tuple[Tool, ...]:
    """READ tools shared by researcher, reviewer, and lead steps."""
    return (GitHubReadTool(client=client),)


def build_live_execution_tools(
    *, sandbox: DockerSandbox | None = None
) -> tuple[Tool, ...]:
    """The writer's toolset: the Docker sandbox, and nothing else.

    ``sandbox`` is injectable for offline tests; the default builds the real
    Docker-backed one (construction is offline-safe, the docker SDK loads
    lazily at first run).
    """
    return (sandbox or DockerSandbox(),)


def build_live_action_tools(client: McpToolClient) -> tuple[Tool, ...]:
    """The lead-step toolset: exactly the three gated GitHub writes.

    The write tools stay behind the loop's write gate regardless of being
    wired here — wiring grants nothing until a hash-verified plan approval
    opens the gate. The sandbox is deliberately NOT here (K.1 revision):
    the agent that can write externally never runs generated code, and the
    agent that runs generated code (the writer) can never write.
    """
    return (
        GitHubCreateBranchTool(client=client),
        GitHubPushFilesTool(client=client),
        GitHubCreatePullRequestTool(client=client),
    )
