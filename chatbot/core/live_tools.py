"""Live external toolset for the flagship deep-agent journey.

``build_pipeline`` is offline by default — unit tests and the plain CLI never
need Docker, a PAT, or the network. The flagship journey does: the researcher
reads the repo through WS1's own GitHub MCP client, the writer verifies its
code in the Docker sandbox (K.1 revision), and the lead's plan steps perform
the three gated GitHub writes.

Registration is config-driven at the SERVER level: ``build_live_tools`` iterates
the stdio MCP servers declared in ``config/mcp.yaml``, builds a client per server,
and looks its tool wrappers up in ``_SERVER_TOOLSETS`` — so adding a server is a
config entry plus one registry line, no edit to the pipeline. The tool WRAPPERS
themselves stay hand-written (deliberately not genericized). ``build_pipeline``
wires the result only when explicitly asked (``live_external_tools=True``), so
going live is always a deliberate choice that fails fast when the PAT or Docker
is absent.
"""
from __future__ import annotations

from collections.abc import Callable

from chatbot.tools.github_read_tool import GitHubReadTool
from chatbot.tools.github_write_tool import (
    GitHubCreateBranchTool,
    GitHubCreatePullRequestTool,
    GitHubPushFilesTool,
)
from chatbot.tools.interface import Tool
from chatbot.tools.mcp_client import McpClient, McpToolClient
from chatbot.tools.mcp_config import McpConfig
from chatbot.tools.sandbox import DockerSandbox

# A per-server toolset builder: given that server's client, return its
# (read_tools, action_tools). Kept client-injectable so each server's wrappers
# stay unit-testable offline with a fake client.
ToolsetBuilder = Callable[[McpToolClient], tuple[tuple[Tool, ...], tuple[Tool, ...]]]


def github_toolset(
    client: McpToolClient,
) -> tuple[tuple[Tool, ...], tuple[Tool, ...]]:
    """The GitHub server's wrappers: read tools, and the three gated writes.

    The write tools stay behind the loop's write gate regardless of being wired
    here — wiring grants nothing until a hash-verified plan approval opens the
    gate. The sandbox is deliberately NOT here (K.1 revision): the agent that can
    write externally never runs generated code, and the agent that runs generated
    code (the writer) can never write.
    """
    read_tools: tuple[Tool, ...] = (GitHubReadTool(client=client),)
    action_tools: tuple[Tool, ...] = (
        GitHubCreateBranchTool(client=client),
        GitHubPushFilesTool(client=client),
        GitHubCreatePullRequestTool(client=client),
    )
    return read_tools, action_tools


# server name (config/mcp.yaml) -> its hand-written toolset builder.
_SERVER_TOOLSETS: dict[str, ToolsetBuilder] = {"github": github_toolset}


def build_live_tools(
    config: McpConfig | None = None,
) -> tuple[tuple[Tool, ...], tuple[Tool, ...]]:
    """Assemble (read_tools, action_tools) from every server in config/mcp.yaml.

    Spawns a real MCP client per configured server, so this runs only on the live
    path (``config`` is injectable for tests). Fails fast if a configured server
    has no registered toolset — a config/code mismatch, not a silent no-op.
    """
    cfg = config or McpConfig.from_file()
    read_tools: list[Tool] = []
    action_tools: list[Tool] = []
    for name in cfg.server_names():
        toolset = _SERVER_TOOLSETS.get(name)
        if toolset is None:
            raise ValueError(
                f"MCP server {name!r} is configured but has no registered "
                "toolset in live_tools._SERVER_TOOLSETS"
            )
        cfg.require_env(name)
        client = McpClient(server_params=cfg.build_server_params(name))
        reads, actions = toolset(client)
        read_tools.extend(reads)
        action_tools.extend(actions)
    return tuple(read_tools), tuple(action_tools)


def build_live_execution_tools(
    *, sandbox: DockerSandbox | None = None
) -> tuple[Tool, ...]:
    """The writer's toolset: the Docker sandbox, and nothing else.

    Not an MCP server, so it is not part of the config-driven registration.
    ``sandbox`` is injectable for offline tests; the default builds the real
    Docker-backed one (construction is offline-safe, the docker SDK loads lazily
    at first run).
    """
    return (sandbox or DockerSandbox(),)
