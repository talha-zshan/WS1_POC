"""The pipeline — the request entry point that orchestrates the whole flow.

    load conversation → start trace → validate → route → dispatch → respond
                                          │
                                          └── one trace written on EVERY path,
                                              success or failure (PRD §15)

The pipeline OWNS the per-request trace. It finalises and stores the trace
unconditionally (including when a strategy raises), so the "one trace per
request, even on failure" invariant holds via a single top-level handler rather
than being each strategy's responsibility.

Designed as a channel adapter: ``process`` takes ``message + conversation_id``
(+ principal/attachments/channel), so the front-end is swappable (PRD §3.4).
"""
from __future__ import annotations

import contextlib
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from chatbot.core.conversation import Conversation
from chatbot.core.conversation_agent import ConversationAgent
from chatbot.core.dispatcher import Dispatcher
from chatbot.core.router import RouteDecision, Router
from chatbot.core.state import ConversationState
from chatbot.strategies.base import ApprovalIntent, ProgressSink, StrategyContext
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import (
    Attachment,
    Outcome,
    Principal,
    Routing,
)
from chatbot.tracing.store import TraceStore
from chatbot.tracing.trace import TraceBuilder, now_iso, zero_cost

if TYPE_CHECKING:
    from chatbot.models.client import LLMClient
    from chatbot.models.pricing import Pricing
    from chatbot.models.resolver import ModelResolver
    from chatbot.skills.registry import SkillRegistry
    from chatbot.tools.interface import Tool
    from chatbot.tools.jira_source import JiraSource

logger = logging.getLogger(__name__)

_SECRET_PATTERN = re.compile(r"sk-ant-[A-Za-z0-9_-]+")

_BUSY_RESPONSE = (
    "I'm still working on your previous request. "
    "Please wait for it to finish."
)
_ERROR_RESPONSE = "Sorry — something went wrong handling your request."
_CLARIFY_RESPONSE = (
    "I want to make sure I help with the right thing — could you say a bit more "
    "about what you're asking for?"
)


@dataclass(frozen=True)
class PipelineResult:
    response: str
    trace_id: str


class PipelineSettings(Protocol):
    conversations_dir: Path
    plans_dir: Path
    traces_dir: Path
    attachment_max_bytes: int
    anthropic_api_key: str
    user_skills_dir: Path
    low_confidence_threshold: float


