"""Unit tests for the Phase 3 react strategy and its ReAct tool loop.

react reasons, calls tools, observes results, and repeats until it answers or
hits a hard step cap. The cap is a real counter in code (not a prompt). User
skills are pulled on demand via the skill tool, so they are NOT injected
always-on: ``skills_resolved.user_skills`` is empty. Tool calls (and external
data access) are recorded into the trace as they fire.
"""
from __future__ import annotations

from typing import Any

from chatbot.core.registries import ToolRegistry
from chatbot.models.client import LLMToolResult, ToolUseBlock
from chatbot.strategies.base import ProgressEvent, ProgressSink, StrategyContext
from chatbot.tools.interface import AccessMode
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import (
    FakeLLMClient,
    build_react_strategy,
    make_trace_builder,
)


def _turn(
    *,
    text: str = "",
    tool_uses: tuple[ToolUseBlock, ...] = (),
    stop_reason: str = "end_turn",
) -> LLMToolResult:
    return LLMToolResult(
        text=text,
        tool_uses=tool_uses,
        model="claude-sonnet-4-6",
        input_tokens=10,
        output_tokens=5,
        stop_reason=stop_reason,
        latency_ms=1,
    )


def _context(
    builder: TraceBuilder,
    *,
    attachments: tuple[dict[str, Any], ...] = (),
    user_id: str = "u-1",
    on_progress: ProgressSink | None = None,
) -> StrategyContext:
    return StrategyContext(
        conversation_id="c-1",
        user_message="find open bugs",
        conversation_history=({"role": "user", "content": "find open bugs"},),
        attachments=attachments,
        user_id=user_id,
        trace=builder,
        on_progress=on_progress,
    )


def test_text_attachment_content_reaches_the_model() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="The log shows a timeout.")])
    strategy = build_react_strategy(client)
    builder = make_trace_builder()

    result = strategy.execute(
        _context(
            builder,
            attachments=(
                {"name": "error.log", "text": "ERROR: connection timed out"},
            ),
        )
    )

    assert result.response == "The log shows a timeout."
    # the attachment content was folded into the model's messages
    sent = client.tool_calls[0]["messages"]
    assert any("connection timed out" in str(m.get("content", "")) for m in sent)


def test_attachment_without_text_still_runs_with_a_note() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    strategy = build_react_strategy(client)
    builder = make_trace_builder()

    result = strategy.execute(
        _context(builder, attachments=({"name": "image.png"},))
    )

    # no hard refusal — the loop ran and produced an answer, with a note in-context
    assert result.response == "done"
    sent = client.tool_calls[0]["messages"]
    assert any("image.png" in str(m.get("content", "")) for m in sent)


def test_answers_in_one_call_when_no_tools_are_needed() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="42 open bugs.")])
    strategy = build_react_strategy(client)
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "42 open bugs."
    assert len(client.tool_calls) == 1
    trace = builder.finalise()
    assert len(trace.llm_calls) == 1


def test_user_skills_are_not_injected_always_on() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    strategy = build_react_strategy(client)
    builder = make_trace_builder()

    strategy.execute(_context(builder))

    trace = builder.finalise()
    assert trace.skills_resolved is not None
    assert trace.skills_resolved.user_skills == ()


def test_next_state_is_idle() -> None:
    from chatbot.core.state import ConversationState

    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    strategy = build_react_strategy(client)
    result = strategy.execute(_context(make_trace_builder()))
    assert result.next_state is ConversationState.IDLE


def test_runs_a_tool_then_answers_recording_the_tool_call_and_costs() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(
                    id="t1", name="jira_search_issues", input={"jql": "status=Open"}
                ),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="Found 2 issues."),
    ]
    client = FakeLLMClient(tool_turns=turns)
    strategy = build_react_strategy(client)
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "Found 2 issues."
    trace = builder.finalise()
    assert len(trace.llm_calls) == 2  # one to ask for the tool, one to answer
    assert len(trace.tool_calls) == 1
    tool_call = trace.tool_calls[0]
    assert tool_call.tool == "jira_search_issues"
    assert tool_call.access_mode == "read"
    assert tool_call.result_status == "success"
    assert tool_call.invoked_by_agent == "react"
    # cost accumulated across BOTH llm calls (D6)
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 20


def test_react_emits_thinking_and_tool_call_progress() -> None:
    # D14-c: the react loop streams live milestones so the UI isn't blank while
    # it reasons and calls tools — a 'thinking' per reasoning step, a 'tool_call'
    # per tool (detail = tool name).
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="jira_search_issues", input={"jql": "x"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="Found 2 issues."),
    ]
    events: list[ProgressEvent] = []
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))

    strategy.execute(_context(make_trace_builder(), on_progress=events.append))

    kinds = [e.kind for e in events]
    assert kinds == ["thinking", "tool_call", "thinking"]
    tool_call = next(e for e in events if e.kind == "tool_call")
    assert tool_call.detail == "jira_search_issues"


