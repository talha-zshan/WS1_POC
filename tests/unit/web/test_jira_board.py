"""Unit tests for GET /jira/board (D14-a).

The board is a plain read view over ``JiraSource`` — NOT through the agent
pipeline (no LLM, no routing, no trace). It groups issues into status columns in
a fixed order, with any unknown status appended.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from chatbot.tools.jira_source import (
    CannedJiraSource,
    JiraError,
    JiraIssue,
    JiraSource,
)
from chatbot.web.app import create_app


def _client(source: JiraSource) -> TestClient:
    return TestClient(create_app(jira_source=source))


def test_board_groups_issues_into_status_columns() -> None:
    source = CannedJiraSource(
        issues=(
            JiraIssue(key="A-1", summary="open one", status="Open", url="http://x/A-1"),
            JiraIssue(key="A-2", summary="wip one", status="In Progress", url="http://x/A-2"),
            JiraIssue(key="A-3", summary="done one", status="Done", url="http://x/A-3"),
            JiraIssue(key="A-4", summary="open two", status="Open", url="http://x/A-4"),
        )
    )
    body = _client(source).get("/api/jira/board").json()
    columns = {col["status"]: col for col in body["columns"]}
    assert {issue["key"] for issue in columns["Open"]["issues"]} == {"A-1", "A-4"}
    assert [issue["key"] for issue in columns["In Progress"]["issues"]] == ["A-2"]
    assert [issue["key"] for issue in columns["Done"]["issues"]] == ["A-3"]


def test_columns_follow_a_fixed_order_then_unknown_statuses() -> None:
    source = CannedJiraSource(
        issues=(
            JiraIssue(key="A-3", summary="d", status="Done", url="http://x/A-3"),
            JiraIssue(key="A-9", summary="b", status="Blocked", url="http://x/A-9"),
            JiraIssue(key="A-1", summary="o", status="Open", url="http://x/A-1"),
        )
    )
    body = _client(source).get("/api/jira/board").json()
    order = [col["status"] for col in body["columns"]]
    # fixed leading order (Open, In Progress, Done), then unknowns like "Blocked".
    assert order.index("Open") < order.index("Done") < order.index("Blocked")


def test_issue_payload_shape_is_key_title_url_status() -> None:
    source = CannedJiraSource(
        issues=(
            JiraIssue(key="A-1", summary="the title", status="Open", url="http://x/A-1"),
        )
    )
    issue = _client(source).get("/api/jira/board").json()["columns"][0]["issues"][0]
    assert issue == {
        "key": "A-1",
        "title": "the title",
        "url": "http://x/A-1",
        "status": "Open",
    }


def test_empty_fixed_columns_are_still_present() -> None:
    # a board with only Open issues still shows the In Progress / Done columns
    # (empty), so the UI renders a stable three-column layout.
    source = CannedJiraSource(
        issues=(JiraIssue(key="A-1", summary="o", status="Open", url="http://x/A-1"),)
    )
    body = _client(source).get("/api/jira/board").json()
    columns = {col["status"]: col for col in body["columns"]}
    assert columns["In Progress"]["issues"] == []
    assert columns["Done"]["issues"] == []


def test_board_does_not_go_through_the_pipeline() -> None:
    # the board is a plain adapter: creating the app with no pipeline still serves
    # the board (proves it never touches routing/trace/LLM).
    body = _client(CannedJiraSource()).get("/api/jira/board").json()
    assert "columns" in body


class _UnavailableSource(CannedJiraSource):
    """A source whose board read fails — stands in for real Jira being down."""

    def board_issues(self) -> list[JiraIssue]:
        raise JiraError("Jira returned HTTP 502")


def test_board_returns_502_when_the_real_backend_fails() -> None:
    # a JiraError from a real source becomes a friendly 502, not an unhandled 500.
    response = TestClient(create_app(jira_source=_UnavailableSource())).get(
        "/api/jira/board"
    )
    assert response.status_code == 502


def test_create_app_without_a_source_uses_the_default() -> None:
    # the fallback branch (no injected source -> DEFAULT_JIRA_SOURCE) that
    # demos/serve.py's module-level app actually runs — exercised explicitly.
    body = TestClient(create_app()).get("/api/jira/board").json()
    keys = {issue["key"] for col in body["columns"] for issue in col["issues"]}
    assert {"FOO-101", "FOO-105"} <= keys
