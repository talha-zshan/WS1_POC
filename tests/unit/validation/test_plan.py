"""Unit tests for plan validation (block 4e, PRD §13).

The lead validates every LLM-generated plan BEFORE persisting or presenting it:
non-empty, every step assigned to a registered agent, unique step ids, and a
dependency graph that references real steps and has no cycles. A failed
checkpoint halts the deep turn (the plan is never stored), and the checkpoint
lands in the trace's validation block either way.
"""
from __future__ import annotations

from dataclasses import dataclass

from chatbot.validation.plan import validate_plan

_AT = "2026-07-05T00:00:00.000Z"


@dataclass(frozen=True)
class _Step:
    id: int
    agent: str
    depends_on: tuple[int, ...] = ()
    required: bool = True


_ROSTER = frozenset({"researcher", "writer", "reviewer", "lead"})


def _check(steps: tuple[_Step, ...]) -> tuple[bool, tuple[str, ...]]:
    checkpoint = validate_plan(steps=steps, registered_agents=_ROSTER, at=_AT)
    return checkpoint.halted, checkpoint.findings


def test_a_wellformed_plan_passes() -> None:
    checkpoint = validate_plan(
        steps=(
            _Step(1, "researcher"),
            _Step(2, "writer", depends_on=(1,)),
            _Step(3, "reviewer", depends_on=(2,)),
        ),
        registered_agents=_ROSTER,
        at=_AT,
    )
    assert checkpoint.stage == "plan"
    assert checkpoint.result == "pass"
    assert checkpoint.halted is False
    assert checkpoint.findings == ()
    assert checkpoint.at == _AT


def test_an_empty_plan_halts() -> None:
    halted, findings = _check(())
    assert halted is True
    assert any("empty" in f for f in findings)


def test_an_unregistered_agent_halts() -> None:
    halted, findings = _check((_Step(1, "marketing_guru"),))
    assert halted is True
    assert any("marketing_guru" in f for f in findings)


def test_duplicate_step_ids_halt() -> None:
    halted, findings = _check((_Step(1, "researcher"), _Step(1, "writer")))
    assert halted is True
    assert any("duplicate" in f for f in findings)


def test_a_dependency_on_a_missing_step_halts() -> None:
    halted, findings = _check((_Step(1, "researcher", depends_on=(99,)),))
    assert halted is True
    assert any("99" in f for f in findings)


def test_a_self_dependency_halts() -> None:
    halted, findings = _check((_Step(1, "researcher", depends_on=(1,)),))
    assert halted is True


def test_dependencies_may_reference_steps_listed_later() -> None:
    # list order is not execution order; only the graph matters
    halted, findings = _check(
        (_Step(1, "writer", depends_on=(2,)), _Step(2, "researcher"))
    )
    assert halted is False
    assert findings == ()


def test_a_dependency_cycle_halts() -> None:
    halted, findings = _check(
        (
            _Step(1, "researcher", depends_on=(3,)),
            _Step(2, "writer", depends_on=(1,)),
            _Step(3, "reviewer", depends_on=(2,)),
        )
    )
    assert halted is True
    assert any("cycle" in f for f in findings)


def test_all_findings_are_reported_together() -> None:
    # one validation pass reports every problem, not just the first
    halted, findings = _check(
        (_Step(1, "ghost"), _Step(1, "writer", depends_on=(42,)))
    )
    assert halted is True
    assert len(findings) >= 3  # unknown agent + duplicate id + missing dep


# --- flagship guard (b): lead steps are review-gated ------------------------
# A "lead" step is the external-action seam (it carries the write tools under
# an open gate), so no plan may reach one without a REQUIRED reviewer step
# somewhere in its dependency chain.


def test_a_lead_step_with_a_direct_required_reviewer_dep_passes() -> None:
    halted, findings = _check(
        (
            _Step(1, "writer"),
            _Step(2, "reviewer", depends_on=(1,)),
            _Step(3, "lead", depends_on=(2,)),
        )
    )
    assert halted is False
    assert findings == ()


def test_a_lead_step_with_a_transitive_required_reviewer_dep_passes() -> None:
    # reviewer gates an earlier lead step; the later lead step inherits it
    # through the chain lead(4) -> lead(3) -> reviewer(2).
    halted, findings = _check(
        (
            _Step(1, "writer"),
            _Step(2, "reviewer", depends_on=(1,)),
            _Step(3, "lead", depends_on=(2,)),
            _Step(4, "lead", depends_on=(3,)),
        )
    )
    assert halted is False
    assert findings == ()


def test_a_lead_step_with_no_reviewer_anywhere_halts() -> None:
    halted, findings = _check(
        (_Step(1, "writer"), _Step(2, "lead", depends_on=(1,)))
    )
    assert halted is True
    assert any("review" in f for f in findings)


def test_a_reviewer_on_a_parallel_branch_does_not_gate_the_lead_step() -> None:
    # a reviewer exists but the lead step's own chain never passes through it
    halted, findings = _check(
        (
            _Step(1, "writer"),
            _Step(2, "reviewer", depends_on=(1,)),
            _Step(3, "lead", depends_on=(1,)),
        )
    )
    assert halted is True
    assert any("review" in f for f in findings)


def test_an_optional_reviewer_does_not_gate_the_lead_step() -> None:
    # required=False review can fail without stopping the run, so it is no gate
    halted, findings = _check(
        (
            _Step(1, "writer"),
            _Step(2, "reviewer", depends_on=(1,), required=False),
            _Step(3, "lead", depends_on=(2,)),
        )
    )
    assert halted is True
    assert any("review" in f for f in findings)


def test_a_plan_without_lead_steps_needs_no_reviewer() -> None:
    halted, findings = _check(
        (_Step(1, "researcher"), _Step(2, "writer", depends_on=(1,)))
    )
    assert halted is False
    assert findings == ()


def test_review_gate_walk_survives_a_dependency_cycle() -> None:
    # the cycle itself is a separate finding; the gate walk must not hang
    halted, findings = _check(
        (
            _Step(1, "lead", depends_on=(2,)),
            _Step(2, "writer", depends_on=(1,)),
        )
    )
    assert halted is True
    assert any("cycle" in f for f in findings)
    assert any("review" in f for f in findings)
