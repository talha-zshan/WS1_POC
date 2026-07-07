"""RealJiraSource — a live Jira Cloud read behind the ``JiraSource`` seam.

Chosen over an MCP subprocess for the POC (Decision: direct REST client): it is
the smallest thing that makes the board tab and the agent's ``jira_search_issues``
tool show real tickets, and it reuses ``httpx`` (already a dependency). Both
consumers keep talking to the same ``JiraSource`` shape — only the instance
changes, selected by :func:`build_jira_source` from config.

Auth is HTTP Basic with the Atlassian account email + an API token (created at
id.atlassian.com/manage-profile/security/api-tokens). The token is only ever put
in the ``httpx`` auth (an ``Authorization`` header), never on a URL, argv, log, or
error message.

Endpoint: the classic Jira Cloud search ``GET /rest/api/3/search`` (jql + fields).
If your site has moved to the enhanced ``/rest/api/3/search/jql``, change
``_SEARCH_PATH`` — the issue shape (``key`` / ``fields.summary`` /
``fields.status.name``) is the same on both.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from chatbot.tools.jira_source import (
    DEFAULT_JIRA_SOURCE,
    JiraError,
    JiraIssue,
    JiraSource,
)

logger = logging.getLogger(__name__)

_SEARCH_PATH = "/rest/api/3/search"
_FIELDS = "summary,status"
_DEFAULT_MAX_RESULTS = 50
_TIMEOUT_SECONDS = 15.0


class RealJiraSource(JiraSource):
    """A ``JiraSource`` backed by a real Jira Cloud site over REST.

    Subclasses the canned source purely so the ``JiraSource`` type flows through
    both consumers unchanged; it uses none of the parent's canned data (it passes
    an empty tuple up) and overrides both read methods with live calls.
    """

    def __init__(
        self,
        *,
        base_url: str,
        email: str,
        api_token: str,
        project_key: str,
        max_results: int = _DEFAULT_MAX_RESULTS,
        client: httpx.Client | None = None,
    ) -> None:
        super().__init__(issues=())
        self._base = base_url.rstrip("/")
        self._project = project_key
        self._max = max_results
        # The token rides in the auth header only — never on the URL/argv/logs.
        self._client = client or httpx.Client(
            auth=(email, api_token), timeout=_TIMEOUT_SECONDS
        )

    @property
    def live(self) -> bool:
        return True

    def close(self) -> None:
        """Release the httpx connection pool (wired to the server's shutdown)."""
        self._client.close()

    def search_issues(self, jql: str) -> list[dict[str, str]]:
        # NOTE: the agent's search is intentionally NOT scoped to jira_project_key
        # (unlike board_issues) — it runs the model's JQL as-is, bounded only by
        # what the API token can read. Scope the token in Atlassian to limit it.
        return [
            {"key": key, "summary": summary, "status": status}
            for key, summary, status in self._issues_for(jql)
        ]

    def board_issues(self) -> list[JiraIssue]:
        jql = f'project = "{self._project}" ORDER BY status'
        return [
            JiraIssue(
                key=key,
                summary=summary,
                status=status,
                url=f"{self._base}/browse/{key}",
            )
            for key, summary, status in self._issues_for(jql)
        ]

    def _issues_for(self, jql: str) -> list[tuple[str, str, str]]:
        """(key, summary, status) per issue — robust to missing/odd fields."""
        rows: list[tuple[str, str, str]] = []
        for issue in self._raw_search(jql):
            fields = issue.get("fields")
            fields = fields if isinstance(fields, dict) else {}
            status = fields.get("status")
            name = status.get("name") if isinstance(status, dict) else None
            summary = fields.get("summary")
            rows.append(
                (
                    str(issue.get("key", "")),
                    summary if isinstance(summary, str) else "",
                    name if isinstance(name, str) else "Unknown",
                )
            )
        return rows

    def _raw_search(self, jql: str) -> list[dict[str, Any]]:
        # Everything that can fail on an unexpected/hostile response — transport
        # errors, a malformed URL, non-JSON, or a 200 whose body isn't the shape
        # we expect — normalises to JiraError, the contract both consumers handle
        # (never an AttributeError leaking past their `except JiraError`).
        try:
            response = self._client.get(
                f"{self._base}{_SEARCH_PATH}",
                params={"jql": jql, "fields": _FIELDS, "maxResults": self._max},
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise TypeError("response body is not a JSON object")
            issues = payload.get("issues")
        except httpx.HTTPStatusError as exc:
            # status code is safe to surface; the response body may echo the query
            # but never the auth header, so we deliberately omit the body.
            raise JiraError(f"Jira returned HTTP {exc.response.status_code}") from exc
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError) as exc:
            # transport/URL/JSON/shape error — type name only, never a secret.
            raise JiraError(f"Jira request failed: {type(exc).__name__}") from exc
        return [issue for issue in issues if isinstance(issue, dict)] if isinstance(
            issues, list
        ) else []


def build_jira_source(
    *,
    use_real: bool,
    base_url: str,
    email: str,
    api_token: str,
    project_key: str,
) -> JiraSource:
    """The configured Jira source: real when opted-in and fully set, else the stub.

    Requiring ALL four fields (not just the flag) means a half-configured .env
    falls back to the offline stub rather than failing at startup. A non-https
    base_url also falls back: Basic auth over cleartext would expose the token.
    """
    if not (use_real and base_url and email and api_token and project_key):
        return DEFAULT_JIRA_SOURCE
    if not base_url.lower().startswith("https://"):
        logger.warning(
            "use_real_jira is set but jira_base_url is not https:// — refusing to "
            "send credentials over cleartext; falling back to the canned stub."
        )
        return DEFAULT_JIRA_SOURCE
    return RealJiraSource(
        base_url=base_url,
        email=email,
        api_token=api_token,
        project_key=project_key,
    )
