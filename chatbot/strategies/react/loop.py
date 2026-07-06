"""The ReAct loop — reason -> act (tool) -> observe, until an answer or the cap.

This is the only place WS1 iterates over tool calls. The hard step cap is a real
counter here (``range(step_limit)``), not a prompt instruction — at most
``step_limit`` LLM calls are made (PRD §9.3 / WS1 critical rule). Each LLM call,
tool call, and sandbox execution is recorded into the per-request trace as it
happens, so the audit is complete even if the loop is cut short by the cap or a
crash.

The loop owns iteration; the LLM client stays thin (one call per turn). A tool
failure becomes an observation fed back to the model — it never raises out of the
loop, so one bad tool call degrades rather than kills the turn.

Reuse (block 4-loop): this loop backs both the react strategy and the deep
agent's tool-capable specialists (Decision P4-A). Two properties make it safe to
share one trace across several agents:

* refs are allocated by the *builder* (:meth:`TraceBuilder.next_tool_ref` /
  :meth:`next_exec_ref`), never a loop-local counter, so two specialists running
  against one trace cannot collide on ``tool-1``;
* it returns a :class:`LoopResult` carrying the refs it produced, so the lead can
  assemble a cross-ref-clean ``AgentInvocation`` correct-by-construction.

``step_id`` threads the authorising plan step into every recorded ToolCall /
ExecutionEvent (``None`` for react, which has no plan).
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

from chatbot.models.client import LLMClient, LLMToolResult, ToolUseBlock
from chatbot.models.pricing import Pricing
from chatbot.strategies.base import (
    PROGRESS_THINKING,
    PROGRESS_TOOL_CALL,
    ProgressEvent,
    ProgressSink,
    emit_progress,
)
from chatbot.tools.interface import (
    AccessMode,
    ActionTool,
    ExecutionTool,
    ExternalDataTool,
    Tool,
)
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import (
    ActionTaken,
    ExecutionEvent,
    ExternalDataAccess,
    ResourceLimits,
    Tokens,
    ToolCall,
)
from chatbot.tracing.trace import TraceBuilder, now_iso

logger = logging.getLogger(__name__)

_STEP_LIMIT_NOTE = (
    "I reached the maximum number of steps before fully completing this; "
    "the above reflects my progress so far."
)
_STEP_LIMIT_RESPONSE = (
    "I wasn't able to complete this request within the allowed number of steps."
)
_CAPACITY_RESPONSE = (
    "I wasn't able to complete this request: the response hit the output token "
    "limit. Please try a more focused question."
)
_INCOMPLETE_RESPONSE = "I wasn't able to produce a complete response."

# Outcome strings on LoopResult. "completed" = the model produced a final answer;
# the rest are honest non-success terminations the lead can act on. Typed as a
# Literal so a consumer (the deep-agent lead) that pattern-matches on the value
# can't silently typo a branch past mypy.
LoopOutcome = Literal["completed", "incomplete", "capacity", "step_limit"]
_OUTCOME_COMPLETED: Final[LoopOutcome] = "completed"
_OUTCOME_INCOMPLETE: Final[LoopOutcome] = "incomplete"
_OUTCOME_CAPACITY: Final[LoopOutcome] = "capacity"
_OUTCOME_STEP_LIMIT: Final[LoopOutcome] = "step_limit"


@dataclass(frozen=True)
class LoopResult:
    """What one ReAct loop produced: the answer plus the trace refs behind it.

    ``text`` is always a non-empty human-facing string. ``outcome`` is one of the
    :data:`LoopOutcome` values. The three ref tuples are everything this loop
    recorded into the trace, in order, so a caller (the deep-agent lead) can build
    an ``AgentInvocation`` whose cross-refs are correct by construction.
    """

    text: str
    outcome: LoopOutcome
    llm_call_refs: tuple[str, ...]
    tool_call_refs: tuple[str, ...]
    execution_event_refs: tuple[str, ...]


@dataclass(frozen=True)
class _Dispatched:
    """The result of dispatching one tool_use: its observation and trace ref.

    ``observation`` is a mutable dict on a frozen dataclass (Decision D2 posture):
    accepted as-is — this is a private type consumed within the same loop
    iteration, never shared, and serialised immediately.
    """

    observation: dict[str, Any]
    # None when the dispatch recorded nothing in the trace (a write tool refused
    # because the gate was closed, or an illegal execution+write tool) — no ref
    # exists to enter the LoopResult, or a cross-ref would point at a tool_call
    # that does not exist. Structural (str | None) rather than a separate flag so
    # mypy enforces the invariant, not just convention.
    ref: str | None
    is_execution: bool


def run_react_loop(
    *,
    llm: LLMClient,
    model_id: str,
    model_source: str,
    pricing: Pricing,
    system_prompt: str | None,
    system_prompt_hash: str,
    messages: Sequence[dict[str, Any]],
    tools: Sequence[Tool],
    builder: TraceBuilder,
    agent: str,
    step_limit: int,
    step_id: int | None = None,
    on_progress: ProgressSink | None = None,
) -> LoopResult:
    """Run the reason/act/observe loop and return a :class:`LoopResult`.

    ``on_progress`` (D14-c) is an optional fire-and-forget sink for live UI
    milestones — a ``thinking`` event per reasoning step and a ``tool_call``
    event per tool. Defaulted None (CLI/tests/specialist runs unchanged); the
    top-level react strategy passes the request's sink through.
    """
    tool_by_name = {tool.name: tool for tool in tools}
    tools_payload = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
        }
        for tool in tools
    ]

    working: list[dict[str, Any]] = list(messages)
    llm_refs: list[str] = []
    tool_refs: list[str] = []
    exec_refs: list[str] = []
    last_text = ""

    def _result(text: str, outcome: LoopOutcome) -> LoopResult:
        return LoopResult(
            text=text,
            outcome=outcome,
            llm_call_refs=tuple(llm_refs),
            tool_call_refs=tuple(tool_refs),
            execution_event_refs=tuple(exec_refs),
        )

    # `iteration` is the 0-indexed loop step; it is threaded into every
    # ExecutionEvent.iteration recorded this turn. Phase 5's fix-and-verify loop
    # must use the same 0-indexed convention so the field reads consistently
    # across react and deep-agent traces.
    for iteration in range(step_limit):
        emit_progress(on_progress, ProgressEvent(kind=PROGRESS_THINKING))
        result = llm.complete_with_tools(
            model=model_id,
            messages=working,
            tools=tools_payload,
            system=system_prompt,
        )
        llm_refs.append(
            builder.record_llm_call_with_blob(
                agent=agent,
                model=result.model,
                model_source=model_source,
                system_prompt_hash=system_prompt_hash,
                input_messages_hash=hash_text(
                    json.dumps(working, sort_keys=True, default=str)
                ),
                stop_reason=result.stop_reason,
                tokens=Tokens(
                    input=result.input_tokens, output=result.output_tokens
                ),
                latency_ms=result.latency_ms,
                temperature=result.temperature,
                output_summary=summarise(result.text),
                output_content={
                    "response": result.text,
                    "tool_uses": [tu.name for tu in result.tool_uses],
                },
            )
        )
        # price by the configured id (pricing-table key), not the API echo
        builder.add_cost(
            pricing.cost_for(model_id, result.input_tokens, result.output_tokens)
        )

        # The model ran out of output tokens. Per the client footgun note, decide
        # explicitly rather than silently dropping any in-flight tool_uses or
        # returning an empty cut-off string: surface an honest capacity error.
        if result.stop_reason == "max_tokens":
            return _result(_CAPACITY_RESPONSE, _OUTCOME_CAPACITY)
        if result.stop_reason != "tool_use":
            # any other terminal reason (end_turn, stop_sequence, refusal, ...):
            # return the answer, guarding an empty cut-off response.
            if result.text:
                return _result(result.text, _OUTCOME_COMPLETED)
            return _result(_INCOMPLETE_RESPONSE, _OUTCOME_INCOMPLETE)

        if result.text:
            last_text = result.text  # last non-empty reasoning, for the step cap
        working.append({"role": "assistant", "content": _assistant_content(result)})
        tool_results: list[dict[str, Any]] = []
        for tool_use in result.tool_uses:
            emit_progress(
                on_progress,
                ProgressEvent(kind=PROGRESS_TOOL_CALL, detail=tool_use.name),
            )
            dispatched = _dispatch_tool(
                tool=tool_by_name.get(tool_use.name),
                tool_use=tool_use,
                builder=builder,
                agent=agent,
                step_id=step_id,
                iteration=iteration,
            )
            if dispatched.ref is not None:
                (exec_refs if dispatched.is_execution else tool_refs).append(
                    dispatched.ref
                )
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use.id,
                    "content": json.dumps(dispatched.observation, default=str),
                }
            )
        working.append({"role": "user", "content": tool_results})

    # the cap stopped us before the model produced a final answer
    if last_text:
        return _result(f"{last_text}\n\n{_STEP_LIMIT_NOTE}", _OUTCOME_STEP_LIMIT)
    return _result(_STEP_LIMIT_RESPONSE, _OUTCOME_STEP_LIMIT)


def _assistant_content(result: LLMToolResult) -> list[dict[str, Any]]:
    """Reconstruct the assistant turn so the next call's tool_result ids match."""
    content: list[dict[str, Any]] = []
    if result.text:
        content.append({"type": "text", "text": result.text})
    for tool_use in result.tool_uses:
        content.append(
            {
                "type": "tool_use",
                "id": tool_use.id,
                "name": tool_use.name,
                "input": tool_use.input,
            }
        )
    return content


