"""The Strategy interface — the contract every execution strategy implements.

A strategy is a closed unit: given a context, it produces a response. The
per-request trace is owned and written by the pipeline (so a trace is guaranteed
even if a strategy raises); a strategy returns only its response.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from chatbot.core.state import ConversationState
from chatbot.tracing.trace import TraceBuilder

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProgressEvent:
    """A user-visible milestone emitted mid-run (D14-c).

    The vocabulary MIRRORS the trace's record points — it is not a second
    schema, just a live projection of the same milestones for the UI. ``kind``
    is one of the module constants below; ``step_id``/``agent``/``detail`` are
    populated when relevant (e.g. a step start carries its id + specialist).
    Delivery is best-effort and fire-and-forget: the callback must never raise
    or block into the loop (the emitter swallows any callback error).
    """

    kind: str
    step_id: int | None = None
    agent: str | None = None
    detail: str | None = None


# ProgressEvent.kind values.
# Deep-agent milestones:
PROGRESS_PLAN_PROPOSED = "plan_proposed"
PROGRESS_PLAN_APPROVED = "plan_approved"
PROGRESS_STEP_STARTED = "step_started"
PROGRESS_STEP_FINISHED = "step_finished"
PROGRESS_SYNTHESISING = "synthesising"
PROGRESS_DONE = "done"
# Shared reasoning milestones (fast + react, so the UI isn't blank on any path):
PROGRESS_THINKING = "thinking"       # an LLM/reasoning step is running
PROGRESS_TOOL_CALL = "tool_call"     # a tool is being called (detail = tool name)

ProgressSink = Callable[[ProgressEvent], None]


def emit_progress(sink: ProgressSink | None, event: ProgressEvent) -> None:
    """Deliver one progress event, best-effort.

    The single choke point for the fire-and-forget guarantee: a missing sink is
    a no-op, and a raising or misbehaving callback is swallowed so it can never
    break or block the run. Every emitter (fast, react loop, deep lead) routes
    through here rather than reimplementing the guard.
    """
    if sink is None:
        return
    try:
        sink(event)
    except Exception:  # never break/block the run — but don't fail invisibly
        logger.debug("progress sink raised (ignored)", exc_info=True)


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
    # Optional fire-and-forget progress sink (D14-c). When set, the deep agent
    # emits ProgressEvents at its milestones so a UI can stream live progress;
    # the HTTP layer bridges it to SSE. Defaulted None so the CLI, tests, and
    # fast/react are byte-for-byte unchanged. The emitter must guarantee a
    # raising or slow callback can never break or block the run.
    on_progress: ProgressSink | None = None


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
