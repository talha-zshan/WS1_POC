"""Unit tests for lead planning helpers (block 4e): parse, hash, present.

The planning call's output is untrusted LLM text: ``parse_plan_text`` is the
strict boundary that either yields a type-checked ``ParsedPlan`` or raises a
reasoned ``ValueError`` (the lead fails the turn honestly — never executes a
half-understood plan). ``plan_hash_for`` anchors Decision K's integrity check:
same content, same hash; any content change, a different hash.
"""
from __future__ import annotations

import pytest

from chatbot.strategies.deep_agent.plan_store import StoredStep
from chatbot.strategies.deep_agent.planning import (
    parse_plan_text,
    plan_hash_for,
    present_plan,
)

_VALID = """
{
  "summary": "Build and review a dashboard",
  "steps": [
    {"id": 1, "agent": "researcher", "task": "Read the repo", "required": true,
     "depends_on": []},
    {"id": 2, "agent": "writer", "task": "Generate the UI", "required": true,
     "depends_on": [1]},
    {"id": 3, "agent": "reviewer", "task": "Review the UI", "required": false,
     "depends_on": [2]}
  ]
}
"""


def test_parse_plan_text_parses_a_valid_plan() -> None:
    plan = parse_plan_text(_VALID)
    assert plan.summary == "Build and review a dashboard"
    assert len(plan.steps) == 3
    assert plan.steps[1] == StoredStep(
        id=2, agent="writer", task="Generate the UI", required=True, depends_on=(1,)
    )
    assert plan.steps[2].required is False


def test_parse_plan_text_tolerates_prose_and_code_fences() -> None:
    wrapped = f"Here is the plan:\n```json\n{_VALID}\n```\nLet me know!"
    assert parse_plan_text(wrapped).summary == "Build and review a dashboard"


def test_parse_plan_text_defaults_required_and_depends_on() -> None:
    plan = parse_plan_text(
        '{"summary": "s", "steps": [{"id": 1, "agent": "researcher", "task": "t"}]}'
    )
    assert plan.steps[0].required is True
    assert plan.steps[0].depends_on == ()


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("no json here at all", "no JSON object"),
        ("{not valid json}", "not valid JSON"),
        ('{"summary": "", "steps": []}', "summary"),
        ('{"summary": "s", "steps": "nope"}', "steps"),
        ('{"summary": "s", "steps": [[1]]}', "step must be a JSON object"),
        ('{"summary": "s", "steps": [{"id": "one", "agent": "a", "task": "t"}]}',
         "id must be an integer"),
        ('{"summary": "s", "steps": [{"id": true, "agent": "a", "task": "t"}]}',
         "id must be an integer"),
        ('{"summary": "s", "steps": [{"id": 1, "agent": "", "task": "t"}]}',
         "agent"),
        ('{"summary": "s", "steps": [{"id": 1, "agent": "a", "task": "  "}]}',
         "task"),
        ('{"summary": "s", "steps": [{"id": 1, "agent": "a", "task": "t",'
         ' "required": "yes"}]}', "required"),
        ('{"summary": "s", "steps": [{"id": 1, "agent": "a", "task": "t",'
         ' "depends_on": [true]}]}', "depends_on"),
    ],
)
def test_parse_plan_text_rejects_malformed_plans(text: str, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        parse_plan_text(text)


def test_plan_hash_is_stable_and_content_sensitive() -> None:
    steps = parse_plan_text(_VALID).steps
    first = plan_hash_for("Build and review a dashboard", steps)
    again = plan_hash_for("Build and review a dashboard", steps)
    assert first == again
    # any content change — summary or a step's task — changes the hash
    assert plan_hash_for("Different summary", steps) != first
    tampered = (
        steps[0],
        StoredStep(id=2, agent="writer", task="rm -rf", required=True,
                   depends_on=(1,)),
        steps[2],
    )
    assert plan_hash_for("Build and review a dashboard", tampered) != first


def test_planning_prompt_advertises_the_writers_sandbox() -> None:
    # K.1 revision: the planner must know the writer verifies runnable code in
    # the sandbox itself — otherwise it plans "run it" steps onto agents that
    # cannot execute (the exact misplan the first live flagship run hit).
    from chatbot.strategies.deep_agent.planning import PLANNING_SYSTEM_PROMPT

    start = PLANNING_SYSTEM_PROMPT.index('- "writer"')
    end = PLANNING_SYSTEM_PROMPT.index('- "reviewer"')
    writer_entry = PLANNING_SYSTEM_PROMPT[start:end]
    assert "sandbox" in writer_entry
    assert "no other agent can execute" in writer_entry


def test_present_plan_lists_steps_and_asks_for_confirmation() -> None:
    plan = parse_plan_text(_VALID)
    text = present_plan(plan.summary, plan.steps)
    assert "Build and review a dashboard" in text
    assert "1. [researcher] Read the repo" in text
    assert "[after step 1]" in text
    assert "(optional)" in text  # step 3 is not required
    assert "Reply to confirm" in text
