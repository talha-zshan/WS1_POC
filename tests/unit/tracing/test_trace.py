"""Unit tests for the TraceBuilder."""
from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from typing import Any

import pytest

from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import (
    SCHEMA_VERSION,
    WS1_VERSION,
    ActionTaken,
    AgentInvocation,
    Cost,
    Environment,
    ExecutionEvent,
    ExternalDataAccess,
    LLMCall,
    ModelBreakdown,
    Outcome,
    Plan,
    PlanRevision,
    PlanStep,
    Principal,
    ResourceLimits,
    Routing,
    SkillRef,
    SkillsResolved,
    Tokens,
    ToolCall,
    Trace,
    ValidationCheckpoint,
)
from chatbot.tracing.trace import TraceBuilder, now_iso, zero_cost


def _principal() -> Principal:
    return Principal(
        user_id="u-1",
        org_id="org-1",
        team_id="team-1",
        roles=("analyst",),
        session_id="sess-1",
    )


def _fixed_clock(values: list[str]) -> object:
    it: Iterator[str] = iter(values)

    def clock() -> str:
        return next(it)

    return clock


def _start(**overrides: object) -> TraceBuilder:
    kwargs: dict[str, object] = {
        "conversation_id": "conv-1",
        "turn_number": 1,
        "input_text": "hello there",
        "principal": _principal(),
    }
    kwargs.update(overrides)
    return TraceBuilder.start(**kwargs)  # type: ignore[arg-type]


def test_now_iso_returns_zulu_millisecond_timestamp() -> None:
    stamp = now_iso()
    assert stamp.endswith("Z")
    assert "T" in stamp


def test_start_assigns_identity_and_hashes_input() -> None:
    builder = _start()
    trace = builder.finalise()

    assert trace.schema_version == SCHEMA_VERSION
    assert trace.conversation_id == "conv-1"
    assert trace.turn_number == 1
    assert trace.request.input_text == "hello there"
    assert trace.request.input_hash == hash_text("hello there")


def test_start_generates_a_unique_trace_id_when_not_provided() -> None:
    a = _start().trace_id
    b = _start().trace_id
    assert a != b
    assert a


def test_start_accepts_an_explicit_trace_id() -> None:
    builder = _start(trace_id="trace-fixed")
    assert builder.trace_id == "trace-fixed"


def test_add_blob_returns_namespaced_ref_and_stores_content() -> None:
    builder = _start(trace_id="trace-1")

    ref = builder.add_blob("final", {"response": "echo: hi"})

    assert ref == "blobs/trace-1/final.json"
    assert builder.blobs[ref] == {"response": "echo: hi"}


def test_blobs_property_returns_a_copy_not_internal_state() -> None:
    builder = _start(trace_id="trace-1")
    builder.add_blob("final", {"response": "hi"})

    leaked = builder.blobs
    leaked["injected"] = {"oops": True}

    assert "injected" not in builder.blobs


def test_finalise_computes_duration_from_clock() -> None:
    # Arrange — start, completed_at, written_at; duration is start→completed
    clock = _fixed_clock(
        [
            "2026-06-23T10:00:00.000Z",
            "2026-06-23T10:00:00.500Z",
            "2026-06-23T10:00:09.999Z",
        ]
    )
    builder = _start(clock=clock)

    # Act
    trace = builder.finalise()

    # Assert
    assert trace.timing.started_at == "2026-06-23T10:00:00.000Z"
    assert trace.timing.completed_at == "2026-06-23T10:00:00.500Z"
    assert trace.timing.duration_ms == 500


def test_finalise_stamps_integrity_hash() -> None:
    trace = _start().finalise()

    assert trace.integrity is not None
    assert trace.integrity.hash_algorithm == "sha256"
    assert trace.integrity.trace_hash.startswith("sha256:")
    assert trace.integrity.written_at


