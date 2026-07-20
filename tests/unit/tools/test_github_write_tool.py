"""Unit tests for GitHubWriteTool (block 4b) — the gated WRITE tool.

Injects a FakeMcpClient (the narrow call_tool surface, now that McpClient wraps
the mcp SDK). These cover the tool in isolation (identity, validation, call
shaping, the ActionTaken it builds); the loop-level write-gate enforcement
(refuse when closed, record ActionTaken when open) is covered in
test_react_loop.py where the gate lives.
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.github_write_tool import GitHubWriteTool
from chatbot.tools.interface import AccessMode, ActionTool
from tests.helpers import FakeMcpClient

_OK = {"content": [{"type": "text", "text": '{"number": 7}'}], "isError": False}


def _tool(tool_result: dict[str, Any]) -> tuple[GitHubWriteTool, FakeMcpClient]:
    client = FakeMcpClient(tool_result)
    return GitHubWriteTool(client=client), client


def test_is_a_write_action_tool() -> None:
    tool, _ = _tool(_OK)
    assert isinstance(tool, ActionTool)
    assert tool.access_mode is AccessMode.WRITE
    assert tool.tool_type == "mcp"
    assert tool.source == "github"


def test_input_schema_requires_owner_repo_title() -> None:
    schema = _tool(_OK)[0].input_schema
    assert set(schema["required"]) == {"owner", "repo", "title"}


def test_call_invokes_create_issue() -> None:
    tool, client = _tool(_OK)
    out = tool.call({"owner": "o", "repo": "r", "title": "Bug", "body": "details"})
    assert client.calls == [
        (
            "create_issue",
            {"owner": "o", "repo": "r", "title": "Bug", "body": "details"},
        )
    ]
    assert "error" not in out


def test_call_validates_title_without_calling_the_server() -> None:
    tool, client = _tool(_OK)
    out = tool.call({"owner": "o", "repo": "r"})  # missing title
    assert "error" in out
    assert client.calls == []


def test_call_maps_mcp_error_to_correctable_error() -> None:
    tool, _ = _tool(
        {"content": [{"type": "text", "text": "forbidden"}], "isError": True}
    )
    out = tool.call({"owner": "o", "repo": "r", "title": "x"})
    assert "error" in out
    assert "forbidden" in out["error"]


def test_describe_action_records_a_reversible_write_linked_to_its_tool_call() -> None:
    tool, _ = _tool(_OK)
    params = {"owner": "o", "repo": "r", "title": "Bug"}
    out = tool.call(params)
    action = tool.describe_action(
        params=params,
        result=out,
        at="2026-06-30T00:00:00Z",
        tool_call_ref="tool-4",
        invoked_by_agent="writer",
        step_id=2,
    )
    assert action.system == "github"
    assert action.operation == "create_issue"
    assert action.target == "o/r"
    assert action.access_mode == "write"
    assert action.result_status == "success"
    assert action.reversible is True
    assert action.tool_call_ref == "tool-4"
    assert action.invoked_by_agent == "writer"
    assert action.step_id == 2


def test_describe_action_marks_a_failed_write_as_error() -> None:
    tool, _ = _tool(_OK)
    action = tool.describe_action(
        params={"owner": "o", "repo": "r", "title": "x"},
        result={"error": "forbidden"},
        at="2026-06-30T00:00:00Z",
        tool_call_ref="tool-1",
        invoked_by_agent="writer",
        step_id=None,
    )
    assert action.result_status == "error"
    assert action.error == "forbidden"
