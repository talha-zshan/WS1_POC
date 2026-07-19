"""Deep-agent lead — real planning, approval, delegation, synthesis (block 4e).

The lead owns the deep path end to end (PRD §5/§7):

  turn 1  — free-plan with ONE LLM call (opus, ``strategy:deep_agent``), parse
            + validate the plan in code, persist it with a content hash, show
            it, and pause for confirmation (AWAITING_INPUT + pending_plan_id).
  turn 2+ — a multi-turn confirmation dialogue (D15). The user's intent is a
            STRUCTURED signal (approve / suggest_changes / ask / cancel from an
            explicit UI action), never inferred from the message text, so the
            write gate is deterministic:
              approve         — hash the plan (the fingerprint of what will run),
                                open the write gate (Decision K), execute the
                                steps in dependency order via ``run_specialist``,
                                synthesise the final answer with one lead call.
              suggest_changes — revise the plan in place with one lead call, then
                                re-pause for approval. Gate stays closed.
              ask             — answer a question about the plan with one lead
                                call; plan unchanged, re-pause. Gate stays closed.
              cancel          — discard the plan, return to IDLE. No LLM, no gate.
            A missing intent defaults to suggest_changes — never approve — so no
            message can silently execute a plan.

Honest failure over silent recovery (Phase 4 scope): an unparseable or invalid
plan fails the turn without storing anything; a failed REQUIRED step stops
execution, marks the remaining steps ``not_run``, and reports the failure —
re-planning / fix-and-verify recovery is Phase 5. Before returning, the lead
runs ``validate_cross_refs()`` and records the result, so a ref problem is in
the trace before the pipeline finalises it.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, assert_never

from chatbot.core.registries import ToolRegistry
from chatbot.core.state import (
    ConversationState,
    DeepAgentPhase,
    conversation_state_for_phase,
)
from chatbot.models.client import LLMClient, LLMResult
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.skills.registry import SkillRegistry
from chatbot.strategies.base import (
    PROGRESS_DONE,
    PROGRESS_PLAN_APPROVED,
    PROGRESS_PLAN_CANCELLED,
    PROGRESS_PLAN_PROPOSED,
    PROGRESS_PLAN_REVISED,
    PROGRESS_STEP_FINISHED,
    PROGRESS_STEP_STARTED,
    PROGRESS_SYNTHESISING,
    ApprovalIntent,
    ProgressEvent,
    StrategyContext,
    StrategyResult,
    emit_progress,
)
from chatbot.strategies.deep_agent.agents.base import Specialist, run_specialist
from chatbot.strategies.deep_agent.agents.researcher import build_researcher
from chatbot.strategies.deep_agent.agents.reviewer import build_reviewer
from chatbot.strategies.deep_agent.agents.writer import build_writer
from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan, StoredStep
from chatbot.strategies.deep_agent.planning import (
    DISCUSS_SYSTEM_PROMPT,
    PLAN_AGENT_ROSTER,
    PLANNING_SYSTEM_PROMPT,
    REVISE_SYSTEM_PROMPT,
    parse_plan_text,
    plan_hash_for,
    present_plan,
)
from chatbot.tools.interface import AccessMode, Tool
from chatbot.tools.skill_tool import SkillTool
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import (
    AgentInvocation,
    Plan,
    PlanRevision,
    PlanStep,
    Tokens,
    ValidationCheckpoint,
)
from chatbot.tracing.trace import now_iso
from chatbot.validation.plan import validate_plan

logger = logging.getLogger(__name__)

_AGENT = "deep_agent"
_LEAD = "lead"
_DEFAULT_SPECIALIST_STEP_LIMIT = 10

_SYNTHESIS_SYSTEM_PROMPT = """\
You are the lead agent of a deep-work team. Your team has finished executing
the plan the user approved. Synthesise ONE final answer for the user from the
step results you are given: address their original request directly, lead with
the outcome, and fold in the substance of the results — do not narrate the
process or mention the team unless a step's failure affects the answer.
"""

_LEAD_STEP_SYSTEM_PROMPT = """\
You are the lead agent of a deep-work team, executing one step of a plan the
user has approved yourself because it acts on an external system. Use the
tools you have been given to perform exactly the step's task — nothing beyond
it — and finish with a clear report of what you did and the outcome.
"""

_UNPLANNABLE_RESPONSE = (
    "I couldn't produce a workable plan for that request. "
    "Could you rephrase it or narrow it down?"
)
_LOST_PLAN_RESPONSE = (
    "I lost track of the plan we were discussing. Could you restate the request?"
)
_ALREADY_HANDLED_RESPONSE = (
    "That plan was already handled. Tell me what you'd like to do next."
)
_CANCELLED_RESPONSE = (
    "Okay, I've discarded that plan and taken no action. "
    "Let me know if there's anything else you'd like to do."
)
_REVISE_FAILED_RESPONSE = (
    "I couldn't turn that into a workable revision of the plan. The current "
    "plan is unchanged — could you restate the change you'd like?"
)
_EMPTY_PLAN_RESPONSE = (
    "The stored plan has no steps, so there's nothing to run. "
    "Please restate the request and I'll plan it again."
)


@dataclass
class _ExecutionState:
    """Mutable bookkeeping for one plan execution (private to a single turn)."""

    statuses: dict[int, str] = field(default_factory=dict)
    result_refs: dict[int, str] = field(default_factory=dict)
    results: dict[int, str] = field(default_factory=dict)
    failed_step: StoredStep | None = None
    failure_reason: str | None = None


class DeepAgentStrategy:
    def __init__(
        self,
        *,
        plan_store: PlanStore,
        llm_client: LLMClient,
        model_resolver: ModelResolver,
        pricing: Pricing,
        skill_registry: SkillRegistry,
        tool_registry: ToolRegistry,
        action_tools: Sequence[Tool] = (),
        execution_tools: Sequence[Tool] = (),
        specialist_step_limit: int = _DEFAULT_SPECIALIST_STEP_LIMIT,
    ) -> None:
        self._plans = plan_store
        self._llm = llm_client
        self._resolver = model_resolver
        self._pricing = pricing
        self._skills = skill_registry
        self._tools = tool_registry
        # WRITE-capable tools for "lead" steps only; the loop's write gate (and
        # plan approval) still governs whether they may actually run.
        self._action_tools = tuple(action_tools)
        # EXECUTE tools (the sandbox) for the writer's self-verify loop (K.1
        # revision) — kept apart from action_tools so the lead never runs code
        # and the writer never writes.
        self._execution_tools = tuple(execution_tools)
        self._step_limit = specialist_step_limit

    @property
    def name(self) -> str:
        return _AGENT

    def execute(self, context: StrategyContext) -> StrategyResult:
        # D10: the always-on tiers (strategy + org) are code-injected into
        # EVERY lead and specialist prompt, unconditionally — only the user
        # tier is on-demand (the skill tool the specialists carry). Recorded
        # once per request in the trace's skills_resolved block.
        always_on, skills_resolved = self._skills.resolve_always_on(self.name)
        context.trace.set_skills_resolved(skills_resolved)
        if context.pending_plan_id is None:
            return self._propose(context, always_on)
        return self._resume(context, context.pending_plan_id, always_on)

    # --- turn 1: plan + pause -------------------------------------------

    def _propose(self, context: StrategyContext, always_on: str) -> StrategyResult:
        result = self._lead_call(
            context,
            purpose="plan_generation",
            system=_with_always_on(PLANNING_SYSTEM_PROMPT, always_on),
            messages=list(context.conversation_history),
        )
        try:
            parsed = parse_plan_text(result.text)
        except ValueError as exc:
            # LLM output failed the parse boundary: record it as a halted plan
            # checkpoint and fail the turn honestly — nothing is stored.
            context.trace.add_validation(
                ValidationCheckpoint(
                    stage="plan",
                    result="fail",
                    checks=("parseable",),
                    findings=(str(exc),),
                    halted=True,
                    at=now_iso(),
                )
            )
            self._audit_cross_refs(context)
            return StrategyResult(response=_UNPLANNABLE_RESPONSE)

        checkpoint = validate_plan(
            steps=parsed.steps, registered_agents=PLAN_AGENT_ROSTER, at=now_iso()
        )
        context.trace.add_validation(checkpoint)
        if checkpoint.halted:
            self._audit_cross_refs(context)
            return StrategyResult(response=_UNPLANNABLE_RESPONSE)

        # Lean model (D15): a proposed/refined plan is a working draft — no
        # content hash is stored until approval. The hash is computed once, at
        # approval, as the fingerprint of exactly what will execute. The trace
        # still shows a content hash every turn (see _trace_plan).
        plan = StoredPlan(
            plan_id=f"plan-{uuid.uuid4()}",
            conversation_id=context.conversation_id,
            status="proposed",
            summary=parsed.summary,
            created_at_turn=_turn_number(context.conversation_history),
            steps=parsed.steps,
        )
        self._plans.save(plan)
        context.trace.set_plan(
            self._trace_plan(
                plan,
                status="proposed",
                phase=DeepAgentPhase.AWAITING_CONFIRMATION.value,
                confirmed_at_turn=None,
                approved_version=None,
            )
        )
        self._emit(context, PROGRESS_PLAN_PROPOSED, detail=plan.summary)
        self._audit_cross_refs(context)
        return StrategyResult(
            response=present_plan(plan.summary, plan.steps),
            next_state=conversation_state_for_phase(
                DeepAgentPhase.AWAITING_CONFIRMATION
            ),
            pending_plan_id=plan.plan_id,
        )

    # --- turn 2+: the plan-refinement dialogue (D15) ---------------------

    def _resume(
        self, context: StrategyContext, plan_id: str, always_on: str
    ) -> StrategyResult:
        """Handle one turn of the confirmation dialogue for a paused plan.

        The user's intent is a STRUCTURED signal (an explicit UI action), never
        inferred from the message text — so the write gate is deterministic:
        only APPROVE reaches ``open_write_gate()``. A missing intent defaults to
        SUGGEST_CHANGES (never APPROVE), so no message can silently execute.
        """
        plan = self._plans.get(plan_id)
        if plan is None:
            # the conversation points at a plan we can't load: fail back to IDLE
            # rather than wedging it in AWAITING_INPUT forever.
            self._audit_cross_refs(context)
            return StrategyResult(
                response=_LOST_PLAN_RESPONSE, next_state=ConversationState.IDLE
            )
        if plan.status != "proposed":
            # a plan resumed after it was already approved/cancelled (e.g. a crash
            # left the pending id behind) must NOT re-execute — writes may already
            # have happened.
            terminal_phase = (
                DeepAgentPhase.CANCELLED
                if plan.status == "cancelled"
                else DeepAgentPhase.COMPLETE
            )
            context.trace.set_plan(
                self._trace_plan(
                    plan,
                    status=plan.status,
                    phase=terminal_phase.value,
                    confirmed_at_turn=plan.approved_at_turn,
                    approved_version=(
                        plan.version if plan.status == "approved" else None
                    ),
                )
            )
            self._audit_cross_refs(context)
            return StrategyResult(
                response=_ALREADY_HANDLED_RESPONSE,
                next_state=ConversationState.IDLE,
            )

        intent = context.approval_intent or ApprovalIntent.SUGGEST_CHANGES
        if intent is ApprovalIntent.CANCEL:
            return self._cancel(context, plan)
        if intent is ApprovalIntent.ASK:
            return self._discuss(context, plan, always_on)
        if intent is ApprovalIntent.SUGGEST_CHANGES:
            return self._revise(context, plan, always_on)
        if intent is ApprovalIntent.APPROVE:
            return self._approve_and_execute(context, plan, always_on)
        # Fail SAFE, never fail OPEN: APPROVE is matched explicitly, so a new or
        # unrecognised intent halts the turn (the pipeline's handler writes the
        # trace) instead of falling through and opening the write gate.
        assert_never(intent)

    def _cancel(
        self, context: StrategyContext, plan: StoredPlan
    ) -> StrategyResult:
        """Discard a proposed plan: no LLM call, no writes, back to IDLE."""
        self._plans.save(replace(plan, status="cancelled"))
        context.trace.set_plan(
            self._trace_plan(
                plan,
                status="cancelled",
                phase=DeepAgentPhase.CANCELLED.value,
                confirmed_at_turn=None,
                approved_version=None,
            )
        )
        self._emit(context, PROGRESS_PLAN_CANCELLED, detail=plan.summary)
        self._audit_cross_refs(context)
        return StrategyResult(
            response=_CANCELLED_RESPONSE,
            next_state=conversation_state_for_phase(DeepAgentPhase.CANCELLED),
            pending_plan_id=None,
        )

    def _discuss(
        self, context: StrategyContext, plan: StoredPlan, always_on: str
    ) -> StrategyResult:
        """Answer a question about the plan; the plan is unchanged and stays paused."""
        result = self._lead_call(
            context,
            purpose="plan_discussion",
            system=_with_always_on(DISCUSS_SYSTEM_PROMPT, always_on),
            messages=list(context.conversation_history),
        )
        # re-record the (unchanged) paused plan so this turn's trace is complete
        context.trace.set_plan(
            self._trace_plan(
                plan,
                status="proposed",
                phase=DeepAgentPhase.AWAITING_CONFIRMATION.value,
                confirmed_at_turn=None,
                approved_version=None,
            )
        )
        self._audit_cross_refs(context)
        return StrategyResult(
            response=result.text,
            next_state=conversation_state_for_phase(
                DeepAgentPhase.AWAITING_CONFIRMATION
            ),
            pending_plan_id=plan.plan_id,
        )

    def _revise(
        self, context: StrategyContext, plan: StoredPlan, always_on: str
    ) -> StrategyResult:
        """Revise the plan in place per the user's change, then re-pause.

        Lean model (D15): the revision mutates the same plan (id and status
        unchanged — still ``proposed``); no version bump, no stored hash. The
        write gate stays closed — a revised plan must be approved like any other.
        """
        result = self._lead_call(
            context,
            purpose="plan_revision",
            system=_with_always_on(REVISE_SYSTEM_PROMPT, always_on),
            messages=list(context.conversation_history),
        )
        try:
            parsed = parse_plan_text(result.text)
        except ValueError as exc:
            context.trace.add_validation(
                ValidationCheckpoint(
                    stage="plan",
                    result="fail",
                    checks=("parseable",),
                    findings=(str(exc),),
                    halted=True,
                    at=now_iso(),
                )
            )
            return self._revision_failed(context, plan)

        checkpoint = validate_plan(
            steps=parsed.steps, registered_agents=PLAN_AGENT_ROSTER, at=now_iso()
        )
        context.trace.add_validation(checkpoint)
        if checkpoint.halted:
            return self._revision_failed(context, plan)

        revised = replace(plan, summary=parsed.summary, steps=parsed.steps)
        self._plans.save(revised)
        context.trace.set_plan(
            self._trace_plan(
                revised,
                status="proposed",
                phase=DeepAgentPhase.AWAITING_CONFIRMATION.value,
                confirmed_at_turn=None,
                approved_version=None,
                origin="revised",
                change=context.user_message,
            )
        )
        self._emit(context, PROGRESS_PLAN_REVISED, detail=revised.summary)
        self._audit_cross_refs(context)
        return StrategyResult(
            response=present_plan(revised.summary, revised.steps),
            next_state=conversation_state_for_phase(
                DeepAgentPhase.AWAITING_CONFIRMATION
            ),
            pending_plan_id=revised.plan_id,
        )

    def _revision_failed(
        self, context: StrategyContext, plan: StoredPlan
    ) -> StrategyResult:
        """A revision that didn't parse/validate: keep the current plan, re-pause."""
        # record the (unchanged) paused plan so this turn's trace is complete —
        # every re-pause path carries a plan block with a content hash.
        context.trace.set_plan(
            self._trace_plan(
                plan,
                status="proposed",
                phase=DeepAgentPhase.AWAITING_CONFIRMATION.value,
                confirmed_at_turn=None,
                approved_version=None,
            )
        )
        self._audit_cross_refs(context)
        return StrategyResult(
            response=_REVISE_FAILED_RESPONSE,
            next_state=conversation_state_for_phase(
                DeepAgentPhase.AWAITING_CONFIRMATION
            ),
            pending_plan_id=plan.plan_id,
        )

    def _approve_and_execute(
        self, context: StrategyContext, plan: StoredPlan, always_on: str
    ) -> StrategyResult:
        if not plan.steps:
            # a step-less plan (a hand-edited/pre-4e file) has nothing to run:
            # halt honestly rather than open the gate over an empty plan.
            context.trace.add_validation(
                ValidationCheckpoint(
                    stage="plan",
                    result="fail",
                    checks=("plan_has_steps",),
                    findings=(f"stored plan {plan.plan_id} has no steps",),
                    halted=True,
                    at=now_iso(),
                )
            )
            # record the plan we refused to approve so the turn's trace shows it
            context.trace.set_plan(
                self._trace_plan(
                    plan,
                    status="proposed",
                    phase=DeepAgentPhase.AWAITING_CONFIRMATION.value,
                    confirmed_at_turn=None,
                    approved_version=None,
                )
            )
            self._audit_cross_refs(context)
            return StrategyResult(
                response=_EMPTY_PLAN_RESPONSE, next_state=ConversationState.IDLE
            )

        turn = _turn_number(context.conversation_history)
        # Lean model (D15): the content hash is computed ONCE, here — the
        # fingerprint of exactly what will execute, recorded on the approved plan.
        approved = replace(
            plan,
            status="approved",
            approved_at_turn=turn,
            plan_hash=plan_hash_for(plan.summary, plan.steps),
        )
        self._plans.save(approved)
        # Decision K: human approval is what authorises external writes — the
        # gate opens here and only here, after the explicit APPROVE intent flips
        # the plan to approved, and lasts for this request's builder only.
        context.trace.open_write_gate()
        self._emit(context, PROGRESS_PLAN_APPROVED, detail=approved.summary)

        state = self._execute_steps(context, approved, always_on)

        if state.failed_step is None:
            context.trace.set_plan(
                self._trace_plan(
                    approved,
                    status="approved",
                    phase=DeepAgentPhase.SYNTHESISING.value,
                    confirmed_at_turn=turn,
                    approved_version=approved.version,
                    state=state,
                )
            )
            self._emit(context, PROGRESS_SYNTHESISING)
            # NOTE: if the synthesis call raises (an LLM failure, allowed to
            # propagate), the final set_plan/cross-ref audit below are skipped —
            # accepted: the SYNTHESISING-phase plan snapshot is already recorded
            # and the pipeline's trace-on-failure handler owns the rest.
            response = self._synthesise(context, approved, state, always_on)
            phase = DeepAgentPhase.COMPLETE
            final_status = "complete"
        else:
            response = (
                f"I couldn't complete the plan: step {state.failed_step.id} "
                f"({state.failed_step.agent}) failed — {state.failure_reason}. "
                "The remaining steps were not run."
            )
            phase = DeepAgentPhase.FAILED
            final_status = "failed"

        context.trace.set_plan(
            self._trace_plan(
                approved,
                status=final_status,
                phase=phase.value,
                confirmed_at_turn=turn,
                approved_version=approved.version,
                state=state,
            )
        )
        self._audit_actions(context, approved)
        self._audit_cross_refs(context)
        self._emit(context, PROGRESS_DONE, detail=final_status)
        return StrategyResult(
            response=response,
            next_state=conversation_state_for_phase(phase),
            pending_plan_id=None,
        )

    def _execute_steps(
        self, context: StrategyContext, plan: StoredPlan, always_on: str
    ) -> _ExecutionState:
        """Delegate each step in dependency order; stop at a required failure."""
        state = _ExecutionState()
        for step in _topological_order(plan.steps):
            if state.failed_step is not None:
                state.statuses[step.id] = "not_run"
                continue
            if any(
                state.statuses.get(dep) != "complete" for dep in step.depends_on
            ):
                state.statuses[step.id] = "not_run"
                if step.required:
                    state.failed_step = step
                    state.failure_reason = "a step it depends on did not complete"
                continue

            specialist = self._specialist_for(
                step.agent, context.user_id, always_on
            )
            self._emit(
                context, PROGRESS_STEP_STARTED, step_id=step.id, agent=step.agent
            )
            result = run_specialist(
                specialist,
                task=_task_with_context(step, state.results),
                purpose="step_execution",
                llm=self._llm,
                resolver=self._resolver,
                pricing=self._pricing,
                builder=context.trace,
                step_id=step.id,
            )
            state.result_refs[step.id] = context.trace.add_blob(
                f"step-{step.id}-result",
                {"agent": step.agent, "outcome": result.outcome, "text": result.text},
            )
            self._emit(
                context,
                PROGRESS_STEP_FINISHED,
                step_id=step.id,
                agent=step.agent,
                detail=result.outcome,
            )
            if result.outcome == "completed":
                state.statuses[step.id] = "complete"
                state.results[step.id] = result.text
            else:
                state.statuses[step.id] = "failed"
                if step.required:
                    state.failed_step = step
                    state.failure_reason = (
                        f"the {step.agent} ended with outcome {result.outcome!r}"
                    )
        return state

    def _synthesise(
        self,
        context: StrategyContext,
        plan: StoredPlan,
        state: _ExecutionState,
        always_on: str,
    ) -> str:
        lines = [
            "The user's original request:",
            context.user_message,
            "",
            f"The approved plan ({plan.summary}) has been executed. Step results:",
        ]
        for step in plan.steps:
            if step.id in state.results:
                lines.append(f"--- step {step.id} ({step.agent}): {step.task}")
                lines.append(state.results[step.id])
        result = self._lead_call(
            context,
            purpose="synthesis",
            system=_with_always_on(_SYNTHESIS_SYSTEM_PROMPT, always_on),
            messages=[{"role": "user", "content": "\n".join(lines)}],
        )
        return result.text

    # --- lead LLM + trace plumbing ---------------------------------------

    def _lead_call(
        self,
        context: StrategyContext,
        *,
        purpose: str,
        system: str,
        messages: list[dict[str, Any]],
    ) -> LLMResult:
        """One lead LLM call, recorded with its own AgentInvocation.

        Mirrors ``run_specialist``'s contract: a client failure propagates to
        the pipeline's trace-on-failure handler, but an ``outcome="error"``
        invocation is recorded first so the delegation trail shows the lead's
        call died.
        """
        model = self._resolver.resolve(_AGENT)
        started_at = now_iso()
        try:
            result = self._llm.complete(
                model=model.model_id, messages=messages, system=system
            )
        except Exception:
            context.trace.record_agent_invocation(
                AgentInvocation(
                    agent=_LEAD,
                    purpose=purpose,
                    step_id=None,
                    started_at=started_at,
                    ended_at=now_iso(),
                    outcome="error",
                )
            )
            raise
        ref = context.trace.record_llm_call_with_blob(
            agent=_LEAD,
            model=result.model,
            model_source=model.source,
            system_prompt_hash=hash_text(system),
            input_messages_hash=hash_text(
                json.dumps(messages, sort_keys=True, default=str)
            ),
            stop_reason=result.stop_reason,
            tokens=Tokens(input=result.input_tokens, output=result.output_tokens),
            latency_ms=result.latency_ms,
            temperature=result.temperature,
            output_summary=summarise(result.text),
            output_content={"response": result.text},
        )
        # price by the configured id (the pricing-table key), not the API echo
        context.trace.add_cost(
            self._pricing.cost_for(
                model.model_id, result.input_tokens, result.output_tokens
            )
        )
        context.trace.record_agent_invocation(
            AgentInvocation(
                agent=_LEAD,
                purpose=purpose,
                step_id=None,
                started_at=started_at,
                ended_at=now_iso(),
                outcome="success",
                llm_call_refs=(ref,),
            )
        )
        return result

    def _specialist_for(
        self, agent: str, user_id: str, always_on: str
    ) -> Specialist:
        if agent == "researcher":
            specialist = build_researcher(
                tools=self._read_tools(user_id), step_limit=self._step_limit
            )
        elif agent == "writer":
            specialist = build_writer(
                tools=self._execution_tools, step_limit=self._step_limit
            )
        elif agent == "reviewer":
            specialist = build_reviewer(
                tools=self._read_tools(user_id), step_limit=self._step_limit
            )
        elif agent == _LEAD:
            # lead steps are the external-action seam: read tools plus the
            # injected WRITE tools, still behind the loop's write gate.
            specialist = Specialist(
                name=_LEAD,
                system_prompt=_LEAD_STEP_SYSTEM_PROMPT,
                tools=self._read_tools(user_id) + self._action_tools,
                step_limit=self._step_limit,
            )
        else:
            # unreachable: validate_plan halted any plan naming an unknown agent
            raise ValueError(f"plan step references unknown agent {agent!r}")
        # D10: the always-on tiers ride along on every specialist prompt too.
        return replace(
            specialist,
            system_prompt=_with_always_on(specialist.system_prompt, always_on),
        )

    def _read_tools(self, user_id: str) -> tuple[Tool, ...]:
        """The read-only toolset for specialists: user skills + READ registry tools."""
        tools: list[Tool] = [SkillTool(registry=self._skills, user_id=user_id)]
        tools.extend(
            tool
            for name in self._tools.list_names()
            if (tool := self._tools.get(name)) is not None
            and tool.access_mode is AccessMode.READ
        )
        return tuple(tools)

    def _trace_plan(
        self,
        plan: StoredPlan,
        *,
        status: str,
        phase: str,
        confirmed_at_turn: int | None,
        approved_version: int | None,
        origin: str = "generated",
        change: str | None = None,
        state: _ExecutionState | None = None,
    ) -> Plan:
        statuses: Mapping[int, str] = state.statuses if state else {}
        result_refs: Mapping[int, str | None] = state.result_refs if state else {}
        # Lean model (D15): the trace's hash is computed from the CURRENT plan
        # content, not a stored field (which is empty until approval). So every
        # turn's trace carries a real content hash and invariant #5 holds
        # (current_plan_hash == revisions[approved_version-1].plan_hash).
        content_hash = plan_hash_for(plan.summary, plan.steps)
        return Plan(
            plan_id=plan.plan_id,
            plan_origin="free_planned",
            workflow_id=None,
            current_plan_hash=content_hash,
            status=status,
            phase=phase,
            created_at_turn=plan.created_at_turn,
            confirmed_at_turn=confirmed_at_turn,
            revisions=(
                PlanRevision(
                    version=plan.version,
                    plan_hash=content_hash,
                    created_at_turn=plan.created_at_turn,
                    origin=origin,
                    change=change,
                ),
            ),
            approved_version=approved_version,
            steps=tuple(
                PlanStep(
                    id=step.id,
                    agent=step.agent,
                    task=step.task,
                    required=step.required,
                    depends_on=step.depends_on,
                    status=statuses.get(step.id, "pending"),
                    result_ref=result_refs.get(step.id),
                )
                for step in plan.steps
            ),
        )

    def _audit_actions(self, context: StrategyContext, plan: StoredPlan) -> None:
        """Record the ``action`` checkpoint: were all writes plan-authorised?

        Runs on every execution turn (the only turn writes can occur). With no
        writes the result is an explicit ``not_applicable`` — an auditor can
        tell "checked, nothing written" from "never checked". With writes, each
        recorded ActionTaken must carry a ``step_id`` that is a step of the
        approved plan. Non-halting: the write already happened; the checkpoint
        is the audit, not the gate (the gate is Decision K's, upstream).
        """
        actions = context.trace.actions_taken
        step_ids = {step.id for step in plan.steps}
        findings = tuple(
            f"action {action.system!r}/{action.operation!r} on "
            f"{action.target!r} is not authorised by any approved plan step "
            f"(step_id={action.step_id!r})"
            for action in actions
            if action.step_id not in step_ids
        )
        if findings:
            logger.warning("unauthorised actions in trace: %s", "; ".join(findings))
        if not actions:
            result = "not_applicable"
            note = "no external writes were performed this turn"
        else:
            result = "pass" if not findings else "fail"
            note = None
        context.trace.add_validation(
            ValidationCheckpoint(
                stage="action",
                result=result,
                checks=("actions_match_approved_steps",),
                findings=findings,
                halted=False,
                note=note,
                at=now_iso(),
            )
        )

    def _emit(
        self,
        context: StrategyContext,
        kind: str,
        *,
        step_id: int | None = None,
        agent: str | None = None,
        detail: str | None = None,
    ) -> None:
        """Fire a progress milestone, if a sink is attached (D14-c).

        Fire-and-forget: a missing sink is the common case (CLI/tests), and a
        raising or misbehaving callback must never break or block the run — the
        milestone is a courtesy for the UI, never part of the agent's logic.
        """
        emit_progress(
            context.on_progress,
            ProgressEvent(kind=kind, step_id=step_id, agent=agent, detail=detail),
        )

    def _audit_cross_refs(self, context: StrategyContext) -> None:
        """Record the pre-finalise ref audit (non-raising; PRD §15 posture)."""
        problems = tuple(context.trace.validate_cross_refs())
        if problems:
            logger.warning("trace cross-ref problems: %s", "; ".join(problems))
        context.trace.add_validation(
            ValidationCheckpoint(
                stage="cross_refs",
                result="pass" if not problems else "fail",
                checks=(
                    "agent_invocation_refs_resolve",
                    "action_tool_call_refs_resolve",
                ),
                findings=problems,
                halted=False,
                note="lead pre-finalise trace ref audit",
                at=now_iso(),
            )
        )