def test_integrity_hash_excludes_the_integrity_block_itself() -> None:
    # Two traces with identical content but written at different instants
    # (different integrity.written_at) must share the same trace_hash.
    clock_a = _fixed_clock(
        ["2026-06-23T10:00:00.000Z", "2026-06-23T10:00:01.000Z", "wrote-a"]
    )
    clock_b = _fixed_clock(
        ["2026-06-23T10:00:00.000Z", "2026-06-23T10:00:01.000Z", "wrote-b"]
    )
    trace_a = _start(trace_id="t", clock=clock_a).finalise()
    trace_b = _start(trace_id="t", clock=clock_b).finalise()

    assert trace_a.integrity is not None and trace_b.integrity is not None
    assert trace_a.integrity.written_at != trace_b.integrity.written_at
    assert trace_a.integrity.trace_hash == trace_b.integrity.trace_hash


def test_finalise_detects_tampering_via_changed_content() -> None:
    trace_one = _start(input_text="alpha").finalise()
    trace_two = _start(input_text="beta").finalise()

    assert trace_one.integrity is not None and trace_two.integrity is not None
    assert trace_one.integrity.trace_hash != trace_two.integrity.trace_hash


def test_actions_taken_is_empty_without_opening_the_write_gate() -> None:
    # Decision K reframes invariant 2 as TIER-SCOPED: the deep agent under an
    # approved plan may write, but every other path stays read-only. Fast/react
    # never open the write gate, so actions_taken stays [] by construction —
    # the machine-checkable read-only proof still holds for them.
    builder = _start()
    trace = builder.finalise()
    assert trace.to_dict()["actions_taken"] == []


def test_recorded_blocks_appear_in_the_finalised_trace() -> None:
    # Arrange
    builder = _start()
    builder.set_routing(
        Routing(
            decision="echo",
            reason="spine stub routes everything to echo",
            confidence=1.0,
            method="stub",
            classifier_model=None,
            alternatives_considered=(),
            deterministic_override=None,
            low_confidence_action=None,
            is_continuation=False,
            pending_plan_id=None,
        )
    )
    builder.add_validation(
        ValidationCheckpoint(
            stage="input",
            result="pass",
            checks=("well_formed",),
            findings=(),
            halted=False,
            at="2026-06-23T10:00:00.100Z",
        )
    )
    builder.set_outcome(
        Outcome(
            status="success",
            final_output_summary="echoed input",
            final_output_ref="blobs/x/final.json",
            human_facing_response_hash=hash_text("echo: hello there"),
            error=None,
        )
    )

    # Act
    trace = builder.finalise()

    # Assert
    assert trace.routing is not None and trace.routing.decision == "echo"
    assert len(trace.validation) == 1
    assert trace.validation[0].stage == "input"
    assert trace.outcome is not None and trace.outcome.status == "success"


def test_environment_defaults_to_current_ws1_version() -> None:
    trace = _start().finalise()
    assert trace.environment.ws1_version == WS1_VERSION


def test_finalised_trace_round_trips_through_to_dict() -> None:
    trace = _start().finalise()
    d = trace.to_dict()
    assert isinstance(d, dict)
    assert d["trace_id"] == trace.trace_id
    assert d["integrity"]["trace_hash"] == trace.integrity.trace_hash  # type: ignore[union-attr]


def test_finalise_returns_a_frozen_trace_instance() -> None:
    assert isinstance(_start().finalise(), Trace)


def test_duration_is_none_when_timestamps_are_unparseable() -> None:
    # finalise must never raise; a non-ISO clock yields a null duration, not a crash
    clock = _fixed_clock(["bad-start", "bad-end", "bad-written"])
    trace = _start(clock=clock).finalise()
    assert trace.timing.duration_ms is None


