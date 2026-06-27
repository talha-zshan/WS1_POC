"""Unit tests for JiraSearchIssuesStub — a canned READ tool for the POC.

A real Jira MCP lands later; this stub lets the react loop exercise an external
data tool end-to-end (and prove the trace records a read-only external access)
without a network dependency.
"""
from __future__ import annotations

from chatbot.tools.interface import AccessMode
from chatbot.tools.jira_stub import JiraSearchIssuesStub


def test_jira_stub_is_a_read_tool() -> None:
    tool = JiraSearchIssuesStub()
    assert tool.name == "jira_search_issues"
    assert tool.access_mode is AccessMode.READ
    assert isinstance(tool.description, str) and tool.description


def test_input_schema_requires_jql() -> None:
    schema = JiraSearchIssuesStub().input_schema
    assert schema["type"] == "object"
    assert "jql" in schema["properties"]
    assert schema["required"] == ["jql"]


def test_call_echoes_the_query_and_returns_canned_issues() -> None:
    tool = JiraSearchIssuesStub()
    result = tool.call({"jql": "project = FOO"})
    assert result["jql"] == "project = FOO"
    assert isinstance(result["issues"], list)
    assert len(result["issues"]) >= 1
    assert result["stub"] is True


def test_canned_issues_have_a_stable_shape() -> None:
    issue = JiraSearchIssuesStub().call({"jql": "x"})["issues"][0]
    assert set(issue) >= {"key", "summary", "status"}
