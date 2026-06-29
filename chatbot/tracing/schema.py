"""Trace dataclasses — a 1:1 mirror of ``docs/TRACE_SCHEMA.md`` (frozen 2026-06-22).

Read this file alongside that document. Every block here corresponds to a block
there, in the same order. All dataclasses are frozen: a trace is an immutable
audit record. Sequences are tuples (immutable); ``to_dict`` renders the record
as the exact JSON written to disk.

Invariants enforced structurally here:
- ``actions_taken`` holds :class:`ActionTaken` records — external writes. Under
  Decision K the read-only guarantee is TIER-SCOPED: the deep agent, under a
  human-approved plan, may write; every other path stays read-only. The builder
  gates ``record_action`` behind an explicit write-gate (closed by default), so
  fast/react never populate this block — their ``actions_taken == []`` proof
  holds by construction.
- No field is omitted to mean "didn't happen"; absent blocks are explicit
  ``None`` / empty tuples (TRACE_SCHEMA invariant 7).
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "1.0.0"
WS1_VERSION = "0.1.0"
HASH_ALGORITHM = "sha256"


@dataclass(frozen=True)
class Timing:
    started_at: str
    completed_at: str | None
    duration_ms: int | None


@dataclass(frozen=True)
class Principal:
    user_id: str
    org_id: str
    team_id: str
    roles: tuple[str, ...]
    session_id: str


@dataclass(frozen=True)
class Attachment:
    name: str
    media_type: str
    size_bytes: int
    sha256: str
    stored_ref: str
    processor_used: str | None


@dataclass(frozen=True)
class Request:
    input_text: str
    input_hash: str
    attachments: tuple[Attachment, ...]
    channel: str


@dataclass(frozen=True)
class RoutingAlternative:
    route: str
    confidence: float


@dataclass(frozen=True)
class Routing:
    decision: str
    reason: str
    confidence: float
    method: str
    classifier_model: str | None
    alternatives_considered: tuple[RoutingAlternative, ...]
    deterministic_override: str | None
    low_confidence_action: str | None
    is_continuation: bool
    pending_plan_id: str | None


@dataclass(frozen=True)
class SkillRef:
    name: str
    version: str


@dataclass(frozen=True)
class SkillsResolved:
    strategy_skills: tuple[SkillRef, ...]
    org_skills: tuple[SkillRef, ...]
    user_skills: tuple[SkillRef, ...]
    composition_order: tuple[str, ...]
    resolved_system_prompt_hash: str
    conflicts_detected: tuple[str, ...]


@dataclass(frozen=True)
class ValidationCheckpoint:
    stage: str
    result: str
    checks: tuple[str, ...]
    findings: tuple[str, ...]
    halted: bool
    at: str | None
    note: str | None = None


@dataclass(frozen=True)
class PlanRevision:
    version: int
    plan_hash: str
    created_at_turn: int
    origin: str
    change: str | None = None


@dataclass(frozen=True)
class PlanStep:
    id: int
    agent: str
    task: str
    required: bool
    depends_on: tuple[int, ...]
    status: str
    result_ref: str | None


@dataclass(frozen=True)
class Plan:
    plan_id: str
    plan_origin: str
    workflow_id: str | None
    current_plan_hash: str
    status: str
    phase: str
    created_at_turn: int
    confirmed_at_turn: int | None
    revisions: tuple[PlanRevision, ...]
    approved_version: int | None
    steps: tuple[PlanStep, ...]


@dataclass(frozen=True)
class AgentInvocation:
    agent: str
    purpose: str
    step_id: int | None
    started_at: str
    ended_at: str | None
    outcome: str
    # P4-B: a tool-capable specialist (Decision P4-A) makes MULTIPLE LLM calls
    # per invocation, so the singular llm_call_ref is now a plural tuple —
    # symmetric with the tool_call_refs / execution_event_refs it sits beside.
    llm_call_refs: tuple[str, ...] = ()
    tool_call_refs: tuple[str, ...] = ()
    execution_event_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Execution:
    agent_invocations: tuple[AgentInvocation, ...]


@dataclass(frozen=True)
class Tokens:
    input: int
    output: int


@dataclass(frozen=True)
class LLMCall:
    ref: str
    agent: str
    model: str
    model_source: str
    system_prompt_hash: str
    input_messages_hash: str
    stop_reason: str
    tokens: Tokens
    latency_ms: int
    temperature: float
    output_summary: str
    output_ref: str | None


@dataclass(frozen=True)
class ToolCall:
    ref: str
    tool: str
    tool_type: str
    source: str
    access_mode: str
    input_params: dict[str, Any]
    input_validated: bool
    schema_version: str | None
    result_status: str
    result_summary: str
    result_ref: str | None
    error: str | None
    latency_ms: int
    hooks_fired: tuple[str, ...]
    invoked_by_agent: str
    step_id: int | None
    at: str


@dataclass(frozen=True)
class ResourceLimits:
    cpu: str
    memory_mb: int
    timeout_ms: int
    network: str


@dataclass(frozen=True)
class ExecutionEvent:
    ref: str
    invoked_by_agent: str
    step_id: int | None
    iteration: int
    sandbox_id: str
    sandbox_image: str
    resource_limits: ResourceLimits
    command: str
    exit_code: int | None
    outcome: str
    stdout_hash: str | None
    stderr_hash: str | None
    output_ref: str | None
    duration_ms: int | None
    access_mode: str
    at: str


@dataclass(frozen=True)
class ExternalDataAccess:
    system: str
    access_mode: str
    scope: str
    records_accessed: int
    data_classification: str
    at: str


@dataclass(frozen=True)
class ActionTaken:
    """One write to a real external system (Decision K).

    Populates the ``actions_taken`` block — the machine-checkable record of
    everything WS1 changed outside itself. Only the deep agent, under a
    human-approved plan, produces these; the builder gates their recording
    behind an explicit write-gate. ``access_mode`` is always ``"write"`` (an
    action is a write by definition); ``reversible`` flags whether the write can
    be undone (e.g. closing an opened PR) for a reviewer's blast-radius read.
    """

    system: str
    operation: str
    target: str
    result_status: str
    result_ref: str | None
    error: str | None
    invoked_by_agent: str
    step_id: int | None
    at: str
    reversible: bool
    access_mode: str = "write"
    # The tool_calls[] entry that performed this write, if any. The GitHub write
    # tool (block 4b) emits both a ToolCall and an ActionTaken for one write;
    # this links them directly so a reviewer need not join on system+at+agent.
    # None when the lead writes without a tool intermediary.
    tool_call_ref: str | None = None


@dataclass(frozen=True)
class Outcome:
    status: str
    final_output_summary: str
    final_output_ref: str | None
    human_facing_response_hash: str | None
    error: str | None


@dataclass(frozen=True)
class ModelBreakdown:
    model: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Cost:
    total_input_tokens: int
    total_output_tokens: int
    estimated_cost_usd: float
    pricing_table_version: str | None
    model_breakdown: tuple[ModelBreakdown, ...]


@dataclass(frozen=True)
class Environment:
    codebase_ref: str | None
    mcp_server_versions: dict[str, str]
    model_config_version: str | None
    skills_version: str | None
    ws1_version: str


@dataclass(frozen=True)
class Integrity:
    trace_hash: str
    hash_algorithm: str
    written_at: str


@dataclass(frozen=True)
class Trace:
    schema_version: str
    trace_id: str
    parent_trace_id: str | None
    conversation_id: str
    turn_number: int
    timing: Timing
    principal: Principal
    request: Request
    routing: Routing | None
    skills_resolved: SkillsResolved | None
    validation: tuple[ValidationCheckpoint, ...]
    plan: Plan | None
    execution: Execution
    llm_calls: tuple[LLMCall, ...]
    tool_calls: tuple[ToolCall, ...]
    execution_events: tuple[ExecutionEvent, ...]
    external_data_access: tuple[ExternalDataAccess, ...]
    actions_taken: tuple[ActionTaken, ...]
    outcome: Outcome | None
    cost: Cost | None
    environment: Environment
    integrity: Integrity | None

    def to_dict(self) -> dict[str, Any]:
        """Render the trace as the exact JSON object written to disk.

        Round-trips through JSON so tuples become arrays and the result holds
        only plain JSON types — identical to what ``TraceStore`` persists.
        """
        result: dict[str, Any] = json.loads(json.dumps(dataclasses.asdict(self)))
        return result