def test_builder_records_every_block_into_the_finalised_trace() -> None:
    # Arrange — exercise the full deep-agent-shaped recording surface
    builder = _start(trace_id="trace-full")
    builder.set_skills_resolved(
        SkillsResolved(
            strategy_skills=(SkillRef(name="planning", version="1.0.0"),),
            org_skills=(SkillRef(name="bank-standards", version="2.1.0"),),
            user_skills=(),
            composition_order=("strategy:planning", "org:bank-standards"),
            resolved_system_prompt_hash="sha256:prompt",
            conflicts_detected=(),
        )
    )
    builder.set_plan(
        Plan(
            plan_id="plan-1",
            plan_origin="free_planned",
            workflow_id=None,
            current_plan_hash="sha256:plan",
            status="complete",
            phase="complete",
            created_at_turn=1,
            confirmed_at_turn=1,
            revisions=(
                PlanRevision(
                    version=1,
                    plan_hash="sha256:plan",
                    created_at_turn=1,
                    origin="generated",
                ),
            ),
            approved_version=1,
            steps=(
                PlanStep(
                    id=1,
                    agent="researcher",
                    task="fetch",
                    required=True,
                    depends_on=(),
                    status="complete",
                    result_ref="blobs/trace-full/step-1.json",
                ),
            ),
        )
    )
    builder.record_agent_invocation(
        AgentInvocation(
            agent="lead",
            purpose="plan_generation",
            step_id=None,
            started_at="t0",
            ended_at="t1",
            outcome="success",
            llm_call_refs=("llm-1",),
        )
    )
    builder.record_llm_call(
        LLMCall(
            ref="llm-1",
            agent="lead",
            model="claude-opus-4-8",
            model_source="strategy",
            system_prompt_hash="sha256:prompt",
            input_messages_hash="sha256:msgs",
            stop_reason="end_turn",
            tokens=Tokens(input=10, output=5),
            latency_ms=100,
            temperature=0.0,
            output_summary="planned",
            output_ref="blobs/trace-full/llm-1.json",
        )
    )
    builder.record_tool_call(
        ToolCall(
            ref="tool-1",
            tool="jira.search_issues",
            tool_type="mcp",
            source="jira",
            access_mode="read",
            input_params={"project": "FOO"},
            input_validated=True,
            schema_version="jira-1.2",
            result_status="success",
            result_summary="7 issues",
            result_ref="blobs/trace-full/tool-1.json",
            error=None,
            latency_ms=50,
            hooks_fired=("pre_tool:log",),
            invoked_by_agent="researcher",
            step_id=1,
            at="t2",
        )
    )
    builder.record_execution_event(
        ExecutionEvent(
            ref="exec-1",
            invoked_by_agent="test_runner",
            step_id=1,
            iteration=1,
            sandbox_id="sbx-1",
            sandbox_image="python-3.12-test",
            resource_limits=ResourceLimits(
                cpu="1", memory_mb=512, timeout_ms=30000, network="none"
            ),
            command="pytest",
            exit_code=0,
            outcome="completed",
            stdout_hash="sha256:out",
            stderr_hash="sha256:err",
            output_ref="blobs/trace-full/exec-1.json",
            duration_ms=120,
            access_mode="execute",
            at="t3",
        )
    )
    builder.record_external_data_access(
        ExternalDataAccess(
            system="jira",
            access_mode="read",
            scope="project:FOO",
            records_accessed=7,
            data_classification="internal",
            at="t2",
        )
    )
    builder.set_cost(
        Cost(
            total_input_tokens=10,
            total_output_tokens=5,
            estimated_cost_usd=0.001,
            pricing_table_version="2026-06",
            model_breakdown=(
                ModelBreakdown(
                    model="claude-opus-4-8", input_tokens=10, output_tokens=5
                ),
            ),
        )
    )
    builder.set_environment(
        Environment(
            codebase_ref="sha:abc",
            mcp_server_versions={"jira": "1.2"},
            model_config_version="sha256:cfg",
            skills_version="sha256:skl",
            ws1_version=WS1_VERSION,
        )
    )

    # Act
    trace = builder.finalise()

    # Assert — every recorded block is present
    assert trace.skills_resolved is not None
    assert trace.plan is not None and trace.plan.plan_id == "plan-1"
    assert len(trace.execution.agent_invocations) == 1
    assert trace.llm_calls[0].model == "claude-opus-4-8"
    assert trace.tool_calls[0].access_mode == "read"
    assert trace.execution_events[0].resource_limits.network == "none"
    assert trace.external_data_access[0].records_accessed == 7
    assert trace.cost is not None and trace.cost.estimated_cost_usd == 0.001
    assert trace.environment.codebase_ref == "sha:abc"
    # And the audit boundary holds even for a fully-populated trace
    assert trace.to_dict()["actions_taken"] == []