def _with_always_on(role_prompt: str, always_on: str) -> str:
    """Compose a role prompt with the always-on skill tiers (D10).

    Role prompt FIRST — the offline fake recognises lead calls by the role
    prompt's prefix, and the role framing should lead — with the strategy +
    org tiers appended so their guardrails apply to every deep-path prompt.
    """
    return f"{role_prompt}\n\n{always_on}" if always_on else role_prompt


def _topological_order(steps: tuple[StoredStep, ...]) -> tuple[StoredStep, ...]:
    """Dependency order, ascending id among the ready (Kahn). Validation has
    already rejected cycles; if one slips through anyway, its members are
    appended in id order and degrade to ``not_run`` (their deps never complete).
    """
    by_id = {step.id: step for step in steps}
    ordered: list[StoredStep] = []
    placed: set[int] = set()
    remaining = sorted(by_id, key=lambda step_id: step_id)
    while remaining:
        ready = [
            step_id
            for step_id in remaining
            if all(
                dep in placed or dep not in by_id
                for dep in by_id[step_id].depends_on
            )
        ]
        if not ready:  # defensive: a cycle — append the rest in id order
            ordered.extend(by_id[step_id] for step_id in remaining)
            break
        ordered.append(by_id[ready[0]])
        placed.add(ready[0])
        remaining.remove(ready[0])
    return tuple(ordered)


def _task_with_context(step: StoredStep, results: Mapping[int, str]) -> str:
    """The step's task plus the results of the steps it depends on."""
    parts = [step.task]
    for dep in step.depends_on:
        if dep in results:
            parts.append(f"\nResult of step {dep}:\n{results[dep]}")
    return "\n".join(parts)


def _turn_number(history: Sequence[dict[str, Any]]) -> int:
    """1-based turn number = count of user messages (the current one included)."""
    return sum(1 for m in history if m.get("role") == "user")