def _dispatch_tool(
    *,
    tool: Tool | None,
    tool_use: ToolUseBlock,
    builder: TraceBuilder,
    agent: str,
    step_id: int | None,
    iteration: int,
) -> _Dispatched:
    """Route one tool_use to the execution branch or the read/tool branch.

    A sandbox execution (an :class:`ExecutionTool`) is recorded as an
    ``ExecutionEvent``; every other tool — including an unknown one — is recorded
    as a ``ToolCall``. The two branches allocate refs from disjoint builder
    sequences (``exec-N`` vs ``tool-N``).
    """
    if tool is not None and isinstance(tool, ExecutionTool):
        # Structural guard (block-4b review): the execution branch has no write-
        # gate check, so a tool claiming BOTH ExecutionTool and WRITE access
        # would bypass Decision K's gate if routed there. No legal WS1 tool has
        # that shape — a sandbox execution is access_mode "execute" with network
        # "none" (invariant 4) — so refuse it outright rather than route it.
        if tool.access_mode is AccessMode.WRITE:
            return _Dispatched(
                {
                    "error": f"tool {tool.name!r} claims both execution and "
                    "write access; refused"
                },
                ref=None,
                is_execution=True,
            )
        return _run_execution_tool(
            tool=tool,
            tool_use=tool_use,
            builder=builder,
            agent=agent,
            step_id=step_id,
            iteration=iteration,
        )
    return _run_tool(
        tool=tool,
        tool_use=tool_use,
        builder=builder,
        agent=agent,
        step_id=step_id,
    )