# --- record_llm_call_with_blob convenience method -------------------------


def _minimal_llm_kwargs() -> dict[str, Any]:
    """Keyword args for record_llm_call_with_blob, minus ref/output_ref."""
    return {
        "agent": "fast",
        "model": "claude-haiku-3",
        "model_source": "strategy",
        "system_prompt_hash": "sha256:sys",
        "input_messages_hash": "sha256:msgs",
        "stop_reason": "end_turn",
        "tokens": Tokens(input=20, output=10),
        "latency_ms": 80,
        "temperature": 0.0,
        "output_summary": "answered",
    }


def test_record_llm_call_with_blob_assigns_sequential_refs() -> None:
    builder = _start(trace_id="trace-seq")
    kw = _minimal_llm_kwargs()

    ref1 = builder.record_llm_call_with_blob(**kw)
    ref2 = builder.record_llm_call_with_blob(**kw)

    assert ref1 == "llm-1"
    assert ref2 == "llm-2"


def test_record_llm_call_with_blob_stores_blob_when_content_provided() -> None:
    builder = _start(trace_id="trace-blob")
    kw = _minimal_llm_kwargs()
    content = {"text": "full model output here"}

    ref = builder.record_llm_call_with_blob(**kw, output_content=content)

    assert ref == "llm-1"
    expected_blob_key = "blobs/trace-blob/llm-1-output.json"
    assert expected_blob_key in builder.blobs
    assert builder.blobs[expected_blob_key] == content


def test_record_llm_call_with_blob_sets_output_ref_to_none_when_no_content() -> None:
    builder = _start(trace_id="trace-none")
    kw = _minimal_llm_kwargs()

    builder.record_llm_call_with_blob(**kw, output_content=None)

    trace = builder.finalise()
    assert trace.llm_calls[0].output_ref is None
    # No blob should have been added
    assert len(builder.blobs) == 0


def test_record_llm_call_with_blob_returns_the_assigned_ref() -> None:
    builder = _start()
    kw = _minimal_llm_kwargs()

    result = builder.record_llm_call_with_blob(**kw)

    assert result == "llm-1"
    assert isinstance(result, str)


def test_record_llm_call_with_blob_appears_in_finalised_trace() -> None:
    builder = _start(trace_id="trace-final")
    kw = _minimal_llm_kwargs()
    content = {"raw": "model said hello"}

    builder.record_llm_call_with_blob(**kw, output_content=content)

    trace = builder.finalise()
    assert len(trace.llm_calls) == 1
    call = trace.llm_calls[0]
    assert call.ref == "llm-1"
    assert call.agent == "fast"
    assert call.model == "claude-haiku-3"
    assert call.model_source == "strategy"
    assert call.system_prompt_hash == "sha256:sys"
    assert call.input_messages_hash == "sha256:msgs"
    assert call.stop_reason == "end_turn"
    assert call.tokens == Tokens(input=20, output=10)
    assert call.latency_ms == 80
    assert call.temperature == 0.0
    assert call.output_summary == "answered"
    assert call.output_ref == "blobs/trace-final/llm-1-output.json"


# --- add_cost: multi-call cost accumulation (D6) -----------------------


