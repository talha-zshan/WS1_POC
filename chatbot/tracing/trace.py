"""TraceBuilder — accumulates one request's audit record and finalises it.

Lifecycle: ``start()`` opens the record (identity, input hash, start time);
``set_*`` / ``record_*`` / ``add_blob`` accumulate blocks and bulk content as
the request runs; ``finalise()`` stamps timing and the integrity hash and
returns an immutable :class:`Trace`.

Two deliberate properties:
- There is **no** ``add_action`` method. ``actions_taken`` therefore stays empty
  by construction — WS1 changes nothing real (TRACE_SCHEMA invariant 2).
- ``finalise()`` is written to never raise, so a trace is always produced —
  even for a failed request (TRACE_SCHEMA invariant 1 / 4).
"""
from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from chatbot.tracing.hashing import hash_json, hash_text
from chatbot.tracing.schema import (
    HASH_ALGORITHM,
    SCHEMA_VERSION,
    WS1_VERSION,
    AgentInvocation,
    Attachment,
    Cost,
    Environment,
    Execution,
    ExecutionEvent,
    ExternalDataAccess,
    Integrity,
    LLMCall,
    ModelBreakdown,
    Outcome,
    Plan,
    Principal,
    Request,
    Routing,
    SkillsResolved,
    Timing,
    Tokens,
    ToolCall,
    Trace,
    ValidationCheckpoint,
)

Clock = Callable[[], str]


