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
)


class PlanStepLike(Protocol):
    """The minimal step surface validation needs (id, agent, dependencies)."""

    @property
    def id(self) -> int: ...

    @property
    def agent(self) -> str: ...

    @property
    def depends_on(self) -> tuple[int, ...]: ...


def validate_plan(
    *,
    steps: Sequence[PlanStepLike],
    registered_agents: Collection[str],
    at: str,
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

    passed = not findings
    return ValidationCheckpoint(
        stage="plan",
        result="pass" if passed else "fail",
        checks=_CHECKS,
        findings=tuple(findings),
        halted=not passed,
        at=at,
    )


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