def _cost(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    usd: float,
    version: str = "2026-06",
) -> Cost:
    return Cost(
        total_input_tokens=input_tokens,
        total_output_tokens=output_tokens,
        estimated_cost_usd=usd,
        pricing_table_version=version,
        model_breakdown=(
            ModelBreakdown(
                model=model, input_tokens=input_tokens, output_tokens=output_tokens
            ),
        ),
    )


def test_add_cost_on_empty_builder_sets_the_cost() -> None:
    builder = _start()
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 10
    assert trace.cost.total_output_tokens == 5
    assert trace.cost.estimated_cost_usd == 0.001
    assert trace.cost.model_breakdown == (
        ModelBreakdown(model="m-a", input_tokens=10, output_tokens=5),
    )


def test_add_cost_sums_totals_and_usd_across_calls() -> None:
    builder = _start()
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))
    builder.add_cost(_cost(model="m-a", input_tokens=20, output_tokens=7, usd=0.002))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 30
    assert trace.cost.total_output_tokens == 12
    assert trace.cost.estimated_cost_usd == 0.003


def test_add_cost_merges_repeated_model_into_one_breakdown_entry() -> None:
    builder = _start()
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))
    builder.add_cost(_cost(model="m-a", input_tokens=20, output_tokens=7, usd=0.002))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.model_breakdown == (
        ModelBreakdown(model="m-a", input_tokens=30, output_tokens=12),
    )


def test_add_cost_keeps_distinct_models_as_separate_entries() -> None:
    builder = _start()
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))
    builder.add_cost(_cost(model="m-b", input_tokens=4, output_tokens=2, usd=0.0005))

    trace = builder.finalise()
    assert trace.cost is not None
    # insertion order preserved: first-seen model first
    assert trace.cost.model_breakdown == (
        ModelBreakdown(model="m-a", input_tokens=10, output_tokens=5),
        ModelBreakdown(model="m-b", input_tokens=4, output_tokens=2),
    )


def test_add_cost_accumulates_on_top_of_a_zero_baseline() -> None:
    # The pipeline seeds set_cost(zero) before dispatch; add_cost must build on it.
    builder = _start()
    builder.set_cost(
        Cost(
            total_input_tokens=0,
            total_output_tokens=0,
            estimated_cost_usd=0.0,
            pricing_table_version="2026-06",
            model_breakdown=(),
        )
    )
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 10
    assert trace.cost.model_breakdown == (
        ModelBreakdown(model="m-a", input_tokens=10, output_tokens=5),
    )


def test_add_cost_chains_three_or_more_calls() -> None:
    # react/deep make many calls per request — verify (A+B)+C chains correctly.
    builder = _start()
    builder.add_cost(_cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001))
    builder.add_cost(_cost(model="m-b", input_tokens=4, output_tokens=2, usd=0.0005))
    builder.add_cost(_cost(model="m-a", input_tokens=6, output_tokens=3, usd=0.0006))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 20
    assert trace.cost.total_output_tokens == 10
    assert trace.cost.estimated_cost_usd == 0.0021
    assert trace.cost.model_breakdown == (
        ModelBreakdown(model="m-a", input_tokens=16, output_tokens=8),
        ModelBreakdown(model="m-b", input_tokens=4, output_tokens=2),
    )


def test_add_cost_adopts_the_incoming_pricing_table_version_over_a_none_baseline() -> (
    None
):
    # The zero-cost seed carries version None; the first real cost's version wins.
    builder = _start()
    builder.set_cost(zero_cost())
    builder.add_cost(
        _cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001, version="v-9")
    )

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.pricing_table_version == "v-9"


def test_add_cost_raises_on_a_genuine_pricing_table_version_mismatch() -> None:
    # Two priced costs from different tables in one request is a wiring bug.
    builder = _start()
    builder.add_cost(
        _cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001, version="v-1")
    )
    with pytest.raises(ValueError, match="pricing_table_version mismatch"):
        builder.add_cost(
            _cost(
                model="m-a", input_tokens=1, output_tokens=1, usd=0.0001, version="v-2"
            )
        )


