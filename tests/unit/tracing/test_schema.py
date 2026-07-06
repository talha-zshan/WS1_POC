"""Unit tests for the trace schema dataclasses."""
from __future__ import annotations

import dataclasses

import pytest

from chatbot.tracing.schema import (
    HASH_ALGORITHM,
    SCHEMA_VERSION,
    WS1_VERSION,
    ActionTaken,
    AgentInvocation,
    Environment,
    Execution,
    Outcome,
    Principal,
    Request,
    Timing,
    Trace,
)


def _minimal_trace() -> Trace:
    return Trace(
        schema_version=SCHEMA_VERSION,
        trace_id="trace-1",
        parent_trace_id=None,
        conversation_id="conv-1",
        turn_number=1,
        timing=Timing(started_at="t0", completed_at="t1", duration_ms=5),
        principal=Principal(
            user_id="u-1",
            org_id="org-1",
            team_id="team-1",
            roles=("analyst",),
            session_id="sess-1",
        ),
        request=Request(
            input_text="hi",
            input_hash="sha256:abc",
            attachments=(),
            channel="api",
        ),
        routing=None,
        skills_resolved=None,
        validation=(),
        plan=None,
        execution=Execution(agent_invocations=()),
        llm_calls=(),
        tool_calls=(),
        execution_events=(),
        external_data_access=(),
        actions_taken=(),
        outcome=Outcome(
            status="success",
            final_output_summary="ok",
            final_output_ref=None,
            human_facing_response_hash="sha256:def",
            error=None,
        ),
        cost=None,
        environment=Environment(
            codebase_ref=None,
            mcp_server_versions={},
            model_config_version=None,
            skills_version=None,
            ws1_version=WS1_VERSION,
        ),
        integrity=None,
    )


def test_schema_constants_have_expected_values() -> None:
    assert SCHEMA_VERSION == "1.0.0"
    assert WS1_VERSION == "0.1.0"
    assert HASH_ALGORITHM == "sha256"


def test_trace_is_frozen() -> None:
    trace = _minimal_trace()
    with pytest.raises(dataclasses.FrozenInstanceError):
        trace.trace_id = "mutated"  # type: ignore[misc]


def test_to_dict_emits_all_top_level_blocks_in_schema_order() -> None:
    # Arrange
    trace = _minimal_trace()

    # Act
    d = trace.to_dict()

    # Assert — order matters for a readable audit index
    expected_keys = [
        "schema_version",
        "trace_id",
        "parent_trace_id",
        "conversation_id",
        "turn_number",
        "timing",
        "principal",
        "request",
        "routing",
        "skills_resolved",
        "validation",
        "plan",
        "execution",
        "llm_calls",
        "tool_calls",
        "execution_events",
        "external_data_access",
        "actions_taken",
        "outcome",
        "cost",
        "environment",
        "integrity",
    ]
    assert list(d.keys()) == expected_keys


def test_to_dict_keeps_explicit_nulls_rather_than_omitting() -> None:
    # Invariant 7: no field omitted to mean "didn't happen"
    d = _minimal_trace().to_dict()
    assert d["routing"] is None
    assert d["plan"] is None
    assert d["cost"] is None


def test_actions_taken_defaults_to_empty() -> None:
    assert _minimal_trace().to_dict()["actions_taken"] == []


def test_nested_dataclasses_serialise_to_plain_dicts() -> None:
    d = _minimal_trace().to_dict()
    assert d["principal"]["user_id"] == "u-1"
    assert d["principal"]["roles"] == ["analyst"]
    assert d["timing"]["duration_ms"] == 5


# --- P4-B: AgentInvocation.llm_call_refs (plural) ------------------------


def test_agent_invocation_llm_call_refs_defaults_to_empty_tuple() -> None:
    # P4-B: a tool-capable specialist makes multiple LLM calls per invocation,
    # so the singular llm_call_ref became a plural llm_call_refs tuple.
    inv = AgentInvocation(
        agent="lead",
        purpose="plan_generation",
        step_id=None,
        started_at="t0",
        ended_at="t1",
        outcome="success",
    )
    assert inv.llm_call_refs == ()
    assert inv.tool_call_refs == ()
    assert inv.execution_event_refs == ()


def test_agent_invocation_holds_multiple_llm_call_refs() -> None:
    inv = AgentInvocation(
        agent="researcher",
        purpose="step_execution",
        step_id=1,
        started_at="t0",
        ended_at="t1",
        outcome="success",
        llm_call_refs=("llm-2", "llm-3", "llm-4"),
        tool_call_refs=("tool-1",),
    )
    assert inv.llm_call_refs == ("llm-2", "llm-3", "llm-4")


def test_agent_invocation_in_trace_serialises_llm_call_refs_as_a_list() -> None:
    inv = AgentInvocation(
        agent="lead",
        purpose="synthesis",
        step_id=None,
        started_at="t0",
        ended_at="t1",
        outcome="success",
        llm_call_refs=("llm-1", "llm-2"),
    )
    trace = dataclasses.replace(
        _minimal_trace(), execution=Execution(agent_invocations=(inv,))
    )
    d = trace.to_dict()
    assert d["execution"]["agent_invocations"][0]["llm_call_refs"] == ["llm-1", "llm-2"]


# --- Decision K: ActionTaken (external writes populate actions_taken) ----


def _action(**overrides: object) -> ActionTaken:
    kwargs: dict[str, object] = {
        "system": "github",
        "operation": "create_pull_request",
        "target": "owner/repo#42",
        "result_status": "success",
        "result_ref": "blobs/trace-1/action-1.json",
        "error": None,
        "invoked_by_agent": "lead",
        "step_id": 3,
        "at": "2026-06-29T10:00:00.000Z",
        "reversible": True,
    }
    kwargs.update(overrides)
    return ActionTaken(**kwargs)  # type: ignore[arg-type]


def test_action_taken_defaults_access_mode_to_write() -> None:
    # actions_taken records writes to real systems (Decision K); an action is a
    # write by definition, so access_mode defaults to "write".
    assert _action().access_mode == "write"


def test_action_taken_tool_call_ref_defaults_to_none_and_is_settable() -> None:
    # The write may be performed via a tool (link to its tool_calls[] entry) or
    # directly by the lead (None).
    assert _action().tool_call_ref is None
    assert _action(tool_call_ref="tool-3").tool_call_ref == "tool-3"


def test_action_taken_is_frozen() -> None:
    action = _action()
    with pytest.raises(dataclasses.FrozenInstanceError):
        action.target = "mutated"  # type: ignore[misc]


def test_action_taken_serialises_to_a_plain_dict() -> None:
    d = dataclasses.asdict(_action())
    assert d["system"] == "github"
    assert d["operation"] == "create_pull_request"
    assert d["access_mode"] == "write"
    assert d["reversible"] is True


def test_trace_actions_taken_holds_action_records() -> None:
    trace = dataclasses.replace(_minimal_trace(), actions_taken=(_action(),))
    d = trace.to_dict()
    assert len(d["actions_taken"]) == 1
    assert d["actions_taken"][0]["operation"] == "create_pull_request"
