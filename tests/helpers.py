"""Shared test doubles and factories for the WS1 suite.

Keeps the real Anthropic SDK out of unit/e2e tests: a ``FakeLLMClient`` returns
a deterministic ``LLMResult`` so the fast path runs offline. The real client is
exercised by the manual demo / a key-gated integration test, not here.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from chatbot.models.client import LLMClient, LLMResult
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.skills.registry import SkillRegistry
from chatbot.strategies.fast.strategy import FastStrategy
from chatbot.tracing.schema import Principal
from chatbot.tracing.trace import TraceBuilder

CANNED_ANSWER = "5 meters is 500 centimeters."


class FakeLLMClient:
    """Deterministic LLM client. Records the last call for assertions."""

    def __init__(
        self,
        text: str = CANNED_ANSWER,
        *,
        input_tokens: int = 12,
        output_tokens: int = 8,
        stop_reason: str = "end_turn",
        model_override: str | None = None,
    ) -> None:
        self._text = text
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self._stop_reason = stop_reason
        # When set, simulate the API echoing a different id than requested
        # (e.g. a dated variant), to prove cost is priced by the resolver id.
        self._model_override = model_override
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> LLMResult:
        self.calls.append(
            {"model": model, "messages": list(messages), "system": system}
        )
        return LLMResult(
            text=self._text,
            model=self._model_override or model,
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
            stop_reason=self._stop_reason,
            latency_ms=1,
        )


def build_skill_registry() -> SkillRegistry:
    """A registry over the shipped dev-controlled skill fragments.

    Uses ``with_defaults`` (the real strategy + org skill directories) with no
    user store, so the user tier is always empty — exactly what a factory test
    needs to compose the three tiers without wiring per-user files.
    """
    return SkillRegistry.with_defaults()


def build_fast_strategy(llm_client: LLMClient | None = None) -> FastStrategy:
    """A FastStrategy wired to a fake client + the real config-driven deps."""
    return FastStrategy(
        llm_client=llm_client or FakeLLMClient(),
        model_resolver=ModelResolver.from_file(),
        pricing=Pricing.from_file(),
        skill_registry=build_skill_registry(),
    )


def make_principal() -> Principal:
    return Principal(
        user_id="u-1",
        org_id="org-1",
        team_id="team-1",
        roles=("analyst",),
        session_id="sess-1",
    )


def make_trace_builder(
    *, conversation_id: str = "c-1", input_text: str = "hi"
) -> TraceBuilder:
    """A standalone builder for unit-testing strategies in isolation."""
    return TraceBuilder.start(
        conversation_id=conversation_id,
        turn_number=1,
        input_text=input_text,
        principal=make_principal(),
    )
