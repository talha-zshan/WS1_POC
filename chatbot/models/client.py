"""LLM client — the one place the raw Anthropic SDK is touched (PRD §3.6).

No agent framework. A thin wrapper that makes a single Messages call and
normalises the result (text + token usage + stop reason + latency) so the rest
of the system depends on a small ``LLMClient`` interface, never on the SDK.
That keeps strategies testable (inject a fake) and the SDK swappable.
"""
from __future__ import annotations

import copy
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


@dataclass(frozen=True)
class ToolUseBlock:
    """A single tool the model asked to call (one ``tool_use`` content block).

    ``id`` is the API-assigned id the caller must echo back in the matching
    ``tool_result`` so the next turn pairs result to request.
    """

    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class LLMToolResult:
    """A tool-enabled Messages turn, normalised for the react loop.

    ``stop_reason == "tool_use"`` means the model wants the tools in
    ``tool_uses`` run and their results fed back; any other stop reason means it
    answered in ``text`` and the loop is done.
    """

    text: str
    tool_uses: tuple[ToolUseBlock, ...]
    model: str
    input_tokens: int
    output_tokens: int
    stop_reason: str
    latency_ms: int
    temperature: float = _DEFAULT_TEMPERATURE


def _extract_text(content: Sequence[Any]) -> str:
    """Concatenate the text of every ``text`` block in a response's content."""
    return "".join(block.text for block in content if block.type == "text")


def _extract_tool_uses(content: Sequence[Any]) -> tuple[ToolUseBlock, ...]:
    """Extract every ``tool_use`` block as an independent ``ToolUseBlock``.

    ``input`` is deep-copied so the returned block — including any nested dicts
    or lists (common in real tool schemas) — never aliases the SDK object.
    """
    return tuple(
        ToolUseBlock(id=block.id, name=block.name, input=copy.deepcopy(block.input))
        for block in content
        if block.type == "tool_use"
    )


class LLMClient(Protocol):
    def complete(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> LLMResult: ...

    def complete_with_tools(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> LLMToolResult: ...


class AnthropicLLMClient:
    """Raw Anthropic SDK wrapper.

    Exposes one tool-less call (``complete``) and one tool-enabled call
    (``complete_with_tools``). Both make a single Messages request and normalise
    the response; neither owns iteration.
    """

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

        # NOTE: prompt caching is not used on the fast path, so cache token
        # fields (usage.cache_creation_input_tokens / cache_read_input_tokens)
        # are intentionally ignored. If caching is ever enabled, they MUST be
        # folded into the cost computation (they bill at different rates).
        return LLMResult(
            text=_extract_text(response.content),
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=response.stop_reason or "end_turn",
            latency_ms=latency_ms,
        )

    def complete_with_tools(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> LLMToolResult:
        """One tool-enabled Messages call, normalised for the react loop.

        Offers ``tools`` to the model and returns both any answer text and any
        ``tool_use`` blocks. The caller (the react loop) runs the requested tools
        and feeds the results back on the next call. The loop — not this client —
        owns iteration and the hard step cap, keeping the SDK touchpoint thin.

        Caller footgun: when ``stop_reason`` is ``"max_tokens"``, ``tool_uses``
        may still be non-empty (the model completed a tool call before tokens ran
        out). A loop that simply breaks on ``stop_reason != "tool_use"`` would
        silently drop those calls — decide explicitly whether to run them or
        surface a capacity error.
        """
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": list(messages),
            "tools": list(tools),
        }
        if system is not None:
            kwargs["system"] = system

        started = time.monotonic()
        response = self._client.messages.create(**kwargs)
        latency_ms = int((time.monotonic() - started) * 1000)

        # As in `complete`: prompt-caching token fields are intentionally ignored
        # (D9). If caching is ever enabled they MUST be folded into cost — they
        # bill at different rates — at this callsite too.
        return LLMToolResult(
            text=_extract_text(response.content),
            tool_uses=_extract_tool_uses(response.content),
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=response.stop_reason or "end_turn",
            latency_ms=latency_ms,
        )