def _run_tool(
    *,
    tool: Tool | None,
    tool_use: ToolUseBlock,
    builder: TraceBuilder,
    agent: str,
    step_id: int | None,
) -> _Dispatched:
    """Run one read/tool call, record it in the trace, return its observation.

    Never raises for a tool failure: a tool error (unknown tool, exception, or
    an error result) is captured as the observation and recorded with
    ``result_status="error"`` so the model can read it and adjust. The one
    deliberate exception: ``builder.record_action`` (like
    ``record_execution_event``) stays LOUD if a buggy tool RETURNS a
    structurally invariant-violating record — masking that would hide a real
    breach (see the comment above the ActionTool branch).

    A write tool (``access_mode`` WRITE) is refused before it runs when the write
    gate is closed (Decision K): no external write happens, and nothing is
    recorded (a write tool_call with the gate closed is itself forbidden) — the
    model just sees an error. The gate is opened only by the lead post plan-
    approval, so this is the loop-level defence behind that guarantee.
    """
    if (
        tool is not None
        and tool.access_mode is AccessMode.WRITE
        and not builder.write_gate_open
    ):
        return _Dispatched(
            {"error": "the write gate is closed; no write was performed"},
            ref=None,
            is_execution=False,
        )

    ref = builder.next_tool_ref()
    at = now_iso()
    # pre-call snapshot: what the model actually asked for, captured before the
    # tool runs so a tool that mutates its params can't rewrite the audit record.
    params = dict(tool_use.input)

    if tool is None:
        error = f"unknown tool: {tool_use.name!r}"
        builder.record_tool_call(
            ToolCall(
                ref=ref,
                tool=tool_use.name,
                tool_type="unknown",
                source="unknown",
                access_mode="read",
                input_params=params,
                input_validated=False,
                schema_version=None,
                result_status="error",
                result_summary=error,
                result_ref=None,
                error=error,
                latency_ms=0,
                hooks_fired=(),
                invoked_by_agent=agent,
                step_id=step_id,
                at=at,
            )
        )
        return _Dispatched({"error": error}, ref, is_execution=False)

    started = time.monotonic()
    try:
        observation = tool.call(dict(params))  # tool gets its own copy
        exc_error: str | None = None
    except Exception as exc:  # tool failure -> observation, never propagate
        observation = {"error": str(exc)}
        exc_error = str(exc)
    latency_ms = int((time.monotonic() - started) * 1000)

    result_error = exc_error or _result_error(observation)
    status = "error" if result_error is not None else "success"
    # store the full observation so an auditor can reconstruct exactly what the
    # model saw (result_summary alone is truncated).
    result_ref = builder.add_blob(f"{ref}-result", observation)

    builder.record_tool_call(
        ToolCall(
            ref=ref,
            tool=tool.name,
            tool_type=tool.tool_type,
            source=tool.source,
            access_mode=tool.access_mode.value,
            input_params=params,
            # WS1 does no framework-level schema validation; tools self-validate
            # their model-supplied input. Record that honestly.
            input_validated=False,
            schema_version=None,
            result_status=status,
            result_summary=summarise(json.dumps(observation, default=str)),
            result_ref=result_ref,
            error=result_error,
            latency_ms=latency_ms,
            hooks_fired=(),
            invoked_by_agent=agent,
            step_id=step_id,
            at=at,
        )
    )
    # record external data access only for a genuine read (not an error). The
    # tool's describe_access builds the record; guard it so a buggy implementation
    # cannot break the loop's never-raises contract (the ToolCall above is already
    # recorded — we fall back to an "unknown" access rather than losing the audit).
    if status == "success" and isinstance(tool, ExternalDataTool):
        try:
            access = tool.describe_access(params=params, result=observation, at=at)
        except Exception:
            logger.exception("describe_access raised for tool %s", tool.name)
            access = _fallback_external_access(at)
        builder.record_external_data_access(access)
    # A write tool emits an ActionTaken in addition to the ToolCall, linked by the
    # ToolCall's ref (the canonical record of what WS1 changed outside itself,
    # Decision K). record_action is left LOUD on a malformed action (mirroring
    # record_execution_event) — only describe_action raising falls back, so the
    # never-raises contract holds without masking a real invariant breach. We are
    # here only with the gate open (the write tool_call recorded above requires
    # it), so record_action will not raise on the gate.
    if status == "success" and isinstance(tool, ActionTool):
        try:
            action = tool.describe_action(
                params=params,
                result=observation,
                at=at,
                tool_call_ref=ref,
                invoked_by_agent=agent,
                step_id=step_id,
            )
        except Exception:
            logger.exception("describe_action raised for tool %s", tool.name)
            action = _fallback_action(
                at=at, agent=agent, step_id=step_id, tool_call_ref=ref
            )
        builder.record_action(action)
    return _Dispatched(observation, ref, is_execution=False)


