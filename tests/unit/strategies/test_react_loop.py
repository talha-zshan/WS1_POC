"""Unit tests for the reusable ReAct loop seam (block 4-loop).

These exercise ``run_react_loop`` directly (not through the react strategy) to
pin the contract the deep agent's specialists rely on:

* it returns a :class:`LoopResult` carrying the final text, an outcome string,
  and the trace refs it produced (so the lead can assemble an
  ``AgentInvocation`` correct-by-construction);
* tool/execution refs are allocated by the *builder*, not a loop-local counter,
  so refs never collide when several specialists run against one trace;
* ``step_id`` is threaded into every recorded ToolCall / ExecutionEvent;
* a tool that runs code in the sandbox (an ``ExecutionTool``) is recorded as an
  ``ExecutionEvent``, never a ToolCall.
"""
from __future__ import annotations

from typing import Any

from chatbot.models.client import LLMToolResult, ToolUseBlock
from chatbot.models.pricing import Pricing
from chatbot.strategies.react.loop import LoopResult, run_react_loop
from chatbot.tools.interface import AccessMode, ExecutionTool
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import (
    ActionTaken,
    ExecutionEvent,
    ExternalDataAccess,
    ResourceLimits,
)
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import FakeLLMClient, make_trace_builder

_MODEL = "claude-sonnet-4-6"


def _turn(
    *,
    text: str = "",
    tool_uses: tuple[ToolUseBlock, ...] = (),
    stop_reason: str = "end_turn",
) -> LLMToolResult:
    return LLMToolResult(
        text=text,
        tool_uses=tool_uses,
        model=_MODEL,
        input_tokens=10,
        output_tokens=5,
        stop_reason=stop_reason,
        latency_ms=1,
    )


def _run(
    client: FakeLLMClient,
    builder: TraceBuilder,
    tools: tuple[Any, ...] = (),
    *,
    step_limit: int = 10,
    step_id: int | None = None,
) -> LoopResult:
    return run_react_loop(
        llm=client,
        model_id=_MODEL,
        model_source="config",
        pricing=Pricing.from_file(),
        system_prompt="sys",
        system_prompt_hash="hash",
        messages=[{"role": "user", "content": "go"}],
        tools=tools,
        builder=builder,
        agent="react",
        step_limit=step_limit,
        step_id=step_id,
    )


class _DataTool:
    """A minimal read tool; calls return a fixed observation."""

    name = "lookup"
    description = "looks something up"
    tool_type = "builtin"
    source = "test"
    access_mode = AccessMode.READ
    input_schema = {"type": "object", "properties": {}, "required": []}

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        return {"answer": "42"}


class _SandboxTool:
    """A fake ExecutionTool: runs 'code' and reports a sandbox result."""

    name = "run_code"
    description = "runs code in a sandbox"
    tool_type = "builtin"
    source = "sandbox"
    access_mode = AccessMode.EXECUTE
    input_schema = {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    }

    def __init__(self, *, exit_code: int = 0) -> None:
        self._exit_code = exit_code

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        return {"stdout": "ran ok", "stderr": "", "exit_code": self._exit_code}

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
        exit_code = result.get("exit_code")
        if call_raised:
            outcome = "could_not_run"  # the sandbox never ran (step failure)
        elif exit_code == 0:
            outcome = "completed"
        else:
            outcome = "completed_with_failures"  # ran, reported failures (success)
        return ExecutionEvent(
            ref=ref,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            iteration=iteration,
            sandbox_id="sbx-test",
            sandbox_image="python-3.12-test",
            resource_limits=ResourceLimits(
                cpu="1", memory_mb=512, timeout_ms=30000, network="none"
            ),
            command=str(params.get("code", "")),
            exit_code=exit_code,
            outcome=outcome,
            stdout_hash=hash_text(str(result.get("stdout", ""))),
            stderr_hash=hash_text(str(result.get("stderr", ""))),
            output_ref=output_ref,
            duration_ms=5,
            access_mode="execute",
            at=at,
        )


