"""Specialist base — a scoped ReAct loop plus its AgentInvocation (block 4d).

A specialist (Decision P4-A) is a tool-capable mini-agent: the lead hands it a
task, it runs the shared ``react/loop.py`` machinery with its own system prompt
and tool set, and everything it does lands in the one per-request trace. Two
things make the delegation trail trustworthy:

* the model is resolved through the agent-override level of ``models.yaml``
  (P4-C: specialists run claude-sonnet-4-6 while the lead plans on opus), and
  every LLM call records that source;
* the ``AgentInvocation`` is built HERE, from the refs the loop returns — the
  lead never hand-assembles refs, so an invocation cannot claim records that
  don't exist (correct by construction; ``validate_cross_refs`` stays clean).

Scoping is structural, not prompt-level: a specialist's tools are fixed at
construction, and the :func:`require_read_only` / :func:`require_execute_only`
guards let a builder refuse any tool outside its scope — a researcher
physically cannot write or execute, and a writer physically cannot read
external systems or write to them, whatever their models ask for.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from chatbot.models.client import LLMClient
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.strategies.react.loop import LoopOutcome, run_react_loop
from chatbot.tools.interface import AccessMode, Tool
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import AgentInvocation
from chatbot.tracing.trace import TraceBuilder, now_iso

_STRATEGY = "deep_agent"
# TRACE_SCHEMA's agent_invocations example uses "success"; the loop says
# "completed". Map the happy path to the schema's wording and record every
# non-success loop outcome verbatim — an invocation that hit the step cap must
# say "step_limit", not pretend it succeeded.
_INVOCATION_SUCCESS = "success"
_INVOCATION_ERROR = "error"


@dataclass(frozen=True)
class Specialist:
    """One configured specialist: a name, a prompt, and a fixed tool set.

    ``name`` doubles as the model-resolution key (``models.yaml``
    ``strategies.deep_agent.agents.<name>``) and the trace's
    ``invoked_by_agent`` value.
    """

    name: str
    system_prompt: str
    tools: tuple[Tool, ...]
    step_limit: int


@dataclass(frozen=True)
class SpecialistResult:
    """What one specialist run produced, plus its recorded invocation.

    ``outcome`` is the loop's own :data:`LoopOutcome` (the lead branches on
    it); ``invocation`` is the already-recorded ``AgentInvocation`` — returned
    for the lead's bookkeeping, never for it to re-record.
    """

    text: str
    outcome: LoopOutcome
    invocation: AgentInvocation


def require_read_only(name: str, tools: Sequence[Tool]) -> tuple[Tool, ...]:
    """Refuse any tool that could change or execute anything.

    Shared by the researcher and reviewer builders: their scope is
    read-and-reason, so a WRITE / EXECUTE / GENERATE tool in their set is a
    wiring bug worth failing loudly at construction, long before a model
    could ask for it.
    """
    return _require_scoped(name, tools, allowed=AccessMode.READ, scope="read")


def require_execute_only(name: str, tools: Sequence[Tool]) -> tuple[Tool, ...]:
    """Refuse any tool that is not sandbox execution.

    The writer's scope (K.1 revision): it may run its own code in the
    isolated sandbox to verify and debug it, but a READ or WRITE tool in its
    set would let generated-then-executed code reach real systems — the same
    fail-loudly-at-construction posture as :func:`require_read_only`.
    """
    return _require_scoped(
        name, tools, allowed=AccessMode.EXECUTE, scope="execute"
    )


def _require_scoped(
    name: str, tools: Sequence[Tool], *, allowed: AccessMode, scope: str
) -> tuple[Tool, ...]:
    for tool in tools:
        if tool.access_mode is not allowed:
            raise ValueError(
                f"{name} is {scope}-scoped; tool {tool.name!r} has "
                f"access_mode {tool.access_mode.value!r}"
            )
    return tuple(tools)


def run_specialist(
    specialist: Specialist,
    *,
    task: str,
    purpose: str,
    llm: LLMClient,
    resolver: ModelResolver,
    pricing: Pricing,
    builder: TraceBuilder,
    step_id: int | None = None,
) -> SpecialistResult:
    """Run one specialist on one task and record its ``AgentInvocation``.

    ``purpose`` is the lead's stated reason for the delegation (the trace's
    audit answer to "why was this agent launched?"); ``step_id`` is the plan
    step authorising it, threaded into every ToolCall / ExecutionEvent the
    loop records.

    If the loop raises (an LLM/client failure — tool failures never
    propagate), an ``outcome="error"`` invocation is still recorded before the
    exception continues to the pipeline's trace-on-failure handler, so the
    delegation trail shows the specialist was launched and died. Its ref
    tuples are empty in that case — the underlying llm_calls/tool_calls
    recorded before the crash are still in the trace, just not grouped.
    """
    # resolve() is total (it falls back to the system default), so no exception
    # can escape before the try below starts guarding the invocation record.
    model = resolver.resolve(_STRATEGY, agent=specialist.name)
    started_at = now_iso()
    try:
        result = run_react_loop(
            llm=llm,
            model_id=model.model_id,
            model_source=model.source,
            pricing=pricing,
            system_prompt=specialist.system_prompt or None,
            # hash_text("") is WS1's canonical "no system prompt" hash (fast
            # records the same for an empty composition), so hashing the raw
            # string stays consistent with what was sent even when empty.
            system_prompt_hash=hash_text(specialist.system_prompt),
            messages=[{"role": "user", "content": task}],
            tools=specialist.tools,
            builder=builder,
            agent=specialist.name,
            step_limit=specialist.step_limit,
            step_id=step_id,
        )
    except Exception:
        builder.record_agent_invocation(
            AgentInvocation(
                agent=specialist.name,
                purpose=purpose,
                step_id=step_id,
                started_at=started_at,
                ended_at=now_iso(),
                outcome=_INVOCATION_ERROR,
            )
        )
        raise

    invocation = AgentInvocation(
        agent=specialist.name,
        purpose=purpose,
        step_id=step_id,
        started_at=started_at,
        ended_at=now_iso(),
        outcome=(
            _INVOCATION_SUCCESS if result.outcome == "completed" else result.outcome
        ),
        llm_call_refs=result.llm_call_refs,
        tool_call_refs=result.tool_call_refs,
        execution_event_refs=result.execution_event_refs,
    )
    builder.record_agent_invocation(invocation)
    return SpecialistResult(
        text=result.text, outcome=result.outcome, invocation=invocation
    )
