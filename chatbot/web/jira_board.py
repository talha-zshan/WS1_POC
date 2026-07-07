"""GET /jira/board — the read-only Jira board view (D14-a).

A plain adapter over :class:`~chatbot.tools.jira_source.JiraSource`: it groups the
issues into status columns and returns them for the UI. It does NOT go through the
agent pipeline — no LLM, no routing, no trace. Columns lead with a fixed order
(Open, In Progress, Done) so the board renders a stable layout even when a status
has no issues; any unknown status is appended in first-seen order.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from chatbot.tools.jira_source import JiraError, JiraSource

# The stable leading columns; unknown statuses are appended after these.
_FIXED_COLUMN_ORDER: tuple[str, ...] = ("Open", "In Progress", "Done")


def _column_order(statuses: list[str]) -> list[str]:
    """Fixed columns first (always present), then unknown statuses first-seen."""
    ordered = list(_FIXED_COLUMN_ORDER)
    for status in statuses:
        if status not in ordered:
            ordered.append(status)
    return ordered


def build_board(source: JiraSource) -> dict[str, object]:
    """Group the source's issues into ordered status columns."""
    issues = source.board_issues()
    order = _column_order([issue.status for issue in issues])
    columns = [
        {
            "status": status,
            "issues": [
                {
                    "key": issue.key,
                    "title": issue.summary,
                    "url": issue.url,
                    "status": issue.status,
                }
                for issue in issues
                if issue.status == status
            ],
        }
        for status in order
    ]
    return {"columns": columns}


def build_router(source: JiraSource) -> APIRouter:
    router = APIRouter()

    @router.get("/jira/board")
    def get_board() -> dict[str, object]:
        try:
            return build_board(source)
        except JiraError as exc:
            # a real Jira backend was unreachable / rejected auth; the frontend
            # renders a friendly "could not load the board" from this.
            raise HTTPException(status_code=502, detail="Jira is unavailable") from exc

    return router
