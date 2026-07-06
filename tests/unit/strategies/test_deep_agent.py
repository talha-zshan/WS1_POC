"""Unit tests for the REAL deep-agent lead (block 4e).

Turn 1: one planning LLM call (opus via ``strategy:deep_agent``), parse +
validate in code, persist with a content hash, pause (AWAITING_INPUT). Turn 2:
continuation IS approval (K.1) — hash-verify, open the write gate (Decision K),
delegate steps to the block-4d specialists in dependency order, synthesise.
Failure is honest: bad plans store nothing; a failed required step stops
execution and reports; integrity/lost/duplicate resumes degrade to IDLE
without executing anything.

Everything runs offline on ``FakeLLMClient``: the planning call is recognised
by its system prefix (returns ``DEFAULT_PLAN_JSON`` unless text is scripted),
specialists consume scripted ``tool_turns``, synthesis gets the canned answer.
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from chatbot.core.state import ConversationState
from chatbot.models.client import LLMToolResult, ToolUseBlock
from chatbot.strategies.base import (
    PROGRESS_DONE,
    PROGRESS_PLAN_APPROVED,
    PROGRESS_PLAN_PROPOSED,
    PROGRESS_STEP_FINISHED,
    PROGRESS_STEP_STARTED,
    PROGRESS_SYNTHESISING,
    ProgressEvent,
    ProgressSink,
    StrategyContext,
)
from chatbot.strategies.deep_agent.plan_store import PlanStore
from chatbot.strategies.deep_agent.strategy import DeepAgentStrategy
from chatbot.tools.interface import AccessMode
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import ExecutionEvent, ResourceLimits
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import (
    CANNED_ANSWER,
    FakeLLMClient,
    build_deep_agent_strategy,
    make_trace_builder,
)


def _plan_json(*steps: dict[str, Any], summary: str = "Do the work") -> str:
    return json.dumps({"summary": summary, "steps": list(steps)})


_ONE_STEP = _plan_json(
    {"id": 1, "agent": "researcher", "task": "Find the facts", "required": True,
     "depends_on": []}
)
_TWO_STEPS = _plan_json(
    {"id": 1, "agent": "researcher", "task": "Find the facts", "required": True,
     "depends_on": []},
    {"id": 2, "agent": "writer", "task": "Write it up", "required": True,
     "depends_on": [1]},
)


def _context(
    *,
    pending_plan_id: str | None = None,
    trace: TraceBuilder | None = None,
    on_progress: ProgressSink | None = None,
) -> StrategyContext:
    user_turn = {"role": "user", "content": "build me a dashboard UI"}
    return StrategyContext(
        conversation_id="c-1",
        user_message="build me a dashboard UI",
        conversation_history=(user_turn,),
        attachments=(),
        user_id="u-1",
        trace=trace or make_trace_builder(),
        pending_plan_id=pending_plan_id,
        on_progress=on_progress,
    )


def _text_turn(text: str) -> LLMToolResult:
    return LLMToolResult(
        text=text,
        tool_uses=(),
        model="claude-sonnet-4-6",
        input_tokens=10,
        output_tokens=5,
        stop_reason="end_turn",
        latency_ms=1,
    )


def _tool_turn() -> LLMToolResult:
    return LLMToolResult(
        text="looking...",
        tool_uses=(ToolUseBlock(id="tu-1", name="user_skills", input={}),),
        model="claude-sonnet-4-6",
        input_tokens=10,
        output_tokens=5,
        stop_reason="tool_use",
        latency_ms=1,
    )


def _propose(
    plans_dir: Path, plan_text: str
) -> tuple[DeepAgentStrategy, str, TraceBuilder]:
    """Run turn 1 with a scripted plan; return (strategy, plan_id, builder)."""
    strategy = build_deep_agent_strategy(
        plans_dir, FakeLLMClient(text=plan_text)
    )
    builder = make_trace_builder()
    result = strategy.execute(_context(trace=builder))
    assert result.pending_plan_id is not None
    return strategy, result.pending_plan_id, builder


def _resume_strategy(
    plans_dir: Path, client: FakeLLMClient, **kwargs: Any
) -> DeepAgentStrategy:
    """A fresh lead over the same plan store, with a turn-2 fake client."""
    return build_deep_agent_strategy(plans_dir, client, **kwargs)


def test_strategy_name_is_deep_agent(tmp_path: Path) -> None:
    assert build_deep_agent_strategy(tmp_path / "plans").name == "deep_agent"


# --- turn 1: plan + pause ----------------------------------------------------


def test_turn_one_plans_with_one_llm_call_and_pauses(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    strategy = build_deep_agent_strategy(
        plans_dir, FakeLLMClient(text=_TWO_STEPS)
    )
    builder = make_trace_builder()

    result = strategy.execute(_context(trace=builder))

    assert result.next_state is ConversationState.AWAITING_INPUT
    assert result.pending_plan_id is not None
    # the plan is shown for approval, step by step
    assert "1. [researcher]" in result.response
    assert "Reply to confirm" in result.response
    # persisted with steps + content hash for the turn-2 integrity check
    stored = PlanStore(plans_dir).get(result.pending_plan_id)
    assert stored is not None
    assert stored.status == "proposed"
    assert len(stored.steps) == 2
    assert stored.plan_hash != ""
    # ONE lead LLM call, recorded with its invocation; the gate stays closed
    assert builder.write_gate_open is False
    trace = builder.finalise()
    assert len(trace.llm_calls) == 1
    assert trace.llm_calls[0].agent == "lead"
    assert trace.llm_calls[0].model_source == "strategy:deep_agent"
    invocations = trace.execution.agent_invocations
    assert [inv.purpose for inv in invocations] == ["plan_generation"]
    assert invocations[0].llm_call_refs == (trace.llm_calls[0].ref,)
    # the trace plan block is populated: proposed, awaiting confirmation
    assert trace.plan is not None
    assert trace.plan.status == "proposed"
    assert trace.plan.phase == "awaiting_confirmation"
    assert trace.plan.approved_version is None
    assert [s.status for s in trace.plan.steps] == ["pending", "pending"]
    # the structural validation checkpoint passed and is recorded
    plan_checks = [v for v in trace.validation if v.stage == "plan"]
    assert plan_checks and plan_checks[0].result == "pass"
    assert trace.actions_taken == ()


def test_deep_path_composes_always_on_tiers_and_records_skills_resolved(
    tmp_path: Path,
) -> None:
    # D10: strategy + org tiers are code-injected into EVERY deep prompt —
    # the lead's calls AND the specialists' — and recorded in skills_resolved.
    plans_dir = tmp_path / "plans"
    client1 = FakeLLMClient(text=_ONE_STEP)
    strategy = build_deep_agent_strategy(plans_dir, client1)
    builder = make_trace_builder()

    result = strategy.execute(_context(trace=builder))

    # the org guardrail fragment reached the lead's planning prompt
    planning_system = client1.calls[0]["system"]
    assert "credentials" in planning_system  # communication-standard.md text
    assert "multi-agent team" in planning_system  # deep-work.md strategy tier
    trace = builder.finalise()
    assert trace.skills_resolved is not None
    resolved_names = {s.name for s in trace.skills_resolved.org_skills}
    assert "communication-standard" in resolved_names
    strategy_names = {s.name for s in trace.skills_resolved.strategy_skills}
    assert "deep-work" in strategy_names
    assert trace.skills_resolved.user_skills == ()  # on-demand, never composed

    # turn 2: the specialist's system prompt carries the same tiers
    client2 = FakeLLMClient(tool_turns=[_text_turn("done")])
    resumed = _resume_strategy(plans_dir, client2)
    assert result.pending_plan_id is not None
    resumed.execute(_context(pending_plan_id=result.pending_plan_id))
    specialist_system = client2.tool_calls[0]["system"]
    assert "credentials" in specialist_system
    assert specialist_system.startswith("You are the researcher")


def test_turn_one_with_unparseable_plan_fails_honestly(tmp_path: Path) -> None:
    strategy = build_deep_agent_strategy(
        tmp_path / "plans", FakeLLMClient(text="I would rather chat!")
    )
    builder = make_trace_builder()

    result = strategy.execute(_context(trace=builder))

    assert result.next_state is ConversationState.IDLE
    assert result.pending_plan_id is None
    assert "couldn't produce a workable plan" in result.response
    # nothing was stored
    assert not (tmp_path / "plans").exists()
    trace = builder.finalise()
    plan_checks = [v for v in trace.validation if v.stage == "plan"]
    assert plan_checks and plan_checks[0].halted is True


def test_turn_one_with_an_invalid_plan_fails_honestly(tmp_path: Path) -> None:
    bad = _plan_json(
        {"id": 1, "agent": "marketing_guru", "task": "vibes", "required": True,
         "depends_on": []}
    )
    strategy = build_deep_agent_strategy(
        tmp_path / "plans", FakeLLMClient(text=bad)
    )
    builder = make_trace_builder()

    result = strategy.execute(_context(trace=builder))

    assert result.next_state is ConversationState.IDLE
    assert not (tmp_path / "plans").exists()
    trace = builder.finalise()
    plan_checks = [v for v in trace.validation if v.stage == "plan"]
    assert plan_checks[0].halted is True
    assert any("marketing_guru" in f for f in plan_checks[0].findings)


# --- turn 2: approve + execute + synthesise ----------------------------------


def test_continuation_approves_executes_and_synthesises(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)

    # turn 2: researcher completes (one text turn), writer completes, then the
    # lead synthesises via complete() (canned answer).
    client = FakeLLMClient(
        tool_turns=[_text_turn("facts found"), _text_turn("UI written")]
    )
    strategy = _resume_strategy(plans_dir, client)
    builder = make_trace_builder()

    result = strategy.execute(_context(pending_plan_id=plan_id, trace=builder))

    assert result.next_state is ConversationState.IDLE
    assert result.pending_plan_id is None
    assert result.response == CANNED_ANSWER  # the synthesis call's answer
    # approval was persisted; the write gate opened post-approval (Decision K)
    stored = PlanStore(plans_dir).get(plan_id)
    assert stored is not None and stored.status == "approved"
    assert builder.write_gate_open is True
    trace = builder.finalise()
    # llm calls: researcher + writer (specialists) + synthesis (lead)
    assert [c.agent for c in trace.llm_calls] == ["researcher", "writer", "lead"]
    invocations = trace.execution.agent_invocations
    assert [(inv.agent, inv.purpose) for inv in invocations] == [
        ("researcher", "step_execution"),
        ("writer", "step_execution"),
        ("lead", "synthesis"),
    ]
    assert invocations[0].step_id == 1
    assert invocations[1].step_id == 2
    # trace plan: complete, hash-approved version 1, per-step results blobbed
    assert trace.plan is not None
    assert trace.plan.status == "complete"
    assert trace.plan.phase == "complete"
    assert trace.plan.approved_version == 1
    assert [s.status for s in trace.plan.steps] == ["complete", "complete"]
    assert all(s.result_ref for s in trace.plan.steps)
    # no write tools are wired in 4e: gate open, nothing written
    assert trace.actions_taken == ()
    # the lead's pre-finalise ref audit ran clean
    audits = [v for v in trace.validation if v.stage == "cross_refs"]
    assert audits and audits[-1].result == "pass"
    # the action audit ran and honestly says nothing was written: an auditor
    # can tell "checked, no writes" from "never checked" (trace-builder review)
    action_checks = [v for v in trace.validation if v.stage == "action"]
    assert len(action_checks) == 1
    assert action_checks[0].result == "not_applicable"
    assert action_checks[0].halted is False


def test_turn_one_emits_a_plan_proposed_progress_event(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    events: list[ProgressEvent] = []
    strategy = build_deep_agent_strategy(plans_dir, FakeLLMClient(text=_ONE_STEP))

    strategy.execute(_context(on_progress=events.append))

    assert [e.kind for e in events] == [PROGRESS_PLAN_PROPOSED]
    assert events[0].detail  # carries the plan summary


def test_continuation_emits_the_full_milestone_sequence(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)
    events: list[ProgressEvent] = []
    client = FakeLLMClient(
        tool_turns=[_text_turn("facts found"), _text_turn("UI written")]
    )
    strategy = _resume_strategy(plans_dir, client)

    strategy.execute(
        _context(pending_plan_id=plan_id, on_progress=events.append)
    )

    assert [e.kind for e in events] == [
        PROGRESS_PLAN_APPROVED,
        PROGRESS_STEP_STARTED,
        PROGRESS_STEP_FINISHED,
        PROGRESS_STEP_STARTED,
        PROGRESS_STEP_FINISHED,
        PROGRESS_SYNTHESISING,
        PROGRESS_DONE,
    ]
    # the step events carry which specialist ran which plan step
    started = [e for e in events if e.kind == PROGRESS_STEP_STARTED]
    assert [(e.step_id, e.agent) for e in started] == [(1, "researcher"), (2, "writer")]
    assert events[-1].detail == "complete"


def test_a_raising_progress_callback_never_breaks_the_run(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)
    client = FakeLLMClient(
        tool_turns=[_text_turn("facts found"), _text_turn("UI written")]
    )
    strategy = _resume_strategy(plans_dir, client)

    def _boom(_event: ProgressEvent) -> None:
        raise RuntimeError("sink exploded")

    # the run must complete normally despite every milestone callback raising.
    result = strategy.execute(
        _context(pending_plan_id=plan_id, on_progress=_boom)
    )
    assert result.response == CANNED_ANSWER
    assert result.next_state is ConversationState.IDLE


def test_dependent_step_receives_the_result_of_its_dependency(
    tmp_path: Path,
) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)

    client = FakeLLMClient(
        tool_turns=[_text_turn("THE-FACTS-42"), _text_turn("done")]
    )
    strategy = _resume_strategy(plans_dir, client)

    strategy.execute(_context(pending_plan_id=plan_id))

    # the writer's task message carries the researcher's result forward
    writer_call = client.tool_calls[1]
    task_text = writer_call["messages"][0]["content"]
    assert "Write it up" in task_text
    assert "Result of step 1" in task_text
    assert "THE-FACTS-42" in task_text


class _FakeSandbox:
    """A fake ExecutionTool: what the writer self-verifies its code with."""

    name = "run_code"
    description = "runs code in a sandbox"
    tool_type = "builtin"
    source = "sandbox"
    access_mode = AccessMode.EXECUTE
    input_schema = {
        "type": "object",
        "properties": {"command": {"type": "string"}},
        "required": ["command"],
    }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        return {"stdout": "ran ok", "stderr": "", "exit_code": 0}

    def describe_execution(
        self,
        *,
        params: dict[str, Any],
        result: dict[str, Any],
        at: str,
        ref: str,
        output_ref: str | None,
        invoked_by_agent: str,
        step_id: int | None,
        iteration: int,
        call_raised: bool,
    ) -> ExecutionEvent:
        return ExecutionEvent(
            ref=ref,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            iteration=iteration,
            sandbox_id="sbx-test",
            sandbox_image="test-image",
            resource_limits=ResourceLimits(
                cpu="1", memory_mb=512, timeout_ms=30000, network="none"
            ),
            command=str(params.get("command", "")),
            exit_code=0,
            outcome="completed",
            stdout_hash=hash_text("ran ok"),
            stderr_hash=hash_text(""),
            output_ref=output_ref,
            duration_ms=5,
            access_mode="execute",
            at=at,
        )


def test_writer_step_self_verifies_in_the_sandbox(tmp_path: Path) -> None:
    # K.1 revision: the writer carries the strategy's execution tools and can
    # run its code before delivering — the run lands as an ExecutionEvent
    # attributed to the writer's plan step, grouped under its invocation.
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)

    run_code = LLMToolResult(
        text="verifying...",
        tool_uses=(
            ToolUseBlock(id="tu-1", name="run_code", input={"command": "python x"}),
        ),
        model="claude-sonnet-4-6",
        input_tokens=10,
        output_tokens=5,
        stop_reason="tool_use",
        latency_ms=1,
    )
    client = FakeLLMClient(
        tool_turns=[
            _text_turn("facts found"),  # researcher (step 1)
            run_code,  # writer (step 2) runs its code first...
            _text_turn("```python file=app.py\nprint('hi')\n```"),  # ...then delivers
        ]
    )
    strategy = _resume_strategy(
        plans_dir, client, execution_tools=(_FakeSandbox(),)
    )
    builder = make_trace_builder()

    result = strategy.execute(_context(pending_plan_id=plan_id, trace=builder))

    assert result.next_state is ConversationState.IDLE
    trace = builder.finalise()
    events = trace.execution_events
    assert len(events) == 1
    assert events[0].invoked_by_agent == "writer"
    assert events[0].step_id == 2
    writer_invocation = next(
        inv for inv in trace.execution.agent_invocations if inv.agent == "writer"
    )
    assert writer_invocation.execution_event_refs == (events[0].ref,)
    # execute is not write: the sandbox run records no ActionTaken
    assert trace.actions_taken == ()


def test_a_failed_required_step_stops_execution_and_reports(
    tmp_path: Path,
) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _TWO_STEPS)

    # the researcher burns its single step on a tool call -> outcome
    # "step_limit" -> required step fails; the writer must never run and
    # synthesis is skipped.
    client = FakeLLMClient(tool_turns=[_tool_turn()])
    strategy = _resume_strategy(plans_dir, client, specialist_step_limit=1)
    builder = make_trace_builder()

    result = strategy.execute(_context(pending_plan_id=plan_id, trace=builder))

    assert result.next_state is ConversationState.IDLE
    assert "step 1 (researcher) failed" in result.response
    assert "not run" in result.response
    trace = builder.finalise()
    assert trace.plan is not None
    assert trace.plan.status == "failed"
    assert trace.plan.phase == "failed"
    assert [s.status for s in trace.plan.steps] == ["failed", "not_run"]
    # specialist invocation says step_limit; no synthesis invocation exists
    purposes = [inv.purpose for inv in trace.execution.agent_invocations]
    assert purposes == ["step_execution"]
    assert trace.execution.agent_invocations[0].outcome == "step_limit"


def test_continuation_with_a_missing_plan_fails_gracefully_to_idle(
    tmp_path: Path,
) -> None:
    strategy = build_deep_agent_strategy(tmp_path / "plans")
    result = strategy.execute(_context(pending_plan_id="plan-gone"))
    assert result.next_state is ConversationState.IDLE
    assert result.pending_plan_id is None


def test_continuation_with_a_tampered_plan_never_executes(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _ONE_STEP)
    # tamper with the stored plan content after the human saw it
    store = PlanStore(plans_dir)
    stored = store.get(plan_id)
    assert stored is not None
    store.save(replace(stored, summary="do something else entirely"))

    client = FakeLLMClient()
    strategy = _resume_strategy(plans_dir, client)
    builder = make_trace_builder()

    result = strategy.execute(_context(pending_plan_id=plan_id, trace=builder))

    assert result.next_state is ConversationState.IDLE
    assert "no longer matches" in result.response
    # the gate never opened and no specialist ran
    assert builder.write_gate_open is False
    assert client.tool_calls == []
    trace = builder.finalise()
    plan_checks = [v for v in trace.validation if v.stage == "plan"]
    assert plan_checks and plan_checks[0].halted is True


def test_an_already_approved_plan_is_not_reexecuted(tmp_path: Path) -> None:
    plans_dir = tmp_path / "plans"
    _, plan_id, _ = _propose(plans_dir, _ONE_STEP)
    store = PlanStore(plans_dir)
    stored = store.get(plan_id)
    assert stored is not None
    store.save(replace(stored, status="approved", approved_at_turn=2))

    client = FakeLLMClient()
    strategy = _resume_strategy(plans_dir, client)
    builder = make_trace_builder()

    result = strategy.execute(_context(pending_plan_id=plan_id, trace=builder))

    # a crash after approval must not lead to a double execution of writes
    assert result.next_state is ConversationState.IDLE
    assert "already handled" in result.response
    assert builder.write_gate_open is False
    assert client.tool_calls == []