def test_a_sandbox_tool_satisfies_the_execution_tool_protocol() -> None:
    # the loop's branch test is isinstance(tool, ExecutionTool); a read tool
    # must NOT match, an execution tool must.
    assert isinstance(_SandboxTool(), ExecutionTool)
    assert not isinstance(_DataTool(), ExecutionTool)


def test_loop_returns_loopresult_with_text_outcome_and_llm_refs() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    builder = make_trace_builder()

    result = _run(client, builder)

    assert isinstance(result, LoopResult)
    assert result.text == "done"
    assert result.outcome == "completed"
    assert result.llm_call_refs == ("llm-1",)
    assert result.tool_call_refs == ()
    assert result.execution_event_refs == ()


def test_llm_refs_are_collected_across_every_turn() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="answer"),
    ]
    builder = make_trace_builder()

    result = _run(FakeLLMClient(tool_turns=turns), builder, (_DataTool(),))

    assert result.llm_call_refs == ("llm-1", "llm-2")
    assert result.tool_call_refs == ("tool-1",)


def test_tool_refs_are_builder_owned_and_collision_free() -> None:
    # Simulate a prior agent having already taken tool-1 on this shared builder.
    builder = make_trace_builder()
    assert builder.next_tool_ref() == "tool-1"

    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="answer"),
    ]
    result = _run(FakeLLMClient(tool_turns=turns), builder, (_DataTool(),))

    # the loop continued the builder's sequence rather than restarting at tool-1
    assert result.tool_call_refs == ("tool-2",)
    trace = builder.finalise()
    assert trace.tool_calls[0].ref == "tool-2"


def test_step_id_is_threaded_into_recorded_tool_calls() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="answer"),
    ]
    builder = make_trace_builder()

    _run(FakeLLMClient(tool_turns=turns), builder, (_DataTool(),), step_id=7)

    trace = builder.finalise()
    assert trace.tool_calls[0].step_id == 7


def test_react_default_step_id_is_none() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="answer"),
    ]
    builder = make_trace_builder()

    _run(FakeLLMClient(tool_turns=turns), builder, (_DataTool(),))

    trace = builder.finalise()
    assert trace.tool_calls[0].step_id is None


def test_execution_tool_records_an_execution_event_not_a_tool_call() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="run_code", input={"code": "print(1)"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="it ran"),
    ]
    builder = make_trace_builder()

    result = _run(
        FakeLLMClient(tool_turns=turns), builder, (_SandboxTool(),), step_id=3
    )

    assert result.text == "it ran"
    assert result.execution_event_refs == ("exec-1",)
    assert result.tool_call_refs == ()
    trace = builder.finalise()
    assert trace.tool_calls == ()  # a sandbox run is NOT a tool_call
    assert len(trace.execution_events) == 1
    event = trace.execution_events[0]
    assert event.ref == "exec-1"
    assert event.step_id == 3  # threaded
    assert event.iteration == 0  # first loop turn
    assert event.command == "print(1)"
    assert event.outcome == "completed"
    assert event.output_ref is not None  # full output stored as a blob
    assert event.access_mode == "execute"


def test_execution_tool_failure_is_recorded_as_could_run_with_failures() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="run_code", input={"code": "boom"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="tests failed but it ran"),
    ]
    builder = make_trace_builder()

    _run(FakeLLMClient(tool_turns=turns), builder, (_SandboxTool(exit_code=1),))

    trace = builder.finalise()
    assert trace.execution_events[0].outcome == "completed_with_failures"
    assert trace.execution_events[0].exit_code == 1


class _RaisingSandboxTool(_SandboxTool):
    """An ExecutionTool whose call() raises — the loop must capture it."""

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("sandbox exploded")


def test_a_raising_sandbox_tool_is_captured_not_propagated() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="run_code", input={"code": "x"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="recovered from the sandbox crash"),
    ]
    builder = make_trace_builder()

    result = _run(
        FakeLLMClient(tool_turns=turns), builder, (_RaisingSandboxTool(),)
    )

    assert result.text == "recovered from the sandbox crash"
    trace = builder.finalise()
    # the crash became an observation + an execution event, not a raised error
    assert len(trace.execution_events) == 1
    event = trace.execution_events[0]
    assert event.exit_code is None
    # call_raised -> the sandbox never ran: a step FAILURE, not a failed run
    assert event.outcome == "could_not_run"


