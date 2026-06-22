"""Unit tests for the trace schema dataclasses."""
from __future__ import annotations

import dataclasses

import pytest

from chatbot.tracing.schema import (
    HASH_ALGORITHM,
    SCHEMA_VERSION,
    WS1_VERSION,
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