def _run_execution_tool(
    *,
    tool: ExecutionTool,
    tool_use: ToolUseBlock,
    builder: TraceBuilder,
    agent: str,
    step_id: int | None,
    iteration: int,
) -> _Dispatched:
    """Run one sandbox execution, record an ``ExecutionEvent``, return its output.

    The loop owns the ``exec-N`` ref and the output blob; the tool builds the
    event from the sandbox facts. Like :func:`_run_tool`, never raises — a
    sandbox failure becomes an observation the model can read.

    ``call_raised`` is threaded into ``describe_execution`` so the tool can tell
    "the sandbox never ran" (``could_not_run`` — a step failure) from "it ran and
    reported failures" (``completed_with_failures`` — a step success); the loop
    strips no signal the tool needs to set ``outcome`` correctly. If the tool's
    own ``describe_execution`` raises, the loop records a fallback
    ``could_not_run`` event rather than propagating — the never-raises contract
    covers event construction too. The TraceBuilder still asserts invariant 4 on
    record (access_mode "execute", network "none"); a malformed-but-returned event
    is intentionally left loud.
    """
    ref = builder.next_exec_ref()
    at = now_iso()
    params = dict(tool_use.input)

    try:
        observation = tool.call(dict(params))  # tool gets its own copy
        call_raised = False
    except Exception as exc:  # sandbox failure -> observation, never propagate
        observation = {"error": str(exc)}
        call_raised = True
    # store the full output so an auditor can reconstruct exactly what ran.
    output_ref = builder.add_blob(f"{ref}-output", observation)

    try:
        event = tool.describe_execution(
            params=params,
            result=observation,
            at=at,
            ref=ref,
            output_ref=output_ref,
            invoked_by_agent=agent,
            step_id=step_id,
            iteration=iteration,
            call_raised=call_raised,
        )
    except Exception:
        logger.exception("describe_execution raised for tool %s", tool.name)
        event = _fallback_execution_event(
            ref=ref,
            agent=agent,
            step_id=step_id,
            iteration=iteration,
            output_ref=output_ref,
            at=at,
        )
    builder.record_execution_event(event)
    return _Dispatched(observation, ref, is_execution=True)


