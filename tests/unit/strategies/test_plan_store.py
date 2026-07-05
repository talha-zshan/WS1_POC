"""Unit tests for the lead-only PlanStore (deep agent plan persistence)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan, StoredStep


def _plan(**overrides: object) -> StoredPlan:
    kwargs: dict[str, object] = {
        "plan_id": "plan-abc",
        "conversation_id": "c-1",
        "status": "proposed",
        "summary": "build a UI and open a PR",
        "created_at_turn": 1,
    }
    kwargs.update(overrides)
    return StoredPlan(**kwargs)  # type: ignore[arg-type]


def test_get_returns_none_for_an_unknown_plan(tmp_path: Path) -> None:
    assert PlanStore(tmp_path).get("plan-missing") is None


def test_save_then_get_round_trips_the_plan(tmp_path: Path) -> None:
    store = PlanStore(tmp_path)
    plan = _plan()
    store.save(plan)
    assert store.get("plan-abc") == plan


def test_save_persists_approval_fields(tmp_path: Path) -> None:
    store = PlanStore(tmp_path)
    store.save(_plan(status="approved", approved_at_turn=2))
    loaded = store.get("plan-abc")
    assert loaded is not None
    assert loaded.status == "approved"
    assert loaded.approved_at_turn == 2


def test_stored_plan_is_frozen() -> None:
    import dataclasses

    plan = _plan()
    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.status = "approved"  # type: ignore[misc]


def test_unsafe_plan_id_is_rejected(tmp_path: Path) -> None:
    # plan_id becomes a filename; a traversal id must never escape the store dir.
    with pytest.raises(ValueError):
        PlanStore(tmp_path).get("../../etc/passwd")


def test_corrupt_plan_file_raises_a_path_bearing_value_error(tmp_path: Path) -> None:
    # A file missing required keys surfaces an actionable error (with the path),
    # not a bare KeyError from deep in the call stack.
    (tmp_path / "plan-bad.json").write_text('{"plan_id": "plan-bad"}', encoding="utf-8")
    with pytest.raises(ValueError, match="corrupt plan file"):
        PlanStore(tmp_path).get("plan-bad")


def test_save_then_get_round_trips_steps_hash_and_version(tmp_path: Path) -> None:
    # block 4e: the real lead persists the planned steps + the content hash the
    # turn-2 integrity check re-verifies.
    store = PlanStore(tmp_path)
    plan = _plan(
        steps=(
            StoredStep(id=1, agent="researcher", task="read the repo",
                       required=True, depends_on=()),
            StoredStep(id=2, agent="writer", task="write the UI",
                       required=False, depends_on=(1,)),
        ),
        plan_hash="sha256:abc123",
        version=1,
    )
    store.save(plan)
    assert store.get("plan-abc") == plan


def test_a_pre_4e_plan_file_without_steps_still_loads(tmp_path: Path) -> None:
    # forward-compat: block 4-seam wrote plans without steps/plan_hash/version;
    # they must load with the defaulted fields, not crash.
    (tmp_path / "plan-old.json").write_text(
        json.dumps(
            {
                "plan_id": "plan-old",
                "conversation_id": "c-1",
                "status": "proposed",
                "summary": "an old stub-era plan",
                "created_at_turn": 1,
                "approved_at_turn": None,
            }
        ),
        encoding="utf-8",
    )
    loaded = PlanStore(tmp_path).get("plan-old")
    assert loaded is not None
    assert loaded.steps == ()
    assert loaded.plan_hash == ""
    assert loaded.version == 1