def test_add_cost_returns_a_distinct_cost_object_not_an_input() -> None:
    builder = _start()
    first = _cost(model="m-a", input_tokens=10, output_tokens=5, usd=0.001)
    second = _cost(model="m-a", input_tokens=20, output_tokens=7, usd=0.002)
    builder.add_cost(first)
    builder.add_cost(second)

    trace = builder.finalise()
    # the accumulated cost is a fresh object, never an input held by reference
    assert trace.cost is not first
    assert trace.cost is not second


# --- record_tool_call write-guard (TRACE_SCHEMA invariant / D4(1)) -------


def _tool_call(access_mode: str) -> ToolCall:
    return ToolCall(
        ref="tool-1",
        tool="x",
        tool_type="builtin",
        source="local",
        access_mode=access_mode,
        input_params={},
        input_validated=True,
        schema_version=None,
        result_status="success",
        result_summary="ok",
        result_ref=None,
        error=None,
        latency_ms=1,
        hooks_fired=(),
        invoked_by_agent="react",
        step_id=None,
        at="t1",
    )


def test_record_tool_call_rejects_write_access_mode() -> None:
    builder = _start()
    with pytest.raises(ValueError, match="write"):
        builder.record_tool_call(_tool_call("write"))


def test_record_tool_call_does_not_record_a_rejected_write_call() -> None:
    builder = _start()
    with pytest.raises(ValueError):
        builder.record_tool_call(_tool_call("write"))
    trace = builder.finalise()
    assert trace.tool_calls == ()


def test_record_tool_call_rejects_write_case_insensitively() -> None:
    # the guard is the sole enforcement point — casing must not slip through
    builder = _start()
    for mode in ("WRITE", "Write"):
        with pytest.raises(ValueError, match="write"):
            builder.record_tool_call(_tool_call(mode))


def test_record_tool_call_accepts_read_access_mode() -> None:
    builder = _start()
    builder.record_tool_call(_tool_call("read"))
    trace = builder.finalise()
    assert len(trace.tool_calls) == 1
    assert trace.tool_calls[0].access_mode == "read"


def test_record_tool_call_accepts_execute_and_generate_access_modes() -> None:
    # read/execute/generate are all valid; only write is forbidden
    builder = _start()
    builder.record_tool_call(_tool_call("execute"))
    builder.record_tool_call(_tool_call("generate"))
    trace = builder.finalise()
    assert [c.access_mode for c in trace.tool_calls] == ["execute", "generate"]


def _external_access(access_mode: str) -> ExternalDataAccess:
    return ExternalDataAccess(
        system="jira",
        access_mode=access_mode,
        scope="project:FOO",
        records_accessed=1,
        data_classification="internal",
        at="t1",
    )


def test_record_external_data_access_rejects_write() -> None:
    builder = _start()
    with pytest.raises(ValueError, match="write"):
        builder.record_external_data_access(_external_access("write"))


def test_record_external_data_access_accepts_read() -> None:
    builder = _start()
    builder.record_external_data_access(_external_access("read"))
    trace = builder.finalise()
    assert len(trace.external_data_access) == 1


# --- Decision K: the gated external-write path ----------------------------
#
# The write-guards above (closed-gate rejection) remain valid as the
# tier-scoped read-only proof for fast/react. These cover the OTHER side: once
# the deep agent's lead opens the gate after a human approves a plan, writes are
# permitted and populate actions_taken.


def test_write_gate_is_closed_by_default() -> None:
    assert _start().write_gate_open is False


def test_open_write_gate_flips_the_flag() -> None:
    builder = _start()
    builder.open_write_gate()
    assert builder.write_gate_open is True


