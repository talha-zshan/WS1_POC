"""Run the flagship deep-agent journey interactively — plan, approve, real PR.

Usage:
    .venv/bin/python demos/run_flagship.py [request...]

The LIVE counterpart to run_spine.py: builds the production pipeline with
``live_external_tools=True`` (WS1's own GitHub MCP server + Docker sandbox +
the three gated GitHub writes), sends the flagship request, prints the plan the
lead proposes, and asks YOU to approve it — the terminal stand-in for the D14
plan card. Approval sends the turn-2 continuation (Decision K.1), which is the
one path that opens the write gate. Expect a real branch + pull request on
talha-zshan/WS1_POC; merging or closing it is the second, human gate (D12).

Needs Docker running, the ws1-sandbox:latest image, and a GitHub PAT — read
from the environment, falling back to the repo's .env (never printed).
Traces land under data/traces/ so the run can be audited afterwards.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_TARGET = "talha-zshan/WS1_POC"


def _load_pat_from_dotenv() -> None:
    """Lift the PAT from .env into the env if absent — never printed/logged."""
    from dotenv import dotenv_values

    from chatbot.tools.github_mcp import GITHUB_PAT_ENV

    if os.environ.get(GITHUB_PAT_ENV):
        return
    value = dotenv_values(_ROOT / ".env").get(GITHUB_PAT_ENV)
    if value:
        os.environ[GITHUB_PAT_ENV] = value


def _default_request(branch: str) -> str:
    return (
        f"Please take this on as a full piece of work: read the README.md of "
        f"the GitHub repo {_TARGET} to understand what the project is, then "
        f"write one small self-contained Python script, "
        f"demos/flagship_hello.py, that prints a short two-line summary of "
        f"the project, consistent with what the research found. Check that "
        f"the script actually runs in the sandbox. Then create a new branch "
        f"named {branch} in {_TARGET} and open a pull request from {branch} "
        f"into main containing exactly that one new file. Never push to "
        f"main directly."
    )


def _print_actions(traces_dir: Path, trace_id: str) -> None:
    trace = json.loads((traces_dir / f"{trace_id}.json").read_text())
    actions = trace["actions_taken"]
    if not actions:
        print("actions : (none recorded)")
        return
    print("actions :")
    for action in actions:
        print(
            f"  - {action['operation']:22s} {action['target']}"
            f"  [{action['result_status']}]"
        )


def main() -> int:
    sys.path.insert(0, str(_ROOT))
    _load_pat_from_dotenv()

    from chatbot.core.pipeline import build_pipeline
    from chatbot.strategies.base import ApprovalIntent
    from chatbot.tracing.schema import Principal
    from config.settings import settings

    branch = f"flagship/run-{uuid.uuid4().hex[:8]}"
    request = " ".join(sys.argv[1:]).strip() or _default_request(branch)
    conversation_id = f"flagship-{uuid.uuid4().hex[:8]}"

    pipeline = build_pipeline(settings, live_external_tools=True)
    principal = Principal(
        user_id="u-local",
        org_id="org-local",
        team_id="team-local",
        roles=("analyst",),
        session_id="sess-flagship",
    )

    print(f"request : {request}\n")
    turn1 = pipeline.process(
        conversation_id=conversation_id, message=request, principal=principal
    )
    print(turn1.response)
    print(f"\nturn-1 trace: {settings.traces_dir / (turn1.trace_id + '.json')}")

    answer = input("\nApprove this plan and execute it? [y/N] ").strip().lower()
    if answer not in ("y", "yes"):
        print("Not approved — nothing was executed, no write happened.")
        return 0

    turn2 = pipeline.process(
        conversation_id=conversation_id,
        message="Approved, go ahead.",
        principal=principal,
        approval_intent=ApprovalIntent.APPROVE,
    )
    print(f"\n{turn2.response}\n")
    _print_actions(settings.traces_dir, turn2.trace_id)
    print(f"branch  : {branch}")
    print(f"turn-2 trace: {settings.traces_dir / (turn2.trace_id + '.json')}")
    print("Review the pull request on GitHub — merging it is the second gate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
