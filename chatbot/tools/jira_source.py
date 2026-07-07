"""The Jira source seam (D14-a): ``JiraSource`` (the shape) + the canned stub.

One source, two consumers (Decision D14): the agent's ``JiraSearchIssuesStub``
READ tool searches it; the web board endpoint (``chatbot/web/jira_board.py``)
groups it into columns. Both depend only on the ``JiraSource`` **Protocol**, so
the concrete implementation swaps freely — :class:`CannedJiraSource` here (offline
default) or ``chatbot/tools/jira_real.py``'s ``RealJiraSource`` (live REST).

``JiraSource`` is a structural Protocol (like the ``Tool`` family in
``interface.py``), NOT a base class to subclass — an implementation just needs the
four members. ``search_issues`` returns the agent-tool shape
(``key``/``summary``/``status`` dicts); ``board_issues`` returns the full records
(incl. url) the board renders; ``live`` reports data provenance; ``close`` releases
any resources.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class JiraError(RuntimeError):
    """A Jira read failed (e.g. a real backend was unreachable or rejected auth).

    Lives here, on the source contract, so both consumers (the agent tool and the
    board) can handle it without depending on the concrete real-source module.
    Its message never carries credentials.
    """


@dataclass(frozen=True)
class JiraIssue:
    key: str
    summary: str
    status: str
    url: str


class JiraSource(Protocol):
    """The read shape both the board and the agent tool depend on."""

    @property
    def live(self) -> bool:
        """Whether this reads a real backend (False for the canned stub)."""
        ...

    def search_issues(self, jql: str) -> list[dict[str, str]]:
        """The agent-tool view: ``key``/``summary``/``status`` dicts."""
        ...

    def board_issues(self) -> list[JiraIssue]:
        """The board view: full records (incl. url)."""
        ...

    def close(self) -> None:
        """Release any resources held (a no-op for the canned stub)."""
        ...


# Fixed sample issues spanning several statuses so the board has real columns.
# They are framed as WS1's own backlog so the deep-agent showcase (pick a ticket
# -> plan -> approve -> PR) targets tasks that are actually implementable against
# THIS repo. FOO-101 is the recommended showcase target: a small, self-contained
# script the writer can generate AND run in the (network-none, no-repo-files)
# sandbox to self-verify, matching the shape the flagship gating e2e proved.
# NOTE: this canned set grew from 2 to 5 issues when the source was extracted at
# D14-a (board-first). The agent's jira_search_issues tool returns all 5, so its
# trace ExternalDataAccess.records_accessed reads 5 (was 2) — expected.
_CANNED_ISSUES: tuple[JiraIssue, ...] = (
    JiraIssue(
        key="FOO-101",
        summary=(
            "Add a self-contained demo script that prints a short WS1 project "
            "summary"
        ),
        status="Open",
        url="https://jira.example.com/browse/FOO-101",
    ),
    JiraIssue(
        key="FOO-102",
        summary="Add rate limiting to the chat endpoint",
        status="In Progress",
        url="https://jira.example.com/browse/FOO-102",
    ),
    JiraIssue(
        key="FOO-103",
        summary="Document the trace schema quickstart in docs/",
        status="Open",
        url="https://jira.example.com/browse/FOO-103",
    ),
    JiraIssue(
        key="FOO-104",
        summary="Add a health-check endpoint returning build metadata",
        status="In Progress",
        url="https://jira.example.com/browse/FOO-104",
    ),
    JiraIssue(
        key="FOO-105",
        summary="Pin the GitHub MCP server image by digest",
        status="Done",
        url="https://jira.example.com/browse/FOO-105",
    ),
)


class CannedJiraSource:
    """The offline default: fixed sample issues, no network (POC stub)."""

    def __init__(self, *, issues: tuple[JiraIssue, ...] = _CANNED_ISSUES) -> None:
        self._issues = issues

    @property
    def live(self) -> bool:
        return False

    def close(self) -> None:
        """The canned source holds no resources — a no-op."""

    def search_issues(self, jql: str) -> list[dict[str, str]]:
        # The JQL is accepted for signature parity with a real client but ignored:
        # this is a canned stub that returns the same sample regardless of query.
        return [
            {"key": issue.key, "summary": issue.summary, "status": issue.status}
            for issue in self._issues
        ]

    def board_issues(self) -> list[JiraIssue]:
        return list(self._issues)


# Module-level default so both consumers share one instance unless one is injected.
DEFAULT_JIRA_SOURCE: JiraSource = CannedJiraSource()
