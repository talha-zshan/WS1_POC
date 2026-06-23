"""Unit tests for the Phase 2 fast strategy (one real LLM call, no tools)."""
from __future__ import annotations

from typing import Any

from chatbot.strategies.base import StrategyContext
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


def test_execute_does_not_resolve_skills_in_milestone_2a() -> None:
    # 2a sends no system prompt; skills land in 2b.
    builder = make_trace_builder()
    build_fast_strategy().execute(_context(builder))
    assert builder.finalise().skills_resolved is None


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


def test_execute_sends_the_conversation_history_as_messages() -> None:
    fake = FakeLLMClient()
    history = ({"role": "user", "content": "how many cm in 5 meters"},)
    build_fast_strategy(fake).execute(_context(make_trace_builder(), history))

    assert fake.calls[0]["messages"] == list(history)
    assert fake.calls[0]["system"] is None