def _result_error(observation: dict[str, Any]) -> str | None:
    """Extract a string error from a tool result, if it reported one.

    Guards on ``is not None``, not truthiness: a present-but-falsy error (e.g. a
    tool surfacing ``{"error": 0}``) is a real error, not a success.
    """
    error = observation.get("error")
    return str(error) if error is not None else None


def _fallback_execution_event(
    *,
    ref: str,
    agent: str,
    step_id: int | None,
    iteration: int,
    output_ref: str | None,
    at: str,
) -> ExecutionEvent:
    """A minimal ``could_not_run`` event for when ``describe_execution`` raises.

    The loop has no sandbox facts to report (the tool that owns them just
    failed), so fields are ``"unknown"``. Built invariant-4-clean by construction
    (access_mode ``execute``, network ``none``) so recording it never raises.
    """
    return ExecutionEvent(
        ref=ref,
        invoked_by_agent=agent,
        step_id=step_id,
        iteration=iteration,
        sandbox_id="unknown",
        sandbox_image="unknown",
        resource_limits=ResourceLimits(
            cpu="unknown", memory_mb=0, timeout_ms=0, network="none"
        ),
        command="unknown",
        exit_code=None,
        outcome="could_not_run",
        stdout_hash=None,
        stderr_hash=None,
        output_ref=output_ref,
        duration_ms=None,
        access_mode="execute",
        at=at,
    )


def _fallback_external_access(at: str) -> ExternalDataAccess:
    """A minimal read-access record for when ``describe_access`` raises."""
    return ExternalDataAccess(
        system="unknown",
        access_mode="read",
        scope="unknown",
        records_accessed=0,
        data_classification="unknown",
        at=at,
    )


def _fallback_action(
    *, at: str, agent: str, step_id: int | None, tool_call_ref: str
) -> ActionTaken:
    """A minimal action record for when ``describe_action`` raises.

    The tool's ``call`` already succeeded (this runs only on ``status=="success"``)
    so the external write DID happen — only the description failed. ``result_status``
    is therefore ``success`` and ``reversible`` is ``False`` (assume the worst-case
    blast radius when the tool that knew couldn't report it). Built invariant-clean
    (``access_mode="write"``, linked to its ToolCall) so recording never raises.
    """
    return ActionTaken(
        system="unknown",
        operation="unknown",
        target="unknown",
        result_status="success",
        result_ref=None,
        error=None,
        invoked_by_agent=agent,
        step_id=step_id,
        at=at,
        reversible=False,
        access_mode="write",
        tool_call_ref=tool_call_ref,
    )
