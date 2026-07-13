"""Unit tests for RealJiraSource + build_jira_source (real Jira, offline).

Drives a real httpx.Client over httpx.MockTransport — no network — so the request
building and Jira-JSON parsing are exercised together. Both consumers (the agent
tool and the board) keep the same JiraSource shape; only the instance changes.
"""
from __future__ import annotations

from typing import Any

import httpx
import pytest

from chatbot.tools.jira_real import RealJiraSource, build_jira_source
from chatbot.tools.jira_source import DEFAULT_JIRA_SOURCE, JiraError, JiraIssue

_SEARCH_RESULT: dict[str, Any] = {
    "issues": [
        {
            "key": "PROJ-1",
            "fields": {"summary": "Do a thing", "status": {"name": "Open"}},
        },
        {"key": "PROJ-2", "fields": {"summary": "Ship it", "status": {"name": "Done"}}},
    ]
}


def _source(
    handler: Any, *, project_key: str = "PROJ"
) -> RealJiraSource:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return RealJiraSource(
        base_url="https://ws1.atlassian.net/",
        email="me@example.com",
        api_token="secret-token",
        project_key=project_key,
        client=client,
    )


def test_board_issues_parse_into_jira_issues_with_urls() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/api/3/search"
        return httpx.Response(200, json=_SEARCH_RESULT)

    issues = _source(handler).board_issues()
    assert issues == [
        JiraIssue("PROJ-1", "Do a thing", "Open", "https://ws1.atlassian.net/browse/PROJ-1"),
        JiraIssue("PROJ-2", "Ship it", "Done", "https://ws1.atlassian.net/browse/PROJ-2"),
    ]


def test_board_query_scopes_to_the_project() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["jql"] = request.url.params["jql"]
        return httpx.Response(200, json={"issues": []})

    _source(handler, project_key="FOO").board_issues()
    assert 'project = "FOO"' in seen["jql"]


def test_search_issues_returns_the_agent_tool_shape_and_passes_the_jql() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["jql"] = request.url.params["jql"]
        return httpx.Response(200, json=_SEARCH_RESULT)

    rows = _source(handler).search_issues("status = Open")
    assert seen["jql"] == "status = Open"
    assert rows[0] == {"key": "PROJ-1", "summary": "Do a thing", "status": "Open"}
    assert all(set(row) == {"key", "summary", "status"} for row in rows)


def test_missing_fields_fall_back_to_safe_defaults() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"issues": [{"key": "PROJ-9", "fields": {}}]})

    issue = _source(handler).board_issues()[0]
    assert issue.key == "PROJ-9"
    assert issue.summary == ""
    assert issue.status == "Unknown"


def test_an_http_error_becomes_a_jira_error_without_leaking() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "auth failed"})

    with pytest.raises(JiraError) as excinfo:
        _source(handler).board_issues()
    message = str(excinfo.value)
    assert "401" in message
    assert "secret-token" not in message  # the token never reaches the message


def test_a_transport_error_becomes_a_jira_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    with pytest.raises(JiraError):
        _source(handler).board_issues()


def test_a_200_with_an_unexpected_shape_becomes_a_jira_error() -> None:
    # a non-dict JSON body (e.g. a wrong endpoint / proxy error page served as
    # JSON) must not slip past as an AttributeError — it is a JiraError.
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[1, 2, 3])

    with pytest.raises(JiraError):
        _source(handler).search_issues("x")


def test_odd_issue_entries_are_skipped_not_crashed() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "issues": ["not-a-dict", {"key": "P-1", "fields": {"summary": "ok"}}]
            },
        )

    issues = _source(handler).board_issues()
    assert [i.key for i in issues] == ["P-1"]
    assert issues[0].status == "Unknown"  # missing status field -> default


def test_close_closes_the_underlying_client() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    source = RealJiraSource(
        base_url="https://ws1.atlassian.net",
        email="me@example.com",
        api_token="t",
        project_key="P",
        client=client,
    )
    source.close()
    assert client.is_closed


def test_build_jira_source_rejects_non_https() -> None:
    # cleartext Basic auth would expose the token — fall back to the stub.
    source = build_jira_source(
        use_real=True,
        base_url="http://ws1.atlassian.net",
        email="me@example.com",
        api_token="t",
        project_key="FOO",
    )
    assert source is DEFAULT_JIRA_SOURCE


def test_real_source_reports_live_true() -> None:
    assert _source(lambda r: httpx.Response(200, json={"issues": []})).live is True


def test_build_jira_source_returns_real_when_fully_configured() -> None:
    source = build_jira_source(
        use_real=True,
        base_url="https://ws1.atlassian.net",
        email="me@example.com",
        api_token="t",
        project_key="FOO",
    )
    assert isinstance(source, RealJiraSource)


def test_build_jira_source_falls_back_to_stub_when_flag_off() -> None:
    source = build_jira_source(
        use_real=False,
        base_url="https://ws1.atlassian.net",
        email="me@example.com",
        api_token="t",
        project_key="FOO",
    )
    assert source is DEFAULT_JIRA_SOURCE


def test_build_jira_source_falls_back_when_a_field_is_missing() -> None:
    # half-configured .env must not go live — safer to stay on the stub.
    source = build_jira_source(
        use_real=True,
        base_url="https://ws1.atlassian.net",
        email="me@example.com",
        api_token="",  # missing token
        project_key="FOO",
    )
    assert source is DEFAULT_JIRA_SOURCE