def test_open_write_gate_allows_a_write_tool_call() -> None:
    builder = _start()
    builder.open_write_gate()
    builder.record_tool_call(_tool_call("write"))
    trace = builder.finalise()
    assert trace.tool_calls[0].access_mode == "write"


def test_open_write_gate_allows_write_external_data_access() -> None:
    builder = _start()
    builder.open_write_gate()
    builder.record_external_data_access(_external_access("write"))
    trace = builder.finalise()
    assert trace.external_data_access[0].access_mode == "write"


def _action(**overrides: object) -> ActionTaken:
    kwargs: dict[str, object] = {
        "system": "github",
        "operation": "create_pull_request",
        "target": "owner/repo#42",
        "result_status": "success",
        "result_ref": None,
        "error": None,
        "invoked_by_agent": "lead",
        "step_id": 3,
        "at": "2026-06-29T10:00:00.000Z",
        "reversible": True,
    }
    kwargs.update(overrides)
    return ActionTaken(**kwargs)  # type: ignore[arg-type]


def test_record_action_is_rejected_when_the_gate_is_closed() -> None:
    # An action is the canonical external write — gated identically to a
    # write-mode tool_call. This is what keeps actions_taken == [] by
    # construction for every non-approved path.
    builder = _start()
    with pytest.raises(ValueError, match="gate"):
        builder.record_action(_action())


def test_record_action_does_not_record_a_rejected_action() -> None:
    builder = _start()
    with pytest.raises(ValueError):
        builder.record_action(_action())
    trace = builder.finalise()
    assert trace.to_dict()["actions_taken"] == []


def test_record_action_records_when_the_gate_is_open() -> None:
    builder = _start()
    builder.open_write_gate()
    builder.record_action(_action())
    trace = builder.finalise()
    d = trace.to_dict()
    assert len(d["actions_taken"]) == 1
    assert d["actions_taken"][0]["operation"] == "create_pull_request"
    assert d["actions_taken"][0]["access_mode"] == "write"


def test_record_action_rejects_a_non_write_access_mode() -> None:
    # actions_taken records writes to real systems; a non-write access_mode is
    # a category error even with the gate open.
    builder = _start()
    builder.open_write_gate()
    with pytest.raises(ValueError, match="write"):
        builder.record_action(_action(access_mode="read"))


# --- execution_event guards (TRACE_SCHEMA invariant 4) --------------------


def _execution_event(
    *, access_mode: str = "execute", network: str = "none"
) -> ExecutionEvent:
    return ExecutionEvent(
        ref="exec-1",
        invoked_by_agent="code_runner",
        step_id=1,
        iteration=1,
        sandbox_id="sbx-1",
        sandbox_image="python-3.12-test",
        resource_limits=ResourceLimits(
            cpu="1", memory_mb=512, timeout_ms=30000, network=network
        ),
        command="pytest",
        exit_code=0,
        outcome="completed",
        stdout_hash=None,
        stderr_hash=None,
        output_ref=None,
        duration_ms=10,
        access_mode=access_mode,
        at="t1",
    )


def test_record_execution_event_rejects_non_execute_access_mode() -> None:
    builder = _start()
    with pytest.raises(ValueError, match="execute"):
        builder.record_execution_event(_execution_event(access_mode="write"))


def test_record_execution_event_rejects_a_networked_event() -> None:
    builder = _start()
    with pytest.raises(ValueError, match="network"):
        builder.record_execution_event(_execution_event(network="bridge"))


def test_record_execution_event_accepts_execute_with_no_network() -> None:
    builder = _start()
    builder.record_execution_event(_execution_event())
    trace = builder.finalise()
    assert len(trace.execution_events) == 1
    assert trace.execution_events[0].access_mode == "execute"


# --- builder-owned ref counters -------------------------------------------


def test_next_tool_ref_allocates_sequential_unique_refs() -> None:
    builder = _start()
    assert builder.next_tool_ref() == "tool-1"
    assert builder.next_tool_ref() == "tool-2"
    assert builder.next_tool_ref() == "tool-3"


