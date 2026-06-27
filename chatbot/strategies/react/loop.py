"""The ReAct loop — reason -> act (tool) -> observe, until an answer or the cap.

This is the only place WS1 iterates over tool calls. The hard step cap is a real
counter here (``range(step_limit)``), not a prompt instruction — at most
``step_limit`` LLM calls are made (PRD §9.3 / WS1 critical rule). Each LLM call
and each tool call is recorded into the per-request trace as it happens, so the
audit is complete even if the loop is cut short by the cap or a crash.

The loop owns iteration; the LLM client stays thin (one call per turn). A tool
failure becomes an observation fed back to the model — it never raises out of the
loop, so one bad tool call degrades rather than kills the turn.
"""
from __future__ import annotations

import json
import time
from collections.abc import Sequence
from typing import Any

from chatbot.models.client import LLMClient, LLMToolResult, ToolUseBlock
from chatbot.models.pricing import Pricing
from chatbot.tools.interface import ExternalDataTool, Tool
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import Tokens, ToolCall
from chatbot.tracing.trace import TraceBuilder, now_iso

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
) -> str:
    """Run the reason/act/observe loop and return the final response text."""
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
    tool_seq = 0
    last_text = ""

    for _step in range(step_limit):
        result = llm.complete_with_tools(
            model=model_id,
            messages=working,
            tools=tools_payload,
            system=system_prompt,
        )
        builder.record_llm_call_with_blob(
            agent=agent,
            model=result.model,
            model_source=model_source,
            system_prompt_hash=system_prompt_hash,
            input_messages_hash=hash_text(
                json.dumps(working, sort_keys=True, default=str)
            ),
            stop_reason=result.stop_reason,
            tokens=Tokens(input=result.input_tokens, output=result.output_tokens),
            latency_ms=result.latency_ms,
            temperature=result.temperature,
            output_summary=summarise(result.text),
            output_content={
                "response": result.text,
                "tool_uses": [tu.name for tu in result.tool_uses],
            },
        )
        # price by the configured id (pricing-table key), not the API echo
        builder.add_cost(
            pricing.cost_for(model_id, result.input_tokens, result.output_tokens)
        )

        # The model ran out of output tokens. Per the client footgun note, decide
        # explicitly rather than silently dropping any in-flight tool_uses or
        # returning an empty cut-off string: surface an honest capacity error.
        if result.stop_reason == "max_tokens":
            return _CAPACITY_RESPONSE
        if result.stop_reason != "tool_use":
            # any other terminal reason (end_turn, stop_sequence, refusal, ...):
            # return the answer, guarding an empty cut-off response.
            return result.text or _INCOMPLETE_RESPONSE

        if result.text:
            last_text = result.text  # last non-empty reasoning, for the step cap
        working.append({"role": "assistant", "content": _assistant_content(result)})
        tool_results: list[dict[str, Any]] = []
        for tool_use in result.tool_uses:
            tool_seq += 1
            observation = _run_tool(
                tool=tool_by_name.get(tool_use.name),
                tool_use=tool_use,
                ref=f"tool-{tool_seq}",
                builder=builder,
                agent=agent,
            )
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use.id,
                    "content": json.dumps(observation, default=str),
                }
            )
        working.append({"role": "user", "content": tool_results})

    # the cap stopped us before the model produced a final answer
    if last_text:
        return f"{last_text}\n\n{_STEP_LIMIT_NOTE}"
    return _STEP_LIMIT_RESPONSE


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


def _run_tool(
    *,
    tool: Tool | None,
    tool_use: ToolUseBlock,
    ref: str,
    builder: TraceBuilder,
    agent: str,
) -> dict[str, Any]:
    """Run one tool, record it in the trace, and return the observation dict.

    Never raises: a tool error (unknown tool, exception, or an error result) is
    captured as the observation and recorded with ``result_status="error"`` so
    the model can read it and adjust.
    """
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
                step_id=None,
                at=at,
            )
        )
        return {"error": error}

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
            step_id=None,
            at=at,
        )
    )
    # record external data access only for a genuine read (not an error)
    if status == "success" and isinstance(tool, ExternalDataTool):
        builder.record_external_data_access(
            tool.describe_access(params=params, result=observation, at=at)
        )
    return observation


def _result_error(observation: dict[str, Any]) -> str | None:
    """Extract a string error from a tool result, if it reported one."""
    error = observation.get("error")
    return str(error) if error else None
