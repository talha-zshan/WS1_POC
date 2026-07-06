"""Plan validation — the checkpoint before a plan is stored or shown (PRD §13).

The deep agent's lead free-plans with an LLM, and LLM output is untrusted at a
system boundary: before the plan is persisted, presented for approval, or ever
executed, its STRUCTURE is validated in code — non-empty, every step assigned
to a registered agent, unique ids, dependencies that reference real steps, and
an acyclic dependency graph. Content (whether the steps are any good) is the
human approver's judgment; structure is ours.

Steps are read through the :class:`PlanStepLike` protocol so this module stays
independent of the deep agent's own plan types (same seam style as the other
validators: a pure function returning a tracing ``ValidationCheckpoint``).
"""
from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Protocol

from chatbot.tracing.schema import ValidationCheckpoint

_CHECKS = (
    "plan_non_empty",
    "all_steps_reference_registered_agent",
    "unique_step_ids",
    "valid_dependencies",
    "no_cycles",
    "lead_steps_review_gated",
)


class PlanStepLike(Protocol):
    """The minimal step surface validation needs (id, agent, deps, required)."""

    @property
    def id(self) -> int: ...

    @property
    def agent(self) -> str: ...

    @property
    def depends_on(self) -> tuple[int, ...]: ...

    @property
    def required(self) -> bool: ...


def validate_plan(
    *,
    steps: Sequence[PlanStepLike],
    registered_agents: Collection[str],
    at: str,
    action_agent: str = "lead",
    review_agent: str = "reviewer",
) -> ValidationCheckpoint:
    """Validate a plan's structure; ``halted=True`` means do not store or run it."""
    findings: list[str] = []

    if not steps:
        findings.append("plan is empty: no steps to execute")

    seen_ids: set[int] = set()
    for step in steps:
        if step.id in seen_ids:
            findings.append(f"duplicate step id {step.id}")
        seen_ids.add(step.id)
        if step.agent not in registered_agents:
            findings.append(
                f"step {step.id} references unregistered agent {step.agent!r}"
            )

    all_ids = {step.id for step in steps}
    for step in steps:
        for dep in step.depends_on:
            if dep == step.id:
                findings.append(f"step {step.id} depends on itself")
            elif dep not in all_ids:
                findings.append(
                    f"step {step.id} depends on missing step {dep}"
                )

    if _has_cycle(steps):
        findings.append("dependency cycle detected among plan steps")

    findings.extend(
        _review_gate_findings(
            steps, action_agent=action_agent, review_agent=review_agent
        )
    )

    passed = not findings
    return ValidationCheckpoint(
        stage="plan",
        result="pass" if passed else "fail",
        checks=_CHECKS,
        findings=tuple(findings),
        halted=not passed,
        at=at,
    )


def _review_gate_findings(
    steps: Sequence[PlanStepLike], *, action_agent: str, review_agent: str
) -> list[str]:
    """Findings for action-agent steps not gated by a required review step.

    A step assigned to the action agent (the lead) is the external-action
    seam — under an approved plan it runs with the write tools and an open
    gate. Structurally requiring a REQUIRED review step somewhere in its
    dependency chain means execution can never reach an external write
    without a review having completed first (an optional review is no gate:
    its failure would not stop the run).
    """
    by_id = {step.id: step for step in steps}
    findings: list[str] = []
    for step in steps:
        if step.agent != action_agent:
            continue
        if not _review_gated(step, by_id, review_agent):
            findings.append(
                f"step {step.id} ({action_agent!r}) must depend, directly or "
                f"transitively, on a required {review_agent!r} step — "
                "external actions are review-gated"
            )
    return findings


def _review_gated(
    step: PlanStepLike,
    by_id: dict[int, PlanStepLike],
    review_agent: str,
) -> bool:
    """Whether a required review step appears in ``step``'s dependency chain.

    Missing deps are skipped (reported separately) and a visited set makes
    the walk cycle-safe — a cyclic plan is also reported separately and must
    not hang this check.
    """
    seen: set[int] = set()
    frontier = list(step.depends_on)
    while frontier:
        dep_id = frontier.pop()
        if dep_id in seen or dep_id not in by_id:
            continue
        seen.add(dep_id)
        dep = by_id[dep_id]
        if dep.agent == review_agent and dep.required:
            return True
        frontier.extend(dep.depends_on)
    return False


def _has_cycle(steps: Sequence[PlanStepLike]) -> bool:
    """Detect a dependency cycle (iterative colouring; missing deps ignored —
    they are reported separately and must not mask or crash this check)."""
    graph = {step.id: step.depends_on for step in steps}
    white, grey, black = 0, 1, 2  # unvisited / on the current path / done
    colour = dict.fromkeys(graph, white)

    for root in graph:
        if colour[root] != white:
            continue
        stack: list[tuple[int, int]] = [(root, 0)]
        colour[root] = grey
        while stack:
            node, index = stack[-1]
            deps = [d for d in graph[node] if d in graph and d != node]
            if index < len(deps):
                stack[-1] = (node, index + 1)
                dep = deps[index]
                if colour[dep] == grey:
                    return True
                if colour[dep] == white:
                    colour[dep] = grey
                    stack.append((dep, 0))
            else:
                colour[node] = black
                stack.pop()
    return False
