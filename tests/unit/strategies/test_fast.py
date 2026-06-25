"""Unit tests for the Phase 2 fast strategy (one real LLM call, no tools)."""
from __future__ import annotations

from typing import Any

from chatbot.strategies.base import StrategyContext
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import (
    CANNED_ANSWER,
    FakeLLMClient,
    build_fast_strategy,
    make_trace_builder,
)


def _context(
    builder: TraceBuilder,
    history: tuple[dict[str, Any], ...] = (),
) -> StrategyContext:
    return StrategyContext(
        conversation_id="c-1",
        user_message="how many cm in 5 meters",
        conversation_history=history,
        attachments=(),
        user_id="u-1",
        trace=builder,
    )


def test_name_is_fast() -> None:
    assert build_fast_strategy().name == "fast"


def test_execute_returns_the_model_answer() -> None:
    result = build_fast_strategy().execute(_context(make_trace_builder()))
    assert result.response == CANNED_ANSWER


def test_execute_records_one_llm_call_into_the_trace() -> None:
    builder = make_trace_builder()
    build_fast_strategy().execute(_context(builder))

    trace = builder.finalise()
    assert len(trace.llm_calls) == 1
    call = trace.llm_calls[0]
    assert call.agent == "fast"
    assert call.model_source == "strategy:fast"
    assert call.tokens.input == 12
    assert call.tokens.output == 8


def test_execute_records_real_cost_with_pricing_version() -> None:
    builder = make_trace_builder()
    build_fast_strategy().execute(_context(builder))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.estimated_cost_usd > 0
    assert trace.cost.pricing_table_version
    assert trace.cost.total_output_tokens == 8


def test_execute_resolves_and_records_skills_into_the_trace() -> None:
    # 2b composes the three tiers and records the resolved block. The shipped
    # strategy + org fragments are present; the user tier is empty by default.
    builder = make_trace_builder()
    build_fast_strategy().execute(_context(builder))

    skills = builder.finalise().skills_resolved
    assert skills is not None
    assert [r.name for r in skills.strategy_skills] == ["direct-answer"]
    assert [r.name for r in skills.org_skills] == ["communication-standard"]
    assert skills.user_skills == ()
    assert skills.conflicts_detected == ()


def test_cost_is_priced_by_resolver_id_even_if_api_echoes_a_dated_model() -> None:
    # The API may return a dated id (claude-sonnet-4-6-20250514) that is not a
    # pricing-table key. Cost must be priced by the resolver's configured id;
    # the trace still records the API-echoed id for audit.
    fake = FakeLLMClient(model_override="claude-sonnet-4-6-20250514")
    builder = make_trace_builder()
    build_fast_strategy(fake).execute(_context(builder))

    trace = builder.finalise()
    assert trace.cost is not None
    assert trace.cost.estimated_cost_usd > 0  # priced via claude-sonnet-4-6
    assert trace.llm_calls[0].model == "claude-sonnet-4-6-20250514"  # audit fidelity


def test_execute_sends_history_as_messages_and_composed_prompt_as_system() -> None:
    fake = FakeLLMClient()
    history = ({"role": "user", "content": "how many cm in 5 meters"},)
    builder = make_trace_builder()
    build_fast_strategy(fake).execute(_context(builder, history))

    # history threads through as messages; the composed skill prompt is the system
    assert fake.calls[0]["messages"] == list(history)
    system = fake.calls[0]["system"]
    assert system  # non-empty — strategy + org skills composed
    # the recorded hash is exactly the hash of the system string sent
    assert builder.finalise().llm_calls[0].system_prompt_hash == hash_text(system)
