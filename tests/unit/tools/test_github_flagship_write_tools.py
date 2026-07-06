"""Unit tests for the flagship GitHub write tools (branch / push / PR).

Same seam as test_github_write_tool.py: a real McpClient over a fake
transport. These three tools complete the gated write path for the D12
journey — create a branch, push generated files onto it, open the PR. Push
is the one that carries model-generated paths, so it must reject any unsafe
path (chatbot.validation.paths) BEFORE anything reaches the MCP server.
"""
from __future__ import annotations

from typing import Any

import pytest

from chatbot.tools.github_write_tool import (
    GitHubCreateBranchTool,
    GitHubCreatePullRequestTool,
    GitHubPushFilesTool,
)
from chatbot.tools.interface import AccessMode, ActionTool
from chatbot.tools.mcp_client import McpClient


class _FakeTransport:
    def __init__(self, tool_result: dict[str, Any]) -> None:
        self.sent: list[dict[str, Any]] = []
        self._tool_result = tool_result
        self._queue: list[dict[str, Any]] = []

    def send(self, message: dict[str, Any]) -> None:
        self.sent.append(message)
        if "id" not in message:
            return
        result: dict[str, Any] = (
            {"serverInfo": {"version": "1.0.0"}}
            if message["method"] == "initialize"
            else self._tool_result
        )
        self._queue.append({"jsonrpc": "2.0", "id": message["id"], "result": result})

    def receive(self) -> dict[str, Any]:
        return self._queue.pop(0)

    def close(self) -> None:
        pass


_OK = {"content": [{"type": "text", "text": '{"ok": true}'}], "isError": False}


def _client(tool_result: dict[str, Any]) -> tuple[McpClient, _FakeTransport]:
    transport = _FakeTransport(tool_result)
    return McpClient(transport=transport), transport


def _tool_calls(transport: _FakeTransport) -> list[dict[str, Any]]:
    return [m for m in transport.sent if m.get("method") == "tools/call"]


# --- create_branch ----------------------------------------------------------


def test_create_branch_is_a_write_action_tool() -> None:
    client, _ = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    assert isinstance(tool, ActionTool)
    assert tool.access_mode is AccessMode.WRITE
    assert tool.name == "github_create_branch"


def test_create_branch_calls_mcp_with_optional_from_branch() -> None:
    client, transport = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    out = tool.call(
        {"owner": "o", "repo": "r", "branch": "feat-x", "from_branch": "main"}
    )
    call = _tool_calls(transport)[0]["params"]
    assert call["name"] == "create_branch"
    assert call["arguments"] == {
        "owner": "o",
        "repo": "r",
        "branch": "feat-x",
        "from_branch": "main",
    }
    assert "error" not in out


def test_create_branch_validates_before_calling_the_server() -> None:
    client, transport = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    out = tool.call({"owner": "o", "repo": "r"})  # missing branch
    assert "error" in out
    assert _tool_calls(transport) == []


def test_create_branch_action_targets_repo_at_branch() -> None:
    client, _ = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    params = {"owner": "o", "repo": "r", "branch": "feat-x"}
    action = tool.describe_action(
        params=params,
        result=tool.call(params),
        at="2026-07-05T00:00:00Z",
        tool_call_ref="tool-1",
        invoked_by_agent="lead",
        step_id=4,
    )
    assert action.system == "github"
    assert action.operation == "create_branch"
    assert action.target == "o/r@feat-x"
    assert action.result_status == "success"
    assert action.reversible is True
    assert action.tool_call_ref == "tool-1"


# --- push_files ---------------------------------------------------------------


def test_push_files_translates_the_files_map_for_mcp() -> None:
    client, transport = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {
            "owner": "o",
            "repo": "r",
            "branch": "feat-x",
            "message": "add script",
            "files": {"src/app.py": "print('hi')\n", "README.md": "# hi\n"},
        }
    )
    call = _tool_calls(transport)[0]["params"]
    assert call["name"] == "push_files"
    sent_files = call["arguments"]["files"]
    assert {"path": "src/app.py", "content": "print('hi')\n"} in sent_files
    assert {"path": "README.md", "content": "# hi\n"} in sent_files
    assert call["arguments"]["message"] == "add script"
    assert "error" not in out


