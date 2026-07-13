"""Unit tests for JiraSearchIssuesStub — a canned READ tool for the POC.

A real Jira MCP lands later; this stub lets the react loop exercise an external
data tool end-to-end (and prove the trace records a read-only external access)
without a network dependency.
"""
from __future__ import annotations

from chatbot.tools.interface import AccessMode
from chatbot.tools.jira_source import CannedJiraSource, JiraError
from chatbot.tools.jira_stub import JiraSearchIssuesStub


class _RaisingSource(CannedJiraSource):
    """A source whose reads fail — stands in for an unreachable real Jira."""

    @property
    def live(self) -> bool:
        return True

    def search_issues(self, jql: str) -> list[dict[str, str]]:
        raise JiraError("Jira returned HTTP 401")


class _LiveSource(CannedJiraSource):
    """A reachable live source — reports live=True and returns one issue."""

    @property
    def live(self) -> bool:
        return True

    def search_issues(self, jql: str) -> list[dict[str, str]]:
        return [{"key": "P-1", "summary": "real", "status": "Open"}]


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


def test_a_jira_error_becomes_a_correctable_observation_not_a_raise() -> None:
    # a real backend being unreachable must not raise out of the tool — it is a
    # correctable {"error": ...} observation the model can react to.
    tool = JiraSearchIssuesStub(source=_RaisingSource())
    result = tool.call({"jql": "project = FOO"})
    assert "error" in result and "Jira search failed" in result["error"]


def test_stub_flag_reflects_source_provenance() -> None:
    # canned -> stub True; a live source -> stub False.
    assert JiraSearchIssuesStub().call({"jql": "x"})["stub"] is True
    live = JiraSearchIssuesStub(source=_LiveSource())
    assert live.call({"jql": "x"})["stub"] is False
