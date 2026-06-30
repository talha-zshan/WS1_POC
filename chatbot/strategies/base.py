"""The Strategy interface — the contract every execution strategy implements.

A strategy is a closed unit: given a context, it produces a response. The
per-request trace is owned and written by the pipeline (so a trace is guaranteed
even if a strategy raises); a strategy returns only its response.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from chatbot.core.state import ConversationState
from chatbot.tracing.trace import TraceBuilder


@dataclass(frozen=True)
class StrategyContext:
    conversation_id: str
    user_message: str
    conversation_history: tuple[dict[str, Any], ...]
    attachments: tuple[dict[str, Any], ...]
    user_id: str
    # The pipeline's per-request trace builder (decision B1). A strategy records
    # what only it knows (LLM calls, cost, resolved skills) directly into this
    # builder; the pipeline remains the sole finaliser/writer, so the
    # "one trace even on failure" invariant is unchanged and partial trace data
    # recorded before a mid-run failure still gets persisted. The reference is
    # frozen even though the builder it points at is mutable (cf. decision D2).
    trace: TraceBuilder
    # The conversation's pending plan id, if it is resuming a paused task. The
    # deep agent reads this to tell a fresh request (None -> propose a new plan)
    # from a continuation (set -> resume that plan). Fast/ReAct ignore it.
    pending_plan_id: str | None = None


@dataclass(frozen=True)
class StrategyResult:
    response: str
    # The conversation state the pipeline should transition to after this
    # strategy returns. Fast and ReAct always finish IDLE; the deep agent will
    # return AWAITING_INPUT (needs the user) or BUSY (still running) in later
    # phases. Defaulted so existing strategies need no change. (Decision D1)
    next_state: ConversationState = ConversationState.IDLE
    # The plan id to carry on the conversation when pausing (AWAITING_INPUT), so
    # the next turn resumes it. None on completion (IDLE) clears any pending plan.
    # Only the deep agent sets this; the conversation agent persists it.
    pending_plan_id: str | None = None


class Strategy(Protocol):
    @property
    def name(self) -> str: ...

    def execute(self, context: StrategyContext) -> StrategyResult: ...
