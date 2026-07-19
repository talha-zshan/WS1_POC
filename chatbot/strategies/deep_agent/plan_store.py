"""Flat-JSON persistence for deep-agent plans (PRD §7).

One file per plan at ``<plans_dir>/<plan_id>.json``. The deep agent's lead is the
SOLE reader/writer of this store (CLAUDE.md §4: "lead owns plan store") — a plan
created and shown for confirmation on one turn is read back to resume on the next.
Like the conversation/trace stores, the directory is injected and no application
config is imported, so the store is a pure, independently testable seam.

``StoredPlan`` is the deep agent's own domain object, distinct from the trace's
:class:`~chatbot.tracing.schema.Plan` (the audit projection). It carries the
LLM-planned steps, a ``plan_hash`` over the plan's content, and a ``version``.
Lean model (D15): a proposed/refined plan is a working draft with NO stored hash
(``plan_hash == ""``); the hash is computed and stored once, at approval, as the
fingerprint of exactly what executed. ``version`` stays 1 (refinement mutates the
plan in place). The fields are defaulted so pre-4e plan files still load.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from chatbot.identifiers import validate_identifier

PlanStatus = Literal["proposed", "approved", "cancelled"]


@dataclass(frozen=True)
class StoredStep:
    """One planned unit of delegation: which agent does what, after which steps."""

    id: int
    agent: str
    task: str
    required: bool
    depends_on: tuple[int, ...]


@dataclass(frozen=True)
class StoredPlan:
    plan_id: str
    conversation_id: str
    status: PlanStatus
    summary: str
    created_at_turn: int
    approved_at_turn: int | None = None
    steps: tuple[StoredStep, ...] = ()
    # hash of the plan CONTENT (summary + steps). Lean model (D15): empty ("")
    # while the plan is a proposed/refined draft; set once, at approval, as the
    # fingerprint of what executed. Nothing compares it on resume.
    plan_hash: str = ""
    version: int = 1


class PlanStore:
    def __init__(self, plans_dir: Path) -> None:
        self._dir = plans_dir

    def _path(self, plan_id: str) -> Path:
        validate_identifier(plan_id, kind="plan_id")
        return self._dir / f"{plan_id}.json"

    def get(self, plan_id: str) -> StoredPlan | None:
        path = self._path(plan_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            return StoredPlan(
                plan_id=data["plan_id"],
                conversation_id=data["conversation_id"],
                status=data["status"],
                summary=data["summary"],
                created_at_turn=data["created_at_turn"],
                approved_at_turn=data.get("approved_at_turn"),
                steps=tuple(
                    StoredStep(
                        id=step["id"],
                        agent=step["agent"],
                        task=step["task"],
                        required=step["required"],
                        depends_on=tuple(step["depends_on"]),
                    )
                    for step in data.get("steps", ())
                ),
                plan_hash=data.get("plan_hash", ""),
                version=data.get("version", 1),
            )
        except (KeyError, TypeError) as exc:
            # the file exists but is missing/has the wrong shape: surface the path
            # so the failure is actionable rather than a bare KeyError up the stack.
            raise ValueError(f"corrupt plan file at {path}: {exc}") from exc

    def save(self, plan: StoredPlan) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path(plan.plan_id).write_text(
            json.dumps(self._serialise(plan), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def _serialise(plan: StoredPlan) -> dict[str, Any]:
        # Explicit both ways (mirrors ConversationStore): serialise and get stay
        # symmetric, so any future field change must be handled on both sides.
        return {
            "plan_id": plan.plan_id,
            "conversation_id": plan.conversation_id,
            "status": plan.status,
            "summary": plan.summary,
            "created_at_turn": plan.created_at_turn,
            "approved_at_turn": plan.approved_at_turn,
            "steps": [
                {
                    "id": step.id,
                    "agent": step.agent,
                    "task": step.task,
                    "required": step.required,
                    "depends_on": list(step.depends_on),
                }
                for step in plan.steps
            ],
            "plan_hash": plan.plan_hash,
            "version": plan.version,
        }
