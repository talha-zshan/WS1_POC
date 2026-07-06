"""Fast strategy — one LLM call, no tools, pure reasoning (PRD §4.2).

The fast path: resolve the model (config-driven, §10), compose the system prompt
from the three skill tiers (§11), make a single Messages call with the
conversation so far, record the call + its real cost + the resolved skills into
the trace, and return the answer. No tools, and never an attachment (those route
to react, §12.1).

Milestone 2b: the three-tier skill composition (strategy → org → user) produces
the system prompt. The recorded ``system_prompt_hash`` is the composer's
``resolved_system_prompt_hash`` — equal by construction to the hash of the system
string actually sent, so the trace proves what the model was told to do.
"""
from __future__ import annotations

import json

from chatbot.models.client import LLMClient
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.skills.registry import SkillRegistry
from chatbot.strategies.base import (
    PROGRESS_THINKING,
    ProgressEvent,
    StrategyContext,
    StrategyResult,
    emit_progress,
)
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import Tokens

_AGENT = "fast"


class FastStrategy:
    def __init__(
        self,
        *,
        llm_client: LLMClient,
        model_resolver: ModelResolver,
        pricing: Pricing,
        skill_registry: SkillRegistry,
    ) -> None:
        self._llm = llm_client
        self._resolver = model_resolver
        self._pricing = pricing
        self._skills = skill_registry

    @property
    def name(self) -> str:
        return _AGENT

    def execute(self, context: StrategyContext) -> StrategyResult:
        model = self._resolver.resolve(self.name)
        messages = list(context.conversation_history)

        system_prompt, skills_resolved = self._skills.resolve(
            self.name, context.user_id
        )
        context.trace.set_skills_resolved(skills_resolved)

        # One reasoning milestone so a streaming UI shows activity even on the
        # single-call fast path (D14-c); fire-and-forget, no-op without a sink.
        emit_progress(context.on_progress, ProgressEvent(kind=PROGRESS_THINKING))

        # An empty composition (no skills at all) is sent as no system prompt,
        # not an empty string — the recorded hash is still hash_text("") via the
        # composer, which is the canonical "no system prompt" hash.
        result = self._llm.complete(
            model=model.model_id,
            messages=messages,
            system=system_prompt or None,
        )

        context.trace.record_llm_call_with_blob(
            agent=_AGENT,
            # record what the API actually served (may be a dated id) for audit
            model=result.model,
            model_source=model.source,
            # equal by construction to hash_text(system_prompt) — recorded from
            # the composer so trace and prompt can never silently diverge
            system_prompt_hash=skills_resolved.resolved_system_prompt_hash,
            input_messages_hash=hash_text(json.dumps(messages, sort_keys=True)),
            stop_reason=result.stop_reason,
            tokens=Tokens(input=result.input_tokens, output=result.output_tokens),
            latency_ms=result.latency_ms,
            temperature=result.temperature,
            output_summary=summarise(result.text),
            output_content={"response": result.text},
        )
        # Price by the model we configured (resolver id is the pricing-table key),
        # not the API-echoed id which may carry a date suffix. add_cost (not
        # set_cost) so the single fast call accumulates onto the pipeline's
        # zero-cost baseline — the same accumulator react/deep use (D6).
        context.trace.add_cost(
            self._pricing.cost_for(
                model.model_id, result.input_tokens, result.output_tokens
            )
        )
        return StrategyResult(response=result.text)
