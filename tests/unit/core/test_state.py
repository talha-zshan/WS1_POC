"""Unit tests for conversation state and the phase→state projection."""
from __future__ import annotations

import pytest

from chatbot.core.state import (
    ConversationState,
    DeepAgentPhase,
    conversation_state_for_phase,
)


def test_conversation_state_has_three_values() -> None:
    assert {s.value for s in ConversationState} == {"idle", "awaiting_input", "busy"}


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (DeepAgentPhase.PLANNING, ConversationState.BUSY),
        (DeepAgentPhase.AWAITING_CONFIRMATION, ConversationState.AWAITING_INPUT),
        (DeepAgentPhase.EXECUTING, ConversationState.BUSY),
        (DeepAgentPhase.SYNTHESISING, ConversationState.BUSY),
        (DeepAgentPhase.COMPLETE, ConversationState.IDLE),
    ],
)
def test_phase_projects_to_conversation_state(
    phase: DeepAgentPhase, expected: ConversationState
) -> None:
    assert conversation_state_for_phase(phase) == expected


def test_recoverable_failure_pauses_for_the_user() -> None:
    assert (
        conversation_state_for_phase(DeepAgentPhase.FAILED, recoverable=True)
        is ConversationState.AWAITING_INPUT
    )


def test_terminal_failure_returns_to_idle() -> None:
    assert (
        conversation_state_for_phase(DeepAgentPhase.FAILED) is ConversationState.IDLE
    )
