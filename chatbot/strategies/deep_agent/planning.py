"""Lead planning — prompt, parse, hash, present (block 4e, PRD §5/§7).

The lead free-plans with one LLM call: the model returns a strict JSON plan
(summary + steps assigning work to the registered agents), which is parsed and
type-checked here before ``validation/plan.py`` checks its structure. Parsing
is strict — a malformed plan raises :class:`ValueError` and the turn fails
honestly rather than executing a half-understood plan.

``plan_hash_for`` is the integrity anchor of the approve-then-execute flow
(Decision K): the hash covers the plan CONTENT (summary + steps), is stored at
proposal, and is recomputed at approval — the plan that executes is provably
the plan the human saw.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from chatbot.strategies.deep_agent.plan_store import StoredStep
from chatbot.tracing.hashing import hash_text

# The agents a plan step may be assigned to. The three specialists run
# claude-sonnet-4-6 (P4-C agent overrides); "lead" steps (external actions,
# e.g. an approved GitHub write) run on the lead's own model.
PLAN_AGENT_ROSTER = frozenset({"researcher", "writer", "reviewer", "lead"})

# Exported so the offline FakeLLMClient can recognise each lead call the same
# way it recognises the router rubric (prefix match on the system prompt). Each
# MUST stay distinct from the others and from the synthesis / lead-step openings.
PLANNING_SYSTEM_PREFIX = (
    "You are the lead agent of a deep-work team, planning work"
)
REVISE_SYSTEM_PREFIX = (
    "You are the lead agent of a deep-work team, revising a plan"
)
DISCUSS_SYSTEM_PREFIX = (
    "You are the lead agent of a deep-work team, answering a question"
)

# The team roster + strict-JSON output contract, shared verbatim by the planning
# and revision prompts so a revised plan obeys exactly the same shape rules as a
# fresh one (validate_plan / parse_plan_text are reused unchanged for both).
_TEAM_AND_JSON_CONTRACT = """\
Your team (assign each step's "agent" to exactly one of these):
- "researcher" — gathers facts via read-only tools (repositories, tickets).
- "writer" — generates code or content and verifies runnable code itself by
  executing it in an isolated sandbox; its final reply is the deliverable.
  Do not plan separate "run it" or "test it" steps — verification happens
  inside the writer's own step, and no other agent can execute code.
- "reviewer" — judges a produced artifact against its task.
- "lead" — you; reserve for steps that act on external systems (e.g. opening
  an approved issue or pull request), not for research, generation, or
  running code.

Respond with ONLY a JSON object, no prose before or after:
{
  "summary": "<one-sentence description of the whole plan>",
  "steps": [
    {
      "id": 1,
      "agent": "researcher",
      "task": "<self-contained instruction for that agent>",
      "required": true,
      "depends_on": []
    }
  ]
}

Rules:
- ids are unique positive integers; "depends_on" lists ids of earlier steps
  whose results this step needs.
- Every task must be self-contained: the agent sees ONLY its task text plus
  the results of the steps it depends on.
- Mark a step "required": false only if the plan still makes sense without it.
- Any "lead" step must have a "reviewer" step with "required": true in its
  dependency chain (directly or through earlier steps): an external action is
  never taken unreviewed.
- Plan only what the request needs — fewer, sharper steps beat many vague ones.
"""

PLANNING_SYSTEM_PROMPT = f"""\
{PLANNING_SYSTEM_PREFIX} for the user's approval. The user has made a
substantial request. Produce a plan for your team to execute AFTER the user
approves it.

{_TEAM_AND_JSON_CONTRACT}"""

REVISE_SYSTEM_PROMPT = f"""\
{REVISE_SYSTEM_PREFIX} you already proposed to the user, who has NOT approved it
yet and has asked for a change. You are given the current plan and their
requested change. Apply ONLY that change — revise the existing plan, do not
regenerate it from scratch and do not make changes the user did not ask for.
Return the FULL revised plan as JSON in the same format (all steps, not just the
changed ones); the user will review and approve the revised plan next.

{_TEAM_AND_JSON_CONTRACT}"""

DISCUSS_SYSTEM_PROMPT = f"""\
{DISCUSS_SYSTEM_PREFIX} about a plan you proposed and are waiting for them to
approve. Answer their question about the plan clearly and directly. Do NOT
change the plan and do NOT output JSON — this is a discussion, not a revision.
The plan stays exactly as proposed; afterwards the user can still approve it,
ask more, request changes, or cancel.
"""


@dataclass(frozen=True)
class ParsedPlan:
    """A type-checked plan as returned by the planning call."""

    summary: str
    steps: tuple[StoredStep, ...]


def parse_plan_text(text: str) -> ParsedPlan:
    """Parse the planning call's output into a :class:`ParsedPlan`.

    Tolerates prose or code fences around the JSON object (everything outside
    the outermost braces is ignored) but is strict about the object itself:
    wrong types or missing fields raise :class:`ValueError` with a reason.
    """
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in the planning response")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"plan is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("plan must be a JSON object")

    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("plan 'summary' must be a non-empty string")

    raw_steps = data.get("steps")
    if not isinstance(raw_steps, list):
        raise ValueError("plan 'steps' must be a list")

    return ParsedPlan(
        summary=summary.strip(),
        steps=tuple(_parse_step(step) for step in raw_steps),
    )


def _parse_step(raw: Any) -> StoredStep:
    if not isinstance(raw, dict):
        raise ValueError("each plan step must be a JSON object")
    step_id = raw.get("id")
    if not isinstance(step_id, int) or isinstance(step_id, bool):
        raise ValueError(f"step id must be an integer, got {step_id!r}")
    agent = raw.get("agent")
    if not isinstance(agent, str) or not agent:
        raise ValueError(f"step {step_id} 'agent' must be a non-empty string")
    task = raw.get("task")
    if not isinstance(task, str) or not task.strip():
        raise ValueError(f"step {step_id} 'task' must be a non-empty string")
    required = raw.get("required", True)
    if not isinstance(required, bool):
        raise ValueError(f"step {step_id} 'required' must be a boolean")
    depends_on = raw.get("depends_on", [])
    if not isinstance(depends_on, list) or any(
        not isinstance(dep, int) or isinstance(dep, bool) for dep in depends_on
    ):
        raise ValueError(f"step {step_id} 'depends_on' must be a list of ids")
    return StoredStep(
        id=step_id,
        agent=agent,
        task=task.strip(),
        required=required,
        depends_on=tuple(depends_on),
    )


def plan_hash_for(summary: str, steps: tuple[StoredStep, ...]) -> str:
    """The canonical content hash: same summary + steps == same hash."""
    canonical = json.dumps(
        {
            "summary": summary,
            "steps": [
                {
                    "id": step.id,
                    "agent": step.agent,
                    "task": step.task,
                    "required": step.required,
                    "depends_on": list(step.depends_on),
                }
                for step in steps
            ],
        },
        sort_keys=True,
    )
    return hash_text(canonical)


def present_plan(summary: str, steps: tuple[StoredStep, ...]) -> str:
    """The human-facing plan proposal the user approves (Decision K)."""
    lines = [f"Here's my plan: {summary}", ""]
    for step in steps:
        optional = "" if step.required else " (optional)"
        deps = (
            f" [after step{'s' if len(step.depends_on) > 1 else ''} "
            f"{', '.join(str(d) for d in step.depends_on)}]"
            if step.depends_on
            else ""
        )
        lines.append(f"{step.id}. [{step.agent}]{optional}{deps} {step.task}")
    lines.append("")
    lines.append("Reply to confirm and I'll proceed.")
    return "\n".join(lines)