def test_next_exec_ref_allocates_sequential_unique_refs() -> None:
    builder = _start()
    assert builder.next_exec_ref() == "exec-1"
    assert builder.next_exec_ref() == "exec-2"


def test_tool_and_exec_ref_counters_are_independent() -> None:
    builder = _start()
    assert builder.next_tool_ref() == "tool-1"
    assert builder.next_exec_ref() == "exec-1"
    assert builder.next_tool_ref() == "tool-2"


# --- validate_cross_refs (non-raising) ------------------------------------


def _invocation(**overrides: object) -> AgentInvocation:
    kwargs: dict[str, object] = {
        "agent": "researcher",
        "purpose": "step_execution",
        "step_id": 1,
        "started_at": "t0",
        "ended_at": "t1",
        "outcome": "success",
    }
    kwargs.update(overrides)
    return AgentInvocation(**kwargs)  # type: ignore[arg-type]


def test_validate_cross_refs_returns_empty_when_all_refs_resolve() -> None:
    builder = _start(trace_id="trace-xref")
    ref = builder.record_llm_call_with_blob(**_minimal_llm_kwargs())
    tool_ref = builder.next_tool_ref()
    # thread the allocated ref into the ToolCall — the cross-ref must resolve
    # because the refs are actually wired together, not because both default to
    # "tool-1" (python-reviewer MEDIUM).
    builder.record_tool_call(dataclasses.replace(_tool_call("read"), ref=tool_ref))
    builder.record_agent_invocation(
        _invocation(llm_call_refs=(ref,), tool_call_refs=(tool_ref,))
    )

    assert builder.validate_cross_refs() == ()


def test_validate_cross_refs_flags_a_dangling_llm_ref() -> None:
    builder = _start()
    builder.record_agent_invocation(_invocation(llm_call_refs=("llm-99",)))

    problems = builder.validate_cross_refs()
    assert len(problems) == 1
    assert "llm-99" in problems[0]


def test_validate_cross_refs_flags_dangling_tool_and_exec_refs() -> None:
    builder = _start()
    builder.record_agent_invocation(
        _invocation(tool_call_refs=("tool-7",), execution_event_refs=("exec-7",))
    )

    problems = builder.validate_cross_refs()
    joined = " ".join(problems)
    assert "tool-7" in joined
    assert "exec-7" in joined


def test_validate_cross_refs_never_raises_and_does_not_block_finalise() -> None:
    # Cross-ref checking is advisory: invariant 1 (a trace is always produced,
    # even on failure) means a dangling ref must be surfaced, not raised.
    builder = _start()
    builder.record_agent_invocation(_invocation(llm_call_refs=("llm-missing",)))

    problems = builder.validate_cross_refs()  # must not raise
    assert problems  # non-empty findings
    trace = builder.finalise()  # finalise still succeeds
    assert trace.integrity is not None


def test_validate_cross_refs_flags_a_dangling_action_tool_call_ref() -> None:
    # An action's link to the tool_call that performed it (Decision K) must
    # resolve like any other cross-ref; the loop builds it correct-by-
    # construction but a future direct-record path could dangle it.
    builder = _start()
    builder.open_write_gate()
    builder.record_action(_action(tool_call_ref="tool-99"))

    problems = builder.validate_cross_refs()
    assert len(problems) == 1
    assert "tool-99" in problems[0]


def test_validate_cross_refs_accepts_a_linked_or_toolless_action() -> None:
    builder = _start()
    builder.open_write_gate()
    tool_ref = builder.next_tool_ref()
    builder.record_tool_call(dataclasses.replace(_tool_call("write"), ref=tool_ref))
    builder.record_action(_action(tool_call_ref=tool_ref))
    # tool_call_ref=None (the lead writing without a tool intermediary) is legal
    builder.record_action(_action(tool_call_ref=None))

    assert builder.validate_cross_refs() == ()