class Pipeline:
    def __init__(
        self,
        *,
        conversation_agent: ConversationAgent,
        router: Router,
        dispatcher: Dispatcher,
        trace_store: TraceStore,
        pricing: Pricing,
        max_attachment_bytes: int,
    ) -> None:
        self._agent = conversation_agent
        self._router = router
        self._dispatcher = dispatcher
        self._trace_store = trace_store
        self._pricing = pricing
        self._max_attachment_bytes = max_attachment_bytes

    def process(
        self,
        *,
        conversation_id: str,
        message: str,
        principal: Principal,
        attachments: Sequence[Mapping[str, Any]] = (),
        channel: str = "api",
        on_progress: ProgressSink | None = None,
        approval_intent: ApprovalIntent | None = None,
    ) -> PipelineResult:
        conversation = self._agent.load(conversation_id)
        builder = TraceBuilder.start(
            conversation_id=conversation_id,
            turn_number=conversation.next_turn_number,
            input_text=message,
            principal=principal,
            attachments=_trace_attachments(attachments),
            channel=channel,
        )

        builder.set_cost(zero_cost())  # default; a strategy may override later

        response = _ERROR_RESPONSE
        try:
            response = self._run(
                builder,
                conversation,
                message,
                attachments,
                principal,
                on_progress,
                approval_intent,
            )
        except Exception as exc:  # top-level handler: a trace is still written
            response = _ERROR_RESPONSE
            builder.set_outcome(
                Outcome(
                    status="failure",
                    final_output_summary="unhandled error",
                    final_output_ref=None,
                    human_facing_response_hash=hash_text(response),
                    error=_safe_error(exc),
                )
            )
            self._reset_to_idle(conversation_id)

        # Finalise + persist, guarded: an audit-write failure must never crash the
        # caller or lose the already-computed response.
        trace_id = builder.trace_id
        try:
            trace = builder.finalise()
            self._trace_store.write(trace, builder.blobs)
            trace_id = trace.trace_id
        except Exception:
            logger.exception("failed to finalise/write trace %s", builder.trace_id)
        return PipelineResult(response=response, trace_id=trace_id)

    def _run(
        self,
        builder: TraceBuilder,
        conversation: Conversation,
        message: str,
        attachments: Sequence[Mapping[str, Any]],
        principal: Principal,
        on_progress: ProgressSink | None = None,
        approval_intent: ApprovalIntent | None = None,
    ) -> str:
        from chatbot.validation.input import validate_input
        from chatbot.validation.route import validate_route

        checkpoint = validate_input(
            input_text=message,
            attachments=attachments,
            max_attachment_bytes=self._max_attachment_bytes,
            at=now_iso(),
        )
        builder.add_validation(checkpoint)
        if checkpoint.halted:
            reason = "; ".join(checkpoint.findings)
            response = f"I couldn't process that input: {reason}"
            builder.set_outcome(
                Outcome(
                    status="failure",
                    final_output_summary="input validation failed",
                    final_output_ref=None,
                    human_facing_response_hash=hash_text(response),
                    error=reason,
                )
            )
            return response

        conversation = self._agent.record_user_message(conversation, message)
        decision = self._router.route(
            conversation, message=message, has_attachments=bool(attachments)
        )
        builder.set_routing(_to_routing(decision))
        # F4: price the classifier call (cost-only) before any early return, so
        # the Haiku cost lands in the trace even when nothing is dispatched.
        self._record_classifier_cost(builder, decision)

        if not decision.accepted:
            self._agent.save(conversation)
            builder.set_outcome(
                Outcome(
                    status="rejected",
                    final_output_summary="request rejected: conversation busy",
                    final_output_ref=None,
                    human_facing_response_hash=hash_text(_BUSY_RESPONSE),
                    error=None,
                )
            )
            return _BUSY_RESPONSE

        # F3: non-dispatching decisions are handled BEFORE the strategy_name guard
        # (both have accepted=True, strategy_name=None).
        if decision.route_label == "clarification":
            return self._respond_without_strategy(
                builder, conversation, _CLARIFY_RESPONSE, "clarification requested"
            )

        strategy_name = decision.strategy_name
        if strategy_name is None:
            raise ValueError("router accepted the request but named no strategy")

        route_check = validate_route(
            strategy_name=strategy_name,
            has_attachments=bool(attachments),
            at=now_iso(),
        )
        builder.add_validation(route_check)
        if route_check.halted:
            self._agent.save(conversation)
            reason = "; ".join(route_check.findings)
            response = f"I couldn't route that request: {reason}"
            builder.set_outcome(
                Outcome(
                    status="failure",
                    final_output_summary="route validation failed",
                    final_output_ref=None,
                    human_facing_response_hash=hash_text(response),
                    error=reason,
                )
            )
            return response

        conversation = self._agent.begin_strategy(conversation, strategy_name)
        # persist the user message + BUSY before dispatch, so an error mid-strategy
        # does not lose the user's message from the conversation history
        self._agent.save(conversation)
        context = StrategyContext(
            conversation_id=conversation.conversation_id,
            user_message=message,
            conversation_history=_history_dicts(conversation),
            attachments=tuple(dict(a) for a in attachments),
            user_id=principal.user_id,
            trace=builder,
            # carry the conversation's pending plan so a continuation turn resumes
            # it; None for a fresh request (begin_strategy does not touch it).
            pending_plan_id=conversation.pending_plan_id,
            on_progress=on_progress,
            # the user's approve/refine/ask/cancel choice for a paused plan (D15);
            # None on a fresh request and for fast/react, which ignore it.
            approval_intent=approval_intent,
        )
        result = self._dispatcher.dispatch(strategy_name, context)

        conversation = self._agent.record_response(
            conversation,
            result.response,
            state=result.next_state,
            pending_plan_id=result.pending_plan_id,
        )
        self._agent.save(conversation)

        ref = builder.add_blob("final", {"response": result.response})
        builder.set_outcome(
            Outcome(
                status="success",
                final_output_summary=summarise(result.response),
                final_output_ref=ref,
                human_facing_response_hash=hash_text(result.response),
                error=None,
            )
        )
        return result.response

    def _record_classifier_cost(
        self, builder: TraceBuilder, decision: RouteDecision
    ) -> None:
        """Accumulate the router classifier's token cost (no dispatch needed)."""
        if decision.classifier_model is None:
            return
        builder.add_cost(
            self._pricing.cost_for(
                decision.classifier_model,
                decision.classifier_input_tokens,
                decision.classifier_output_tokens,
            )
        )

    def _respond_without_strategy(
        self,
        builder: TraceBuilder,
        conversation: Conversation,
        response: str,
        summary: str,
    ) -> str:
        """A completed turn that dispatches no strategy (clarification).

        The conversation stays IDLE (no work began); the user message AND this
        assistant reply are both recorded so the next turn has full context.
        """
        conversation = self._agent.record_response(
            conversation, response, state=ConversationState.IDLE
        )
        self._agent.save(conversation)
        builder.set_outcome(
            Outcome(
                status="success",
                final_output_summary=summary,
                final_output_ref=None,
                human_facing_response_hash=hash_text(response),
                error=None,
            )
        )
        return response

    def _reset_to_idle(self, conversation_id: str) -> None:
        # best effort; reload so the user message persisted before dispatch is kept
        with contextlib.suppress(Exception):
            conversation = self._agent.load(conversation_id)
            self._agent.save(self._agent.to_idle(conversation))


