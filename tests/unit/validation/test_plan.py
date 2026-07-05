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
