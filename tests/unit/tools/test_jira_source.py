"""Unit tests for CannedJiraSource — the shared canned Jira data (D14-a).

One source, two consumers: the agent's ``JiraSearchIssuesStub`` READ tool and the
web board endpoint. These tests pin the source's shape and prove the stub reads
from an injected source (so the board and the tool can share one instance).
"""
from __future__ import annotations

from chatbot.tools.jira_source import CannedJiraSource, JiraIssue
from chatbot.tools.jira_stub import JiraSearchIssuesStub


def test_default_source_spans_multiple_statuses() -> None:
    # a meaningful board needs issues across columns, not all in one status.
    statuses = {issue.status for issue in CannedJiraSource().board_issues()}
    assert len(statuses) >= 2


def test_board_issues_carry_key_summary_status_and_url() -> None:
    issue = CannedJiraSource().board_issues()[0]
    assert isinstance(issue, JiraIssue)
    assert issue.key and issue.summary and issue.status and issue.url


def test_search_issues_returns_the_agent_tool_shape() -> None:
    # the historical stub shape: key / summary / status dicts (no url).
    rows = CannedJiraSource().search_issues("project = FOO")
    assert rows
    assert all(set(row) == {"key", "summary", "status"} for row in rows)


def test_stub_reads_from_the_injected_source() -> None:
    # proving "two consumers, one source": a custom source flows through the tool.
    only = JiraIssue(
        key="BAR-1", summary="only issue", status="Open", url="http://x/BAR-1"
    )
    stub = JiraSearchIssuesStub(source=CannedJiraSource(issues=(only,)))
    result = stub.call({"jql": "anything"})
    assert result["issues"] == [
        {"key": "BAR-1", "summary": "only issue", "status": "Open"}
    ]
    assert result["total"] == 1


def test_stub_defaults_to_the_shared_source() -> None:
    # no injection -> the module default source; behaviour unchanged for callers.
    result = JiraSearchIssuesStub().call({"jql": "x"})
    assert len(result["issues"]) >= 1
    assert set(result["issues"][0]) >= {"key", "summary", "status"}