def build_pipeline(
    settings: PipelineSettings,
    *,
    llm_client: LLMClient | None = None,
    model_resolver: ModelResolver | None = None,
    pricing: Pricing | None = None,
    skill_registry: SkillRegistry | None = None,
    live_external_tools: bool = False,
    jira_source: JiraSource | None = None,
) -> Pipeline:
    """Wire the production pipeline from settings, registering spine strategies.

    The fast-path collaborators are injectable so tests can supply a fake LLM
    client (offline, deterministic) instead of the real Anthropic SDK. In
    production they default to the config-driven resolver/pricing, a real
    Anthropic client built from ``settings.anthropic_api_key``, and a skill
    registry over the LOCAL user-skill store at ``settings.user_skills_dir``
    (Decision A).

    ``live_external_tools=True`` is the flagship switch: it spawns WS1's own
    GitHub MCP server (fails fast without the PAT), registers the GitHub READ
    tool, hands the writer the Docker sandbox (its self-verify loop, K.1
    revision), and hands the lead the three gated GitHub write tools. Off by
    default: units and the plain CLI stay fully offline.
    """
    from chatbot.core.classifier import RouteClassifier
    from chatbot.core.conversation_store import ConversationStore
    from chatbot.core.registries import StrategyRegistry, ToolRegistry
    from chatbot.models.client import AnthropicLLMClient
    from chatbot.models.pricing import Pricing as _Pricing
    from chatbot.models.resolver import ModelResolver as _ModelResolver
    from chatbot.skills.registry import SkillRegistry as _SkillRegistry
    from chatbot.skills.store_interface import LocalSkillStore
    from chatbot.strategies.deep_agent.plan_store import PlanStore
    from chatbot.strategies.deep_agent.strategy import DeepAgentStrategy
    from chatbot.strategies.fast.strategy import FastStrategy
    from chatbot.strategies.react.strategy import ReactStrategy
    from chatbot.tools.jira_stub import JiraSearchIssuesStub

    resolver = model_resolver or _ModelResolver.from_file()
    price_table = pricing or _Pricing.from_file()
    client = llm_client or AnthropicLLMClient(api_key=settings.anthropic_api_key)
    skills = skill_registry or _SkillRegistry.with_defaults(
        LocalSkillStore(settings.user_skills_dir)
    )

    classifier_model = resolver.system_default
    router = Router(
        classifier=RouteClassifier(llm_client=client, model_id=classifier_model),
        classifier_model_id=classifier_model,
        low_confidence_threshold=settings.low_confidence_threshold,
    )

    tools = ToolRegistry()
    # The Jira read tool and the web board share ONE source (Decision D14).
    # jira_source is the configured source (real when set up, else the stub);
    # None -> the tool's own default (the canned stub), keeping units/CLI offline.
    tools.register(JiraSearchIssuesStub(source=jira_source))

    action_tools: tuple[Tool, ...] = ()
    execution_tools: tuple[Tool, ...] = ()
    if live_external_tools:
        from chatbot.core.live_tools import (
            build_live_action_tools,
            build_live_execution_tools,
            build_live_read_tools,
        )
        from chatbot.tools.github_mcp import build_github_mcp_client

        # Deliberately not closed here: the client lives for the process's
        # lifetime and its loop runs on a daemon thread (no block on exit). A
        # per-request open/close would re-spawn the docker MCP server each call.
        github_client = build_github_mcp_client()
        for tool in build_live_read_tools(github_client):
            tools.register(tool)
        action_tools = build_live_action_tools(github_client)
        execution_tools = build_live_execution_tools()

    registry = StrategyRegistry()
    registry.register(
        FastStrategy(
            llm_client=client,
            model_resolver=resolver,
            pricing=price_table,
            skill_registry=skills,
        )
    )
    registry.register(
        ReactStrategy(
            llm_client=client,
            model_resolver=resolver,
            pricing=price_table,
            skill_registry=skills,
            tool_registry=tools,
        )
    )
    # block 4e: the real lead — plans on opus (strategy default), pauses for
    # approval, then delegates to the sonnet specialists. It owns the plan
    # store. action_tools / execution_tools stay () unless live_external_tools
    # wired the gated GitHub writes + sandbox above (flagship block).
    registry.register(
        DeepAgentStrategy(
            plan_store=PlanStore(settings.plans_dir),
            llm_client=client,
            model_resolver=resolver,
            pricing=price_table,
            skill_registry=skills,
            tool_registry=tools,
            action_tools=action_tools,
            execution_tools=execution_tools,
        )
    )
    return Pipeline(
        conversation_agent=ConversationAgent(ConversationStore(settings.conversations_dir)),
        router=router,
        dispatcher=Dispatcher(registry),
        trace_store=TraceStore(settings.traces_dir),
        pricing=price_table,
        max_attachment_bytes=settings.attachment_max_bytes,
    )


