"""JiraSearchIssuesStub — a canned READ tool standing in for a Jira MCP.

The POC's first external-data tool. A real Jira MCP lands later; this stub lets
the react loop exercise a tool end-to-end and prove the trace records a
read-only external access, with no network dependency. It reads from a shared
:class:`~chatbot.tools.jira_source.JiraSource` (Decision D14: one source, two
consumers — this tool and the web board), returning fixed sample issues
regardless of the query (echoing the query back so the trace shows what was
asked).
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.interface import AccessMode
from chatbot.tools.jira_source import DEFAULT_JIRA_SOURCE, JiraError, JiraSource
from chatbot.tracing.schema import ExternalDataAccess

_NAME = "jira_search_issues"
_SYSTEM = "jira"


class JiraSearchIssuesStub:
    def __init__(self, *, source: JiraSource | None = None) -> None:
        self._source = source or DEFAULT_JIRA_SOURCE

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
    def tool_type(self) -> str:
        return "mcp"

    @property
    def source(self) -> str:
        return _SYSTEM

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
        try:
            issues = self._source.search_issues(jql)
        except JiraError as exc:
            # a real backend was unreachable / rejected auth — a correctable
            # observation for the model, not a loop-killing exception.
            return {"error": f"Jira search failed: {exc}"}
        return {
            "jql": jql,
            "issues": issues,
            "total": len(issues),
            "stub": not self._source.live,
        }

    def describe_access(
        self, *, params: dict[str, Any], result: dict[str, Any], at: str
    ) -> ExternalDataAccess:
        """Describe this read for the trace's external_data_access block."""
        issues = result.get("issues", [])
        records = len(issues) if isinstance(issues, list) else 0
        return ExternalDataAccess(
            system=_SYSTEM,
            access_mode=self.access_mode.value,
            scope=str(params.get("jql", "")),
            records_accessed=records,
            data_classification="internal",
            at=at,
        )