class _BrokenDataTool(_DataTool):
    """An ExternalDataTool whose describe_access raises — loop must fall back."""

    source = "flaky"

    def describe_access(self, **kwargs: Any) -> ExternalDataAccess:
        raise ValueError("buggy access description")


def test_a_raising_describe_access_falls_back_without_crashing() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="answered"),
    ]
    builder = make_trace_builder()

    result = _run(FakeLLMClient(tool_turns=turns), builder, (_BrokenDataTool(),))

    assert result.text == "answered"
    trace = builder.finalise()
    # the ToolCall is recorded normally; a fallback access record stands in
    assert len(trace.tool_calls) == 1
    assert len(trace.external_data_access) == 1
    assert trace.external_data_access[0].system == "unknown"
    assert trace.external_data_access[0].access_mode == "read"


class _BrokenSandboxTool(_SandboxTool):
    """describe_execution raises — the loop must record a fallback, not crash."""

    def describe_execution(self, **kwargs: Any) -> ExecutionEvent:
        raise ValueError("buggy event construction")


def test_a_raising_describe_execution_falls_back_without_crashing() -> None:
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="run_code", input={"code": "x"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="still answered"),
    ]
    builder = make_trace_builder()

    result = _run(FakeLLMClient(tool_turns=turns), builder, (_BrokenSandboxTool(),))

    assert result.text == "still answered"
    trace = builder.finalise()
    # a fallback could_not_run event was recorded, invariant-4 clean
    assert len(trace.execution_events) == 1
    event = trace.execution_events[0]
    assert event.outcome == "could_not_run"
    assert event.access_mode == "execute"
    assert event.resource_limits.network == "none"


def test_one_turn_with_a_read_tool_and_a_sandbox_tool_splits_refs() -> None:
    # a deep-agent specialist may call a read tool AND a sandbox tool in one turn;
    # refs must split cleanly with no cross-contamination.
    turns = [
        _turn(
            tool_uses=(
                ToolUseBlock(id="t1", name="lookup", input={}),
                ToolUseBlock(id="t2", name="run_code", input={"code": "go"}),
            ),
            stop_reason="tool_use",
        ),
        _turn(text="used both"),
    ]
    builder = make_trace_builder()

    result = _run(
        FakeLLMClient(tool_turns=turns), builder, (_DataTool(), _SandboxTool())
    )

    assert result.tool_call_refs == ("tool-1",)
    assert result.execution_event_refs == ("exec-1",)
    trace = builder.finalise()
    assert len(trace.tool_calls) == 1
    assert len(trace.execution_events) == 1


def test_outcome_is_step_limit_when_the_cap_stops_the_loop() -> None:
    forever = _turn(
        tool_uses=(ToolUseBlock(id="t", name="lookup", input={}),),
        stop_reason="tool_use",
    )
    client = FakeLLMClient(tool_turns=[forever] * 6)
    builder = make_trace_builder()

    result = _run(client, builder, (_DataTool(),), step_limit=3)

    assert result.outcome == "step_limit"
    assert result.text  # a non-empty explanatory response
    assert result.llm_call_refs == ("llm-1", "llm-2", "llm-3")


def test_outcome_is_capacity_on_max_tokens() -> None:
    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="lookup", input={}),),
            stop_reason="max_tokens",
        )
    ]
    builder = make_trace_builder()

    result = _run(FakeLLMClient(tool_turns=turns), builder, (_DataTool(),))

    assert result.outcome == "capacity"
    assert "limit" in result.text.lower()


def test_outcome_is_incomplete_on_an_empty_terminal_answer() -> None:
    builder = make_trace_builder()

    result = _run(FakeLLMClient(tool_turns=[_turn(text="")]), builder)

    assert result.outcome == "incomplete"
    assert result.text  # never an empty string to the user


# --- gated write seam (block 4b) ---------------------------------------------