def now_iso() -> str:
    """Current UTC time as an ISO-8601 millisecond ``...Z`` timestamp."""
    dt = datetime.now(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def _duration_ms(start: str, end: str) -> int | None:
    try:
        started = datetime.fromisoformat(start.replace("Z", "+00:00"))
        ended = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return None
    return int((ended - started).total_seconds() * 1000)


def zero_cost() -> Cost:
    """A zero-token, no-version baseline Cost.

    The canonical empty cost: seeded by the pipeline before dispatch and used by
    :meth:`TraceBuilder.add_cost` as the accumulation baseline for the first
    call. Defined here because the tracing layer owns the ``Cost`` shape.
    """
    return Cost(
        total_input_tokens=0,
        total_output_tokens=0,
        estimated_cost_usd=0.0,
        pricing_table_version=None,
        model_breakdown=(),
    )


def _merge_cost(existing: Cost, incoming: Cost) -> Cost:
    """Sum two costs, collapsing the model_breakdown to one entry per model.

    ``pricing_table_version``: the incoming version is adopted. All costs within
    one request are expected to come from a single pricing table, so a genuine
    mismatch (both versions present and different) is a config/wiring bug and
    raises rather than silently mis-attributing tokens to the wrong table. A
    ``None`` baseline (the zero-cost seed) is not a mismatch.
    """
    if (
        existing.pricing_table_version is not None
        and incoming.pricing_table_version is not None
        and existing.pricing_table_version != incoming.pricing_table_version
    ):
        raise ValueError(
            "pricing_table_version mismatch in add_cost: "
            f"{existing.pricing_table_version!r} vs "
            f"{incoming.pricing_table_version!r}"
        )
    breakdown: dict[str, ModelBreakdown] = {}
    for entry in (*existing.model_breakdown, *incoming.model_breakdown):
        prev = breakdown.get(entry.model)
        if prev is None:
            breakdown[entry.model] = entry
        else:
            breakdown[entry.model] = ModelBreakdown(
                model=entry.model,
                input_tokens=prev.input_tokens + entry.input_tokens,
                output_tokens=prev.output_tokens + entry.output_tokens,
            )
    return Cost(
        total_input_tokens=existing.total_input_tokens + incoming.total_input_tokens,
        total_output_tokens=existing.total_output_tokens + incoming.total_output_tokens,
        estimated_cost_usd=round(
            existing.estimated_cost_usd + incoming.estimated_cost_usd, 6
        ),
        pricing_table_version=incoming.pricing_table_version,
        model_breakdown=tuple(breakdown.values()),
    )


def _default_environment() -> Environment:
    return Environment(
        codebase_ref=None,
        mcp_server_versions={},
        model_config_version=None,
        skills_version=None,
        ws1_version=WS1_VERSION,
    )


class TraceBuilder:
    def __init__(
        self,
        *,
        trace_id: str,
        conversation_id: str,
        turn_number: int,
        parent_trace_id: str | None,
        principal: Principal,
        request: Request,
        clock: Clock,
    ) -> None:
        self._trace_id = trace_id
        self._conversation_id = conversation_id
        self._turn_number = turn_number
        self._parent_trace_id = parent_trace_id
        self._principal = principal
        self._request = request
        self._clock = clock
        self._started_at = clock()

        self._routing: Routing | None = None
        self._skills_resolved: SkillsResolved | None = None
        self._plan: Plan | None = None
        self._outcome: Outcome | None = None
        self._cost: Cost | None = None
        self._environment: Environment = _default_environment()

        self._validation: list[ValidationCheckpoint] = []
        self._llm_calls: list[LLMCall] = []
        self._tool_calls: list[ToolCall] = []
        self._execution_events: list[ExecutionEvent] = []
        self._external_data_access: list[ExternalDataAccess] = []
        self._agent_invocations: list[AgentInvocation] = []
        self._blobs: dict[str, object] = {}
        self._llm_call_seq: int = 0

    @classmethod
    def start(
        cls,
        *,
        conversation_id: str,
        turn_number: int,
        input_text: str,
        principal: Principal,
        attachments: Sequence[Attachment] = (),
        channel: str = "api",
        parent_trace_id: str | None = None,
        trace_id: str | None = None,
        clock: Clock = now_iso,
    ) -> TraceBuilder:
        request = Request(
            input_text=input_text,
            input_hash=hash_text(input_text),
            attachments=tuple(attachments),
            channel=channel,
        )
        return cls(
            trace_id=trace_id or str(uuid.uuid4()),
            conversation_id=conversation_id,
            turn_number=turn_number,
            parent_trace_id=parent_trace_id,
            principal=principal,
            request=request,
            clock=clock,
        )

    @property
    def trace_id(self) -> str:
        return self._trace_id

    @property
    def blobs(self) -> dict[str, object]:
        # copy so callers can't mutate the builder's internal state
        return dict(self._blobs)

    # --- block setters -------------------------------------------------

    def set_routing(self, routing: Routing) -> None:
        self._routing = routing

    def set_skills_resolved(self, skills_resolved: SkillsResolved) -> None:
        self._skills_resolved = skills_resolved

    def set_plan(self, plan: Plan) -> None:
        self._plan = plan

    def set_outcome(self, outcome: Outcome) -> None:
        self._outcome = outcome

    def set_cost(self, cost: Cost) -> None:
        self._cost = cost

    def add_cost(self, cost: Cost) -> None:
        """Accumulate one LLM call's cost into the running total (D6).

        ``set_cost`` is last-writer-wins — correct for the single-call fast path.
        Multi-call strategies (react, deep) instead call ``add_cost`` once per
        LLM call: token totals and USD are summed, and ``model_breakdown`` is
        merged so each model keeps exactly one entry with its summed tokens.
        The first call accumulates onto a :func:`zero_cost` baseline so rounding
        and the version policy apply uniformly whether or not the pipeline
        pre-seeded a baseline — the method is self-contained. The incoming
        ``Cost`` is never mutated; a new ``Cost`` is built each time.
        """
        baseline = self._cost if self._cost is not None else zero_cost()
        self._cost = _merge_cost(baseline, cost)

    def set_environment(self, environment: Environment) -> None:
        self._environment = environment

    # --- accumulators --------------------------------------------------

    def add_validation(self, checkpoint: ValidationCheckpoint) -> None:
        self._validation.append(checkpoint)

    def record_llm_call(self, call: LLMCall) -> None:
        self._llm_calls.append(call)

    def record_llm_call_with_blob(
        self,
        *,
        agent: str,
        model: str,
        model_source: str,
        system_prompt_hash: str,
        input_messages_hash: str,
        stop_reason: str,
        tokens: Tokens,
        latency_ms: int,
        temperature: float,
        output_summary: str,
        output_content: object | None = None,
    ) -> str:
        """Record an LLM call with an auto-assigned ref and optional output blob.

        This is a convenience wrapper around :meth:`record_llm_call` and
        :meth:`add_blob`.  It assigns ``ref = "llm-{n}"`` where *n* is a
        sequential counter incremented on each call (1-indexed, unique per
        builder instance).  If *output_content* is not ``None``, the content
        is stored as a blob under ``{ref}-output`` and the resulting blob path
        is used as ``output_ref``; otherwise ``output_ref`` is ``None``.

        Returns the assigned ref string (e.g. ``"llm-1"``) so callers can
        cross-reference it from an :class:`AgentInvocation`.

        Note: the sequential counter only governs refs assigned by this method.
        Calls recorded via the raw :meth:`record_llm_call` are unaffected and
        must supply their own ``ref``.
        """
        self._llm_call_seq += 1
        ref = f"llm-{self._llm_call_seq}"

        output_ref: str | None = None
        if output_content is not None:
            output_ref = self.add_blob(f"{ref}-output", output_content)

        call = LLMCall(
            ref=ref,
            agent=agent,
            model=model,
            model_source=model_source,
            system_prompt_hash=system_prompt_hash,
            input_messages_hash=input_messages_hash,
            stop_reason=stop_reason,
            tokens=tokens,
            latency_ms=latency_ms,
            temperature=temperature,
            output_summary=output_summary,
            output_ref=output_ref,
        )
        self.record_llm_call(call)
        return ref

    def record_tool_call(self, call: ToolCall) -> None:
        # WS1 changes nothing real: a tool_call may only read/execute/generate,
        # never write (TRACE_SCHEMA invariant / D4(1)). The AccessMode enum has
        # no WRITE member, but ToolCall.access_mode is a bare str, so this is the
        # boundary that actually enforces it. Compare case-insensitively — this
        # guard is the sole enforcement point, so "WRITE"/"Write" must not slip.
        if call.access_mode.lower() == "write":
            raise ValueError(
                "tool_calls must never record access_mode='write' — "
                "WS1 changes nothing real (TRACE_SCHEMA invariant)"
            )
        self._tool_calls.append(call)

    def record_execution_event(self, event: ExecutionEvent) -> None:
        self._execution_events.append(event)

    def record_external_data_access(self, access: ExternalDataAccess) -> None:
        # Same invariant as record_tool_call: access_mode in external_data_access
        # is never "write" in WS1 (TRACE_SCHEMA invariant 3 covers both blocks).
        # react records external access when a data tool fires, so this guard is
        # load-bearing from Phase 3 on.
        if access.access_mode.lower() == "write":
            raise ValueError(
                "external_data_access must never record access_mode='write' — "
                "WS1 changes nothing real (TRACE_SCHEMA invariant)"
            )
        self._external_data_access.append(access)

    def record_agent_invocation(self, invocation: AgentInvocation) -> None:
        self._agent_invocations.append(invocation)

    def add_blob(self, name: str, content: object) -> str:
        """Store bulk content and return its ``blobs/<trace_id>/<name>.json`` ref."""
        if "/" in name or "\\" in name or ".." in name:
            raise ValueError(f"unsafe blob name: {name!r}")
        ref = f"blobs/{self._trace_id}/{name}.json"
        self._blobs[ref] = content
        return ref

    # --- finalisation --------------------------------------------------

    def finalise(self) -> Trace:
        completed_at = self._clock()
        timing = Timing(
            started_at=self._started_at,
            completed_at=completed_at,
            duration_ms=_duration_ms(self._started_at, completed_at),
        )
        trace = Trace(
            schema_version=SCHEMA_VERSION,
            trace_id=self._trace_id,
            parent_trace_id=self._parent_trace_id,
            conversation_id=self._conversation_id,
            turn_number=self._turn_number,
            timing=timing,
            principal=self._principal,
            request=self._request,
            routing=self._routing,
            skills_resolved=self._skills_resolved,
            validation=tuple(self._validation),
            plan=self._plan,
            execution=Execution(agent_invocations=tuple(self._agent_invocations)),
            llm_calls=tuple(self._llm_calls),
            tool_calls=tuple(self._tool_calls),
            execution_events=tuple(self._execution_events),
            external_data_access=tuple(self._external_data_access),
            actions_taken=(),
            outcome=self._outcome,
            cost=self._cost,
            environment=self._environment,
            integrity=None,
        )
        body = {k: v for k, v in trace.to_dict().items() if k != "integrity"}
        integrity = Integrity(
            trace_hash=hash_json(body),
            hash_algorithm=HASH_ALGORITHM,
            written_at=self._clock(),
        )
        return dataclasses.replace(trace, integrity=integrity)
