"""Route validation — the second checkpoint (PRD §13 check #2).

Checks the routing decision is internally consistent. WS1's one route rule:
any request carrying an attachment must go to ReAct, never to fast (§12.1).
Returns a structured ``ValidationCheckpoint`` the pipeline records and acts on;
``halted`` stops the request rather than running an inconsistent route.

Phase 2 note: ReAct is not registered yet, so an attachment request halts here
with an honest failure. ReAct lands in Phase 3; this checkpoint is unchanged.
"""
from __future__ import annotations

from chatbot.tracing.schema import ValidationCheckpoint

_REACT = "react"


def validate_route(
    *,
    strategy_name: str,
    has_attachments: bool,
    at: str,
) -> ValidationCheckpoint:
    findings: list[str] = []
    if has_attachments and strategy_name != _REACT:
        findings.append(
            f"attachment present but routed to {strategy_name!r}; "
            "files must route to react"
        )

    passed = not findings
    return ValidationCheckpoint(
        stage="route",
        result="pass" if passed else "fail",
        checks=("attachment_routes_to_react",),
        findings=tuple(findings),
        halted=not passed,
        at=at,
    )
