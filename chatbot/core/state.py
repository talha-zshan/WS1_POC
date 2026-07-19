"""Conversation state and the deep-agent phase→state projection (PRD §6).

Two layers of state:
- ``ConversationState`` lives on the conversation and is what the router reads.
  It is written only by the conversation agent (single writer).
- ``DeepAgentPhase`` lives on the plan (deep agent only) and is the single
  source of truth from which conversation state is *projected* via the fixed
  mapping below — nothing is inferred (PRD §6.3 / ARCHITECTURE §7.3).

Fast and ReAct have no phase; they map directly (running → BUSY, done → IDLE),
which the pipeline applies without this table. The table exists from the spine so
the bridge is in place before the deep agent is built in Phase 4.
"""
from __future__ import annotations

from enum import Enum


class ConversationState(Enum):
    IDLE = "idle"
    AWAITING_INPUT = "awaiting_input"
    BUSY = "busy"


class DeepAgentPhase(Enum):
    PLANNING = "planning"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    EXECUTING = "executing"
    SYNTHESISING = "synthesising"
    COMPLETE = "complete"
    FAILED = "failed"
    # The user discarded a proposed plan during the confirmation dialogue (D15).
    # Terminal, like COMPLETE — projects to IDLE (PRD §6.4: cancel returns to IDLE).
    CANCELLED = "cancelled"


_PHASE_TO_STATE: dict[DeepAgentPhase, ConversationState] = {
    DeepAgentPhase.PLANNING: ConversationState.BUSY,
    DeepAgentPhase.AWAITING_CONFIRMATION: ConversationState.AWAITING_INPUT,
    DeepAgentPhase.EXECUTING: ConversationState.BUSY,
    DeepAgentPhase.SYNTHESISING: ConversationState.BUSY,
    DeepAgentPhase.COMPLETE: ConversationState.IDLE,
    DeepAgentPhase.CANCELLED: ConversationState.IDLE,
}


def conversation_state_for_phase(
    phase: DeepAgentPhase, *, recoverable: bool = False
) -> ConversationState:
    """Project a deep-agent phase onto the conversation state.

    ``failed`` is the only phase whose projection depends on context: a
    recoverable failure pauses for the user (AWAITING_INPUT); a terminal one
    returns to IDLE.
    """
    if phase is DeepAgentPhase.FAILED:
        return (
            ConversationState.AWAITING_INPUT
            if recoverable
            else ConversationState.IDLE
        )
    return _PHASE_TO_STATE[phase]