def test_push_files_rejects_an_unsafe_path_without_calling_the_server() -> None:
    client, transport = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {
            "owner": "o",
            "repo": "r",
            "branch": "feat-x",
            "message": "m",
            "files": {"../escape.py": "boom"},
        }
    )
    assert "error" in out
    assert "../escape.py" in out["error"]
    assert _tool_calls(transport) == []


@pytest.mark.parametrize("branch", ["main", "master", "MAIN", " main "])
def test_push_files_refuses_a_protected_branch(branch: str) -> None:
    client, transport = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {
            "owner": "o",
            "repo": "r",
            "branch": branch,
            "message": "m",
            "files": {"app.py": "print('hi')"},
        }
    )
    assert "error" in out
    assert "protected" in out["error"]
    assert _tool_calls(transport) == []


def test_push_files_rejects_an_empty_files_map() -> None:
    client, transport = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {"owner": "o", "repo": "r", "branch": "b", "message": "m", "files": {}}
    )
    assert "error" in out
    assert _tool_calls(transport) == []


def test_push_files_rejects_non_string_content() -> None:
    client, transport = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {
            "owner": "o",
            "repo": "r",
            "branch": "b",
            "message": "m",
            "files": {"a.py": 42},
        }
    )
    assert "error" in out
    assert _tool_calls(transport) == []


def test_push_files_action_targets_repo_at_branch() -> None:
    client, _ = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    params = {
        "owner": "o",
        "repo": "r",
        "branch": "feat-x",
        "message": "m",
        "files": {"a.py": "x = 1\n"},
    }
    action = tool.describe_action(
        params=params,
        result=tool.call(params),
        at="2026-07-05T00:00:00Z",
        tool_call_ref="tool-2",
        invoked_by_agent="lead",
        step_id=5,
    )
    assert action.operation == "push_files"
    assert action.target == "o/r@feat-x"
    assert action.result_status == "success"
    assert action.reversible is True


# --- create_pull_request ------------------------------------------------------


def test_create_pull_request_calls_mcp() -> None:
    client, transport = _client(_OK)
    tool = GitHubCreatePullRequestTool(client=client)
    out = tool.call(
        {
            "owner": "o",
            "repo": "r",
            "title": "Add script",
            "head": "feat-x",
            "base": "main",
            "body": "why",
        }
    )
    call = _tool_calls(transport)[0]["params"]
    assert call["name"] == "create_pull_request"
    assert call["arguments"] == {
        "owner": "o",
        "repo": "r",
        "title": "Add script",
        "head": "feat-x",
        "base": "main",
        "body": "why",
    }
    assert "error" not in out


def test_create_pull_request_requires_head_and_base() -> None:
    client, transport = _client(_OK)
    tool = GitHubCreatePullRequestTool(client=client)
    out = tool.call({"owner": "o", "repo": "r", "title": "t"})
    assert "error" in out
    assert _tool_calls(transport) == []


def test_create_pull_request_action_targets_the_merge_direction() -> None:
    client, _ = _client(_OK)
    tool = GitHubCreatePullRequestTool(client=client)
    params = {
        "owner": "o",
        "repo": "r",
        "title": "t",
        "head": "feat-x",
        "base": "main",
    }
    action = tool.describe_action(
        params=params,
        result=tool.call(params),
        at="2026-07-05T00:00:00Z",
        tool_call_ref="tool-3",
        invoked_by_agent="lead",
        step_id=6,
    )
    assert action.operation == "create_pull_request"
    assert action.target == "o/r:feat-x->main"
    assert action.result_status == "success"
    assert action.reversible is True


def test_failed_mcp_write_maps_to_error_action() -> None:
    client, _ = _client(
        {"content": [{"type": "text", "text": "denied"}], "isError": True}
    )
    tool = GitHubCreatePullRequestTool(client=client)
    params = {"owner": "o", "repo": "r", "title": "t", "head": "h", "base": "b"}
    out = tool.call(params)
    assert "error" in out
    action = tool.describe_action(
        params=params,
        result=out,
        at="2026-07-05T00:00:00Z",
        tool_call_ref="tool-1",
        invoked_by_agent="lead",
        step_id=None,
    )
    assert action.result_status == "error"
    assert action.error is not None
