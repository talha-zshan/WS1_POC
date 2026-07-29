"""Real github-mcp-server integration test (block 4b).

Marked ``integration`` and skipped unless Docker is up AND a PAT is exported, so
the default suite stays offline. It exercises the one path the units mock: the
StdioTransport spawning the real github-mcp-server and the client completing the
JSON-RPC handshake + a real read. READ-ONLY — it never creates an issue, so it
has no external side effect (the write tool's live exercise belongs to the
flagship journey against an approved target repo, D12).
"""
from __future__ import annotations

import os

import pytest

from chatbot.tools.github_mcp import GITHUB_PAT_ENV, build_github_mcp_client
from chatbot.tools.github_read_tool import GitHubReadTool

pytestmark = pytest.mark.integration


def _ready() -> bool:
    if not os.environ.get(GITHUB_PAT_ENV):
        return False
    try:
        import docker

        return bool(docker.from_env(timeout=3).ping())
    except Exception:
        return False


requires_github_mcp = pytest.mark.skipif(
    not _ready(), reason="needs Docker + GITHUB_PERSONAL_ACCESS_TOKEN"
)


@requires_github_mcp
def test_real_github_read_of_a_public_file() -> None:
    client = build_github_mcp_client()
    try:
        assert client.server_version is None  # not yet initialised
        out = GitHubReadTool(client=client).call(
            {"owner": "octocat", "repo": "Hello-World", "path": "README"}
        )
        assert "error" not in out, out
        # The FILE BODY, not the server's "successfully downloaded" status line
        # — the D16 regression guard. The server returns the body in an embedded
        # resource block, which the units can only assert against a fixture.
        assert "Hello World" in out["content"], out["content"][:200]
        assert out["truncated"] is False
        # the handshake ran as a side effect of the first call_tool
        assert client.server_version is not None
    finally:
        client.close()
