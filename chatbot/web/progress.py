"""SSE bridge helpers for streaming deep-agent progress (D14-c).

The deep agent emits :class:`~chatbot.strategies.base.ProgressEvent`s at its
milestones (via the optional ``on_progress`` sink). The chat endpoint runs a turn
in a worker thread and drains those events onto an SSE stream; these helpers turn
one event into a JSON payload and frame it as a Server-Sent Event. Kept tiny and
pure so both the framing and the event shape are unit-testable without a server.
"""
from __future__ import annotations

import json

from chatbot.strategies.base import ProgressEvent


def event_to_dict(event: ProgressEvent) -> dict[str, object]:
    """A compact JSON payload for one progress event (omit empty fields)."""
    payload: dict[str, object] = {"kind": event.kind}
    if event.step_id is not None:
        payload["step_id"] = event.step_id
    if event.agent is not None:
        payload["agent"] = event.agent
    if event.detail is not None:
        payload["detail"] = event.detail
    return payload


def sse_frame(payload: dict[str, object]) -> str:
    """Frame one payload as a Server-Sent Event ``data:`` record."""
    return f"data: {json.dumps(payload)}\n\n"