def _to_routing(decision: RouteDecision) -> Routing:
    # F2: record the authoritative route_label (so deep/clarification log what was
    # decided, not "rejected"); fall back to strategy_name then "rejected".
    return Routing(
        decision=decision.route_label or decision.strategy_name or "rejected",
        reason=decision.reason,
        confidence=decision.confidence,
        method=decision.method,
        classifier_model=decision.classifier_model,
        alternatives_considered=decision.alternatives,
        deterministic_override=decision.deterministic_override,
        low_confidence_action=decision.low_confidence_action,
        is_continuation=decision.is_continuation,
        pending_plan_id=decision.pending_plan_id,
    )


def _trace_attachments(
    attachments: Sequence[Mapping[str, Any]],
) -> tuple[Attachment, ...]:
    return tuple(
        Attachment(
            name=str(a.get("name", "<unnamed>")),
            media_type=str(a.get("media_type", "application/octet-stream")),
            size_bytes=int(a.get("size_bytes", 0)),
            sha256=str(a.get("sha256", "")),
            stored_ref=str(a.get("stored_ref", "")),
            processor_used=a.get("processor_used"),
        )
        for a in attachments
    )


def _history_dicts(conversation: Conversation) -> tuple[dict[str, Any], ...]:
    return tuple(
        {"role": m.role, "content": m.content} for m in conversation.history
    )


def _safe_error(exc: Exception) -> str:
    """Exception summary safe to persist in a trace — no secrets.

    Uses the type + message (not ``repr``, which can carry request/response
    detail) and redacts anything resembling an Anthropic key, so an SDK error
    can never leak a credential into the on-disk audit record.
    """
    return _SECRET_PATTERN.sub("<redacted>", f"{type(exc).__name__}: {exc}")
