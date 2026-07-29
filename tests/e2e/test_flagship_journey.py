"""Flagship gating e2e (D12) — the LIVE deep-agent journey, end to end.

This is the Phase 4 acceptance run: a real two-turn deep-agent conversation
through the production ``build_pipeline(live_external_tools=True)`` wiring —
real opus lead, real sonnet specialists, WS1's own GitHub MCP server, the real
Docker sandbox — that reads THIS repo, generates a small script, sandbox-checks
it, and opens a REAL pull request on a NEW branch of talha-zshan/WS1_POC.
The human merging (or closing) that PR is the second gate on top of the
plan-approval gate (Decision K + D12).

OPT-IN ONLY: ``WS1_RUN_FLAGSHIP_E2E=1`` (plus Docker and a PAT). Each run costs
real API money and leaves a real branch + PR behind, so having Docker and a
``.env`` — which every dev machine here does — must NOT be enough to trigger it.
Run it deliberately::

    WS1_RUN_FLAGSHIP_E2E=1 uv run pytest tests/e2e/test_flagship_journey.py

then merge or close the PR it opens.

POC secret posture (Decision K: secret management waived): the PAT may live in
the repo's ``.env``; ``_load_pat_from_dotenv`` lifts it into the process env for
``build_github_mcp_client`` without ever printing it.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

import pytest

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState
from chatbot.strategies.base import ApprovalIntent
from chatbot.tools.github_mcp import GITHUB_PAT_ENV
from chatbot.tracing.schema import Principal

pytestmark = pytest.mark.integration

_ROOT = Path(__file__).resolve().parent.parent.parent
_TARGET_OWNER = "talha-zshan"
_TARGET_REPO = "WS1_POC"
# The three writes the D12 journey must land, in execution order.
_JOURNEY_WRITES = ("create_branch", "push_files", "create_pull_request")


def _load_pat_from_dotenv() -> None:
    """Lift the PAT from .env into the env if absent — never printed/logged."""
    if os.environ.get(GITHUB_PAT_ENV):
        return
    from dotenv import dotenv_values

    value = dotenv_values(_ROOT / ".env").get(GITHUB_PAT_ENV)
    if value:
        os.environ[GITHUB_PAT_ENV] = value


# This run costs real API money and leaves a real branch + PR behind, so it
# needs an EXPLICIT opt-in — not merely a machine that happens to have Docker and
# a .env, which is every dev machine here. Without this, a plain `pytest` opens a
# pull request as a side effect (it did, five times, on 2026-07-29).
_OPT_IN_ENV = "WS1_RUN_FLAGSHIP_E2E"


def _ready() -> bool:
    if os.environ.get(_OPT_IN_ENV) != "1":
        return False
    _load_pat_from_dotenv()
    if not os.environ.get(GITHUB_PAT_ENV):
        return False
    try:
        import docker

        return bool(docker.from_env(timeout=3).ping())
    except Exception:
        return False


requires_live_stack = pytest.mark.skipif(
    not _ready(),
    reason=(
        f"opt-in only: set {_OPT_IN_ENV}=1 (plus Docker and a PAT). "
        "This run opens a REAL pull request and spends real API money."
    ),
)


def _read_trace(traces_dir: Path, trace_id: str) -> dict[str, Any]:
    trace: dict[str, Any] = json.loads((traces_dir / f"{trace_id}.json").read_text())
    return trace


@requires_live_stack
def test_flagship_journey_opens_a_real_pr_on_a_new_branch(
    tmp_path: Path, principal: Principal
) -> None:
    # Arrange — the PRODUCTION pipeline wiring, live tools on, data in tmp.
    from chatbot.core.pipeline import build_pipeline
    from config.settings import settings

    live_settings = settings.model_copy(
        update={
            "conversations_dir": tmp_path / "conversations",
            "plans_dir": tmp_path / "plans",
            "traces_dir": tmp_path / "traces",
            "blobs_dir": tmp_path / "traces" / "blobs",
            "user_skills_dir": tmp_path / "user_skills",
        }
    )
    pipeline = build_pipeline(live_settings, live_external_tools=True)

    branch = f"flagship/e2e-{uuid.uuid4().hex[:8]}"
    conversation_id = f"flagship-{uuid.uuid4().hex[:8]}"
    request = (
        f"Please take this on as a full piece of work: read the README.md of "
        f"the GitHub repo {_TARGET_OWNER}/{_TARGET_REPO} to understand what "
        f"the project is, then write one small self-contained Python script, "
        f"demos/flagship_hello.py, that prints a short two-line summary of "
        f"the project, consistent with what the research found. Check that "
        f"the script actually runs in the sandbox. Then create a new branch "
        f"named {branch} in {_TARGET_OWNER}/{_TARGET_REPO} and open a pull "
        f"request from {branch} into main containing exactly that one new "
        f"file. Never push to main directly."
    )

    # Act — turn 1: the lead plans and pauses for approval.
    turn1 = pipeline.process(
        conversation_id=conversation_id, message=request, principal=principal
    )

    # Assert — turn 1 proposed a plan, paused, and wrote NOTHING anywhere.
    trace1 = _read_trace(live_settings.traces_dir, turn1.trace_id)
    assert trace1["routing"]["decision"] == "deep", trace1["routing"]
    assert trace1["plan"] is not None
    assert trace1["plan"]["status"] == "proposed"
    assert trace1["plan"]["current_plan_hash"].startswith("sha256:")
    assert trace1["actions_taken"] == []  # the non-approved path stays read-only
    assert trace1["execution_events"] == []
    conversation = ConversationStore(live_settings.conversations_dir).get(
        conversation_id
    )
    assert conversation is not None
    assert conversation.state is ConversationState.AWAITING_INPUT

    # Act — turn 2: the human approves explicitly (D15). Approval is a
    # structured intent, not the message text — only APPROVE opens the gate.
    turn2 = pipeline.process(
        conversation_id=conversation_id,
        message="Approved, go ahead.",
        principal=principal,
        approval_intent=ApprovalIntent.APPROVE,
    )

    # Assert — the journey landed: plan executed, sandbox ran, PR opened.
    trace2 = _read_trace(live_settings.traces_dir, turn2.trace_id)
    assert trace2["outcome"]["status"] == "success", trace2["outcome"]

    plan = trace2["plan"]
    assert plan is not None
    assert plan["status"] == "complete", plan
    assert plan["approved_version"] == 1
    assert plan["current_plan_hash"] == plan["revisions"][0]["plan_hash"]

    # Specialists ran and every invocation carries its own LLM refs (P4-B).
    invocations = trace2["execution"]["agent_invocations"]
    assert invocations
    assert all(inv["llm_call_refs"] for inv in invocations)

    # The sandbox really ran, under invariant 4, attributed to a plan step.
    events = trace2["execution_events"]
    assert events, "the journey must sandbox-check the generated script"
    for event in events:
        assert event["access_mode"] == "execute"
        assert event["resource_limits"]["network"] == "none"
        assert event["step_id"] is not None

    # The gated writes all landed and are fully linked (Decision K). An action
    # is recorded only for a SUCCESSFUL write, so ordering by first occurrence
    # is the journey's shape even if the model needed a repeated call.
    actions = trace2["actions_taken"]
    operations = [a["operation"] for a in actions]
    first_seen = [op for i, op in enumerate(operations) if op not in operations[:i]]
    assert first_seen == list(_JOURNEY_WRITES), actions
    tool_refs = {c["ref"] for c in trace2["tool_calls"]}
    for action in actions:
        assert action["system"] == "github"
        assert action["result_status"] == "success", action
        assert action["access_mode"] == "write"
        assert action["tool_call_ref"] in tool_refs
        assert action["step_id"] is not None
    branch_writes = [a for a in actions if a["operation"] != "create_pull_request"]
    assert all(a["target"].endswith(f"@{branch}") for a in branch_writes)
    pr_actions = [a for a in actions if a["operation"] == "create_pull_request"]
    assert pr_actions[0]["target"] == f"{_TARGET_OWNER}/{_TARGET_REPO}:{branch}->main"

    # Both post-execution audit checkpoints passed on the way out.
    validations = {v["stage"]: v for v in trace2["validation"]}
    assert validations["cross_refs"]["result"] == "pass"
    assert validations["action"]["result"] == "pass"

    # The conversation is complete and unblocked for the next request.
    conversation = ConversationStore(live_settings.conversations_dir).get(
        conversation_id
    )
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE

    # Surface the artifact for the human gate (visible with pytest -s).
    print(f"\nFlagship PR opened from branch: {branch}")
    print(f"turn-2 trace: {live_settings.traces_dir / (turn2.trace_id + '.json')}")