class _WriteTool:
    """A fake ActionTool: a gated WRITE that records an ActionTaken."""

    name = "do_write"
    description = "writes something to an external system"
    tool_type = "mcp"
    source = "test"
    access_mode = AccessMode.WRITE
    input_schema: dict[str, Any] = {"type": "object", "properties": {}, "required": []}

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True}

    def describe_action(
        self,
        *,
        params: dict[str, Any],
        result: dict[str, Any],
        at: str,
        tool_call_ref: str,
        invoked_by_agent: str,
        step_id: int | None,
    ) -> ActionTaken:
        return ActionTaken(
            system="test",
            operation="write_thing",
            target="t",
            result_status="success",
            result_ref=None,
            error=None,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            at=at,
            reversible=True,
            access_mode="write",
            tool_call_ref=tool_call_ref,
        )


class _RaisingWriteTool(_WriteTool):
    name = "raise_write"

    def describe_action(self, **_kwargs: Any) -> ActionTaken:
        raise RuntimeError("describe_action boom")


def _write_turns() -> list[LLMToolResult]:
    return [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="do_write", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="done"),
    ]


def test_write_tool_records_a_tool_call_and_a_linked_action_when_gate_open() -> None:
    builder = make_trace_builder()
    builder.open_write_gate()

    result = _run(FakeLLMClient(tool_turns=_write_turns()), builder, (_WriteTool(),))

    assert result.tool_call_refs == ("tool-1",)
    trace = builder.finalise()
    assert len(trace.tool_calls) == 1
    assert trace.tool_calls[0].access_mode == "write"
    assert len(trace.actions_taken) == 1
    # the action links back to the tool_call that performed the write
    assert trace.actions_taken[0].tool_call_ref == "tool-1"
    assert trace.actions_taken[0].system == "test"


def test_write_tool_is_refused_when_gate_closed_with_no_side_effect() -> None:
    builder = make_trace_builder()  # gate closed by default

    result = _run(FakeLLMClient(tool_turns=_write_turns()), builder, (_WriteTool(),))

    # refused before running: no ref enters the LoopResult, nothing recorded
    assert result.tool_call_refs == ()
    trace = builder.finalise()
    assert trace.tool_calls == ()
    assert trace.actions_taken == ()
    # the model still completes the turn off the refusal observation
    assert result.outcome == "completed"


def test_describe_action_raising_falls_back_without_crashing_the_loop() -> None:
    builder = make_trace_builder()
    builder.open_write_gate()

    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="raise_write", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="done"),
    ]
    result = _run(FakeLLMClient(tool_turns=turns), builder, (_RaisingWriteTool(),))

    assert result.outcome == "completed"
    trace = builder.finalise()
    # the write tool_call is still recorded; the action falls back to "unknown"
    assert len(trace.tool_calls) == 1
    assert len(trace.actions_taken) == 1
    assert trace.actions_taken[0].system == "unknown"
    assert trace.actions_taken[0].tool_call_ref == "tool-1"


class _ExecutionWriteTool(_SandboxTool):
    """An illegal shape: claims BOTH ExecutionTool and WRITE access."""

    name = "exec_write"
    access_mode = AccessMode.WRITE

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("refused tool must never be called")


def test_a_tool_claiming_both_execution_and_write_is_refused() -> None:
    # Structural guard: the execution branch has no write-gate check, so a tool
    # satisfying ExecutionTool with access_mode WRITE could bypass Decision K's
    # gate if routed there. It is refused outright — even with the gate OPEN,
    # because no legal WS1 tool has that shape (invariant 4: an execution is
    # access_mode "execute", network "none").
    builder = make_trace_builder()
    builder.open_write_gate()

    turns = [
        _turn(
            tool_uses=(ToolUseBlock(id="t1", name="exec_write", input={}),),
            stop_reason="tool_use",
        ),
        _turn(text="done"),
    ]
    result = _run(FakeLLMClient(tool_turns=turns), builder, (_ExecutionWriteTool(),))

    # nothing recorded, nothing executed, no ref enters the LoopResult
    assert result.tool_call_refs == ()
    assert result.execution_event_refs == ()
    trace = builder.finalise()
    assert trace.tool_calls == ()
    assert trace.execution_events == ()
    assert trace.actions_taken == ()
    assert result.outcome == "completed"
