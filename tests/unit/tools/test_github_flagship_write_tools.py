"""Unit tests for the flagship GitHub write tools (branch / push / PR).

Same seam as test_github_write_tool.py: a FakeMcpClient injected as the client
(the narrow call_tool surface, now that McpClient wraps the mcp SDK). These three
tools complete the gated write path for the D12 journey — create a branch, push
generated files onto it, open the PR. Push is the one that carries model-generated
paths, so it must reject any unsafe path (chatbot.validation.paths) BEFORE anything
reaches the MCP server.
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
from tests.helpers import FakeMcpClient

_OK = {"content": [{"type": "text", "text": '{"ok": true}'}], "isError": False}


def _client(tool_result: dict[str, Any]) -> FakeMcpClient:
    return FakeMcpClient(tool_result)


# --- create_branch ----------------------------------------------------------


def test_create_branch_is_a_write_action_tool() -> None:
    tool = GitHubCreateBranchTool(client=_client(_OK))
    assert isinstance(tool, ActionTool)
    assert tool.access_mode is AccessMode.WRITE
    assert tool.name == "github_create_branch"


def test_create_branch_calls_mcp_with_optional_from_branch() -> None:
    client = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    out = tool.call(
        {"owner": "o", "repo": "r", "branch": "feat-x", "from_branch": "main"}
    )
    assert client.calls == [
        (
            "create_branch",
            {"owner": "o", "repo": "r", "branch": "feat-x", "from_branch": "main"},
        )
    ]
    assert "error" not in out


def test_create_branch_validates_before_calling_the_server() -> None:
    client = _client(_OK)
    tool = GitHubCreateBranchTool(client=client)
    out = tool.call({"owner": "o", "repo": "r"})  # missing branch
    assert "error" in out
    assert client.calls == []


def test_create_branch_action_targets_repo_at_branch() -> None:
    tool = GitHubCreateBranchTool(client=_client(_OK))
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
    client = _client(_OK)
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
    name, arguments = client.calls[0]
    assert name == "push_files"
    sent_files = arguments["files"]
    assert {"path": "src/app.py", "content": "print('hi')\n"} in sent_files
    assert {"path": "README.md", "content": "# hi\n"} in sent_files
    assert arguments["message"] == "add script"
    assert "error" not in out


def test_push_files_rejects_an_unsafe_path_without_calling_the_server() -> None:
    client = _client(_OK)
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
    assert client.calls == []


@pytest.mark.parametrize("branch", ["main", "master", "MAIN", " main "])
def test_push_files_refuses_a_protected_branch(branch: str) -> None:
    client = _client(_OK)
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
    assert client.calls == []


def test_push_files_rejects_an_empty_files_map() -> None:
    client = _client(_OK)
    tool = GitHubPushFilesTool(client=client)
    out = tool.call(
        {"owner": "o", "repo": "r", "branch": "b", "message": "m", "files": {}}
    )
    assert "error" in out
    assert client.calls == []


def test_push_files_rejects_non_string_content() -> None:
    client = _client(_OK)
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
    assert client.calls == []


def test_push_files_action_targets_repo_at_branch() -> None:
    tool = GitHubPushFilesTool(client=_client(_OK))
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
    client = _client(_OK)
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
    assert client.calls == [
        (
            "create_pull_request",
            {
                "owner": "o",
                "repo": "r",
                "title": "Add script",
                "head": "feat-x",
                "base": "main",
                "body": "why",
            },
        )
    ]
    assert "error" not in out


def test_create_pull_request_requires_head_and_base() -> None:
    client = _client(_OK)
    tool = GitHubCreatePullRequestTool(client=client)
    out = tool.call({"owner": "o", "repo": "r", "title": "t"})
    assert "error" in out
    assert client.calls == []


def test_create_pull_request_action_targets_the_merge_direction() -> None:
    tool = GitHubCreatePullRequestTool(client=_client(_OK))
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
    tool = GitHubCreatePullRequestTool(
        client=_client(
            {"content": [{"type": "text", "text": "denied"}], "isError": True}
        )
    )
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
