"""TraceBuilder — accumulates one request's audit record and finalises it.

Lifecycle: ``start()`` opens the record (identity, input hash, start time);
``set_*`` / ``record_*`` / ``add_blob`` accumulate blocks and bulk content as
the request runs; ``finalise()`` stamps timing and the integrity hash and
returns an immutable :class:`Trace`.

Two deliberate properties:
- External writes are GATED (Decision K). ``record_action`` and write-mode
  ``record_tool_call`` / ``record_external_data_access`` all raise unless
  ``open_write_gate()`` was called first. The gate is closed at construction and
  only the deep agent's lead opens it, after a human approves a plan listing the
  writes. Fast/react never open it, so their ``actions_taken == []`` read-only
  proof holds by construction (TRACE_SCHEMA invariant 2, now tier-scoped).
- ``finalise()`` is written to never raise, so a trace is always produced —
  even for a failed request (TRACE_SCHEMA invariant 1 / 4). ``validate_cross_refs``
  is likewise non-raising: it returns findings for the pipeline to record, never
  blocks the trace.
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
    ActionTaken,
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
        self._actions_taken: list[ActionTaken] = []
        self._blobs: dict[str, object] = {}
        self._llm_call_seq: int = 0
        self._tool_seq: int = 0
        self._exec_seq: int = 0
        # Decision K: external writes are forbidden until the lead opens this
        # gate, post plan-approval. Closed by default — fast/react never open it.
        self._write_gate: bool = False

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

    @property
    def write_gate_open(self) -> bool:
        """Whether the external-write gate has been opened (Decision K)."""
        return self._write_gate

    @property
    def actions_taken(self) -> tuple[ActionTaken, ...]:
        """The external writes recorded so far (read-only snapshot).

        Lets the lead audit, before finalise, that every write performed was
        authorised by a step of the approved plan (the ``action`` validation
        checkpoint) — without reaching into builder internals.
        """
        return tuple(self._actions_taken)

    def open_write_gate(self) -> None:
        """Permit external writes for the rest of this request (Decision K).

        Closed at construction. Only the deep agent's lead calls this, and only
        AFTER a human approves a plan that lists the writes — the plan-then-
        confirm approval IS the guardrail (no separate confirmation gate). Once
        open, ``record_action`` and write-mode tool/data records are accepted.
        There is no close: a request that earns the right to write keeps it for
        its remaining steps. Fast/react never call this.
        """
        self._write_gate = True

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
        # A write-mode tool_call is GATED (Decision K): permitted only once the
        # lead opens the write gate, post plan-approval. With the gate closed
        # (fast/react, and any non-approved path) a write still raises — this is
        # the tier-scoped read-only proof. ToolCall.access_mode is a bare str, so
        # this is the boundary that enforces it; compare case-insensitively so
        # "WRITE"/"Write" cannot slip past the gate.
        if call.access_mode.lower() == "write" and not self._write_gate:
            raise ValueError(
                "tool_calls may not record access_mode='write' while the write "
                "gate is closed — only the deep agent under an approved plan may "
                "write (Decision K, TRACE_SCHEMA invariant 3)"
            )
        self._tool_calls.append(call)

    def record_execution_event(self, event: ExecutionEvent) -> None:
        # TRACE_SCHEMA invariant 4: a sandboxed execution always runs as
        # access_mode "execute" with network "none". These are the properties
        # that let a security reviewer treat the sandbox as zero-blast-radius, so
        # they are enforced here rather than merely documented.
        if event.access_mode.lower() != "execute":
            raise ValueError(
                "execution_events[].access_mode must always be 'execute' "
                f"(got {event.access_mode!r}) — TRACE_SCHEMA invariant 4"
            )
        if event.resource_limits.network.lower() != "none":
            raise ValueError(
                "execution_events must run with network 'none' "
                f"(got {event.resource_limits.network!r}) — TRACE_SCHEMA invariant 4"
            )
        self._execution_events.append(event)

    def record_external_data_access(self, access: ExternalDataAccess) -> None:
        # Gated identically to record_tool_call (Decision K): a write-mode
        # external access is permitted only once the write gate is open;
        # otherwise it raises. react records read-mode external access when a
        # data tool fires, so the read path is unaffected.
        if access.access_mode.lower() == "write" and not self._write_gate:
            raise ValueError(
                "external_data_access may not record access_mode='write' while "
                "the write gate is closed — only the deep agent under an approved "
                "plan may write (Decision K, TRACE_SCHEMA invariant 3)"
            )
        self._external_data_access.append(access)

    def record_action(self, action: ActionTaken) -> None:
        """Record one external write into ``actions_taken`` (Decision K).

        An action is the canonical external write, so it is gated like a
        write-mode tool_call: it raises unless :meth:`open_write_gate` was called
        first. This is what keeps ``actions_taken == []`` by construction for
        every non-deep, non-approved path. An action's ``access_mode`` must be
        ``"write"`` — a non-write action is a category error.
        """
        if action.access_mode.lower() != "write":
            raise ValueError(
                "actions_taken records writes to real systems; access_mode must "
                f"be 'write' (got {action.access_mode!r})"
            )
        if not self._write_gate:
            raise ValueError(
                "record_action requires the write gate to be open — only the "
                "deep agent under an approved plan may write (Decision K)"
            )
        self._actions_taken.append(action)

    def next_tool_ref(self) -> str:
        """Allocate the next unique ``tool-N`` ref (builder-owned, 1-indexed).

        Centralises tool-ref allocation in the builder so refs stay unique across
        every agent in one request. The Phase 3 react loop used a loop-local
        counter, which would silently collide once the deep agent runs several
        specialists against one trace; this is the shared allocator that
        replaces it (block 4-loop).
        """
        self._tool_seq += 1
        return f"tool-{self._tool_seq}"

    def next_exec_ref(self) -> str:
        """Allocate the next unique ``exec-N`` ref (builder-owned, 1-indexed)."""
        self._exec_seq += 1
        return f"exec-{self._exec_seq}"

    def validate_cross_refs(self) -> tuple[str, ...]:
        """Return findings for any agent-invocation ref that points nowhere.

        Every ``AgentInvocation`` cross-references the LLM calls, tool calls, and
        execution events that back it; this checks each ref resolves to a
        recorded entity. NON-RAISING by design: invariant 1 says a trace is
        always produced, so the lead calls this just before ``finalise`` (inside
        the pipeline try/except) and records any findings into the trace rather
        than crashing the request. Empty result means every ref resolves.
        """
        llm_refs = {c.ref for c in self._llm_calls}
        tool_refs = {c.ref for c in self._tool_calls}
        exec_refs = {e.ref for e in self._execution_events}
        problems: list[str] = []
        for inv in self._agent_invocations:
            for ref in inv.llm_call_refs:
                if ref not in llm_refs:
                    problems.append(
                        f"agent_invocation {inv.agent!r} references "
                        f"missing llm_call {ref!r}"
                    )
            for ref in inv.tool_call_refs:
                if ref not in tool_refs:
                    problems.append(
                        f"agent_invocation {inv.agent!r} references "
                        f"missing tool_call {ref!r}"
                    )
            for ref in inv.execution_event_refs:
                if ref not in exec_refs:
                    problems.append(
                        f"agent_invocation {inv.agent!r} references "
                        f"missing execution_event {ref!r}"
                    )
        # an action's link to the tool_call that performed it (Decision K) must
        # resolve too — the loop builds it correct-by-construction, but a future
        # direct-record path (the lead writing without a tool) could dangle it.
        for action in self._actions_taken:
            if (
                action.tool_call_ref is not None
                and action.tool_call_ref not in tool_refs
            ):
                problems.append(
                    f"action_taken {action.system!r}/{action.operation!r} "
                    f"references missing tool_call {action.tool_call_ref!r}"
                )
        return tuple(problems)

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
            actions_taken=tuple(self._actions_taken),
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