def test_external_data_tool_records_an_external_data_access() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="jira_search_issues", input={"jql": "x"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="done"),
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    strategy.execute(_context(builder))

    trace = builder.finalise()
    assert len(trace.external_data_access) == 1
    access = trace.external_data_access[0]
    assert access.system == "jira"
    assert access.access_mode == "read"


def test_a_tool_failure_becomes_an_observation_and_the_loop_continues() -> None:
    # jira stub returns an error for a missing jql; the loop must not raise.
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="jira_search_issues", input={}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="I could not search; the query was empty."),
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "I could not search; the query was empty."
    trace = builder.finalise()
    assert len(trace.tool_calls) == 1
    assert trace.tool_calls[0].result_status == "error"


def test_an_unknown_tool_name_becomes_an_error_observation() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="nope", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="recovered"),
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "recovered"
    trace = builder.finalise()
    assert trace.tool_calls[0].result_status == "error"
    assert "nope" in (trace.tool_calls[0].error or "")


def test_hard_step_cap_returns_a_partial_answer_and_stays_idle() -> None:
    from chatbot.core.state import ConversationState

    # the model keeps asking for a tool forever; the cap must stop it.
    forever = _turn(
        tool_uses=(
            ToolUseBlock(id="t", name="jira_search_issues", input={"jql": "x"}),
        ),
        stop_reason="tool_use",
    )
    step_limit = 3
    client = FakeLLMClient(tool_turns=[forever] * (step_limit + 5))
    strategy = build_react_strategy(client, step_limit=step_limit)
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.next_state is ConversationState.IDLE
    assert result.response  # a non-empty partial/explanatory response
    trace = builder.finalise()
    # exactly step_limit LLM calls were made — the cap is a real counter
    assert len(trace.llm_calls) == step_limit
    # cost is recorded faithfully even on a cut-short run: every call is priced
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == step_limit * 10


def test_step_cap_with_partial_text_returns_progress_plus_a_note() -> None:
    # the tool-use turns also carry reasoning text; on cap that progress is kept.
    forever = _turn(
        text="So far I found one issue.",
        tool_uses=(
            ToolUseBlock(id="t", name="jira_search_issues", input={"jql": "x"}),
        ),
        stop_reason="tool_use",
    )
    client = FakeLLMClient(tool_turns=[forever] * 5)
    strategy = build_react_strategy(client, step_limit=2)

    result = strategy.execute(_context(make_trace_builder()))

    assert "So far I found one issue." in result.response
    assert result.response != "So far I found one issue."  # a note was appended


def test_max_tokens_returns_an_honest_capacity_error_not_empty_string() -> None:
    # the model is cut off mid-tool-use; never return "" or silently drop work.
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="jira_search_issues", input={"jql": "x"}),
            ),
            stop_reason="max_tokens",
        )
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response  # must not be empty
    assert "limit" in result.response.lower()
    trace = builder.finalise()
    assert len(trace.llm_calls) == 1
    # the cut-off call is still priced
    assert trace.cost is not None
    assert trace.cost.total_input_tokens == 10


def test_batches_multiple_tool_uses_from_one_turn() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="jira_search_issues", input={"jql": "a"}),
                ToolUseBlock(id="t2", name="jira_search_issues", input={"jql": "b"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="combined both results"),
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "combined both results"
    trace = builder.finalise()
    assert len(trace.tool_calls) == 2
    # refs are unique within the request
    assert {c.ref for c in trace.tool_calls} == {"tool-1", "tool-2"}


def test_skill_tool_is_dispatched_through_the_loop_and_recorded() -> None:
    # the D10 on-demand path: the model calls the user_skills tool.
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="user_skills", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="no personal skills needed"),
    ]
    strategy = build_react_strategy(FakeLLMClient(tool_turns=turns))
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "no personal skills needed"
    trace = builder.finalise()
    skill_call = trace.tool_calls[0]
    assert skill_call.tool == "user_skills"
    assert skill_call.tool_type == "builtin"
    assert skill_call.source == "user_skills"
    assert skill_call.access_mode == "read"
    assert skill_call.result_status == "success"
    # the full observation was stored as a blob for reconstruction
    assert skill_call.result_ref is not None
    # a builtin skill read is NOT an external data access
    assert trace.external_data_access == ()


class _RaisingTool:
    """A tool whose call() raises — to prove the loop captures it, not crashes."""

    name = "boom"
    description = "always raises"
    tool_type = "builtin"
    source = "test"
    access_mode = AccessMode.READ
    input_schema = {"type": "object", "properties": {}, "required": []}

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("kaboom")


def test_a_raising_tool_is_captured_as_an_error_observation() -> None:
    registry = ToolRegistry()
    registry.register(_RaisingTool())
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="boom", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="handled the failure"),
    ]
    strategy = build_react_strategy(
        FakeLLMClient(tool_turns=turns), tool_registry=registry
    )
    builder = make_trace_builder()

    result = strategy.execute(_context(builder))

    assert result.response == "handled the failure"
    trace = builder.finalise()
    assert trace.tool_calls[0].result_status == "error"
    assert "kaboom" in (trace.tool_calls[0].error or "")
