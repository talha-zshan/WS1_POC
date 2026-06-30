"""Flat-JSON persistence for deep-agent plans (PRD §7).

One file per plan at ``<plans_dir>/<plan_id>.json``. The deep agent's lead is the
SOLE reader/writer of this store (CLAUDE.md §4: "lead owns plan store") — a plan
created and shown for confirmation on one turn is read back to resume on the next.
Like the conversation/trace stores, the directory is injected and no application
config is imported, so the store is a pure, independently testable seam.

``StoredPlan`` is the deep agent's own domain object, distinct from the trace's
:class:`~chatbot.tracing.schema.Plan` (the audit projection). Block 4-seam keeps
it minimal — identity, status, and the turns that bracket proposal/approval; the
real lead (block 4e) extends it with steps, revisions, and the plan hash.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from chatbot.identifiers import validate_identifier

PlanStatus = Literal["proposed", "approved"]


@dataclass(frozen=True)
class StoredPlan:
    plan_id: str
    conversation_id: str
    status: PlanStatus
    summary: str
    created_at_turn: int
    approved_at_turn: int | None = None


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
        }
