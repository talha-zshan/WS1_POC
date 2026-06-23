"""Fast strategy — one LLM call, no tools, pure reasoning (PRD §4.2).

The fast path: resolve the model (config-driven, §10), make a single Messages
call with the conversation so far, record the call + its real cost into the
trace, and return the answer. No tools, and never an attachment (those route to
react, §12.1).

Milestone 2a: no skills are composed yet — the call goes out with no system
prompt, so ``skills_resolved`` stays ``None`` in the trace. Milestone 2b layers
the three-tier skill composition on top; nothing else here changes.
"""
from __future__ import annotations

import json

from chatbot.models.client import LLMClient
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.strategies.base import StrategyContext, StrategyResult
from chatbot.tracing.formatting import summarise
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import Tokens

_AGENT = "fast"
# Milestone 2a sends no system prompt (skills land in 2b), so the recorded
# system_prompt_hash is the hash of the empty string.
_NO_SYSTEM_PROMPT_HASH = hash_text("")


class FastStrategy:
    def __init__(
        self,
        *,
        llm_client: LLMClient,
        model_resolver: ModelResolver,
        pricing: Pricing,
    ) -> None:
        self._llm = llm_client
        self._resolver = model_resolver
        self._pricing = pricing

    @property
    def name(self) -> str:
        return _AGENT

    def execute(self, context: StrategyContext) -> StrategyResult:
        model = self._resolver.resolve(self.name)
        messages = list(context.conversation_history)

        result = self._llm.complete(model=model.model_id, messages=messages)

        context.trace.record_llm_call_with_blob(
            agent=_AGENT,
            # record what the API actually served (may be a dated id) for audit
            model=result.model,
            model_source=model.source,
            system_prompt_hash=_NO_SYSTEM_PROMPT_HASH,
            input_messages_hash=hash_text(json.dumps(messages, sort_keys=True)),
            stop_reason=result.stop_reason,
            tokens=Tokens(input=result.input_tokens, output=result.output_tokens),
            latency_ms=result.latency_ms,
            temperature=result.temperature,
            output_summary=summarise(result.text),
            output_content={"response": result.text},
        )
        # Price by the model we configured (resolver id is the pricing-table key),
        # not the API-echoed id which may carry a date suffix.
        context.trace.set_cost(
            self._pricing.cost_for(
                model.model_id, result.input_tokens, result.output_tokens
            )
        )
        return StrategyResult(response=result.text)
