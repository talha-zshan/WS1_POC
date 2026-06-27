"""JiraSearchIssuesStub — a canned READ tool standing in for a Jira MCP.

The POC's first external-data tool. A real Jira MCP lands later; this stub lets
the react loop exercise a tool end-to-end and prove the trace records a
read-only external access, with no network dependency. It returns fixed sample
issues regardless of the query (echoing the query back so the trace shows what
was asked).
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.interface import AccessMode

_NAME = "jira_search_issues"

# Fixed sample results — this is a stub, not a real backend.
_CANNED_ISSUES: tuple[dict[str, str], ...] = (
    {
        "key": "FOO-101",
        "summary": "Login page returns 500 on empty password",
        "status": "Open",
    },
    {
        "key": "FOO-102",
        "summary": "Add rate limiting to the search endpoint",
        "status": "In Progress",
    },
)


class JiraSearchIssuesStub:
    @property
    def name(self) -> str:
        return _NAME

    @property
    def description(self) -> str:
        return (
            "Search Jira issues with a JQL query and return matching issues. "
            "(POC stub: returns fixed sample issues regardless of the query.)"
        )

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.READ

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "jql": {
                    "type": "string",
                    "description": "A Jira Query Language (JQL) string.",
                }
            },
            "required": ["jql"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        # jql is schema-required; validate at the boundary and return a
        # correctable error to the model rather than silently querying for "".
        jql = params.get("jql")
        if not isinstance(jql, str) or not jql:
            return {"error": "jql is required and must be a non-empty string"}
        return {
            "jql": jql,
            "issues": [dict(issue) for issue in _CANNED_ISSUES],
            "total": len(_CANNED_ISSUES),
            "stub": True,
        }
