"""LLM client — the one place the raw Anthropic SDK is touched (PRD §3.6).

No agent framework. A thin wrapper that makes a single Messages call and
normalises the result (text + token usage + stop reason + latency) so the rest
of the system depends on a small ``LLMClient`` interface, never on the SDK.
That keeps strategies testable (inject a fake) and the SDK swappable.
"""
from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import anthropic

# Fast path defaults. Non-streaming, so keep max_tokens under the SDK's ~10-min
# timeout guard. Thinking is left off (decision C) for latency — the fast path
# is one pure-reasoning call. Temperature is intentionally NOT sent: Opus-tier
# models reject it, so omitting it keeps the client model-agnostic; the API
# default of 1.0 is what we record in the trace.
_DEFAULT_MAX_TOKENS = 16000
_DEFAULT_TEMPERATURE = 1.0


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    stop_reason: str
    latency_ms: int
    temperature: float = _DEFAULT_TEMPERATURE


class LLMClient(Protocol):
    def complete(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> LLMResult: ...


class AnthropicLLMClient:
    """Raw Anthropic SDK wrapper for a single, tool-less Messages call."""

    def __init__(self, *, api_key: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key)

    def __repr__(self) -> str:
        # never expose the key in logs / debuggers / reprs
        return f"{type(self).__name__}(api_key=<redacted>)"

    def complete(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> LLMResult:
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": list(messages),
        }
        if system is not None:
            kwargs["system"] = system

        started = time.monotonic()
        response = self._client.messages.create(**kwargs)
        latency_ms = int((time.monotonic() - started) * 1000)

        text = "".join(
            block.text for block in response.content if block.type == "text"
        )
        # NOTE: prompt caching is not used on the fast path, so cache token
        # fields (usage.cache_creation_input_tokens / cache_read_input_tokens)
        # are intentionally ignored. If caching is ever enabled, they MUST be
        # folded into the cost computation (they bill at different rates).
        return LLMResult(
            text=text,
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=response.stop_reason or "end_turn",
            latency_ms=latency_ms,
        )
