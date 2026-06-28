"""Router classifier — Decision J's two-question rubric over one cheap call.

The router uses this to classify a new request into fast / react / deep. It is
deliberately skill-blind (D10): it judges the *shape* of the work, not which
skills are relevant. One Haiku ``complete`` call answers two yes/no questions:

  Q1 — Does answering require fetching external data or taking any action beyond
        pure reasoning?  No -> fast.  Yes -> Q2.
  Q2 — Is the work substantial enough to warrant showing a plan and getting the
        user's confirmation before executing?  No -> react.  Yes -> deep.

Low confidence is the router's signal to ask for clarification rather than guess,
so parsing is defensive: any malformed or out-of-vocabulary output collapses to a
zero-confidence sentinel. This module is pure — it makes the classifier call and
returns a result; it records nothing into a trace and prices nothing (the router
does both when it wires this in).
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from chatbot.models.client import LLMClient

LOW_CONFIDENCE_THRESHOLD = 0.6
_VALID_ROUTES: frozenset[str] = frozenset({"fast", "react", "deep"})

# The rubric system prompt begins with this sentence. Exposed so a test double
# can recognise a classification call by its system prompt without duplicating
# a marker string.
ROUTER_SYSTEM_PREFIX = "You are a request router."

_RUBRIC = ROUTER_SYSTEM_PREFIX + """ Classify the user's message into exactly \
one of: fast, react, deep. Judge only the SHAPE of the work, never which skills \
or knowledge might help.

Answer two questions in order:
Q1. Does answering require fetching external data or taking any action beyond \
pure reasoning? If NO -> "fast". If YES, go to Q2.
Q2. Is the work substantial enough to warrant showing a plan and getting the \
user's confirmation before executing? If NO -> "react". If YES -> "deep".

Reply with ONLY a JSON object, no prose, no code fences:
{"route": "fast|react|deep", "confidence": 0.0-1.0, "reason": "<one short \
phrase>"}
confidence is how sure you are of the route. Use a low value (below 0.6) when \
the request is ambiguous enough that you would rather ask the user to clarify."""


@dataclass(frozen=True)
class ClassifierResult:
    route: str
    confidence: float
    reason: str
    input_tokens: int
    output_tokens: int
    # The model id the API echoed back — debug/audit only. Pricing uses the
    # configured classifier_model_id (carried on RouteDecision), never this.
    model: str


class RouteClassifier:
    def __init__(
        self,
        *,
        llm_client: LLMClient,
        model_id: str,
    ) -> None:
        self._llm = llm_client
        self._model_id = model_id

    def classify(self, message: str) -> ClassifierResult:
        result = self._llm.complete(
            model=self._model_id,
            messages=[{"role": "user", "content": message}],
            system=_RUBRIC,
        )
        route, confidence, reason = _parse(result.text)
        return ClassifierResult(
            route=route,
            confidence=confidence,
            reason=reason,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            model=result.model,
        )


def _parse(text: str) -> tuple[str, float, str]:
    """Parse the classifier's reply, collapsing anything off-spec to a sentinel.

    Returns ``(route, confidence, reason)``. The sentinel
    ``("fast", 0.0, ...)`` has a sub-threshold confidence, so the router treats
    an unparseable answer as low-confidence and asks for clarification.
    """
    payload = _extract_json(text)
    if payload is None:
        return ("fast", 0.0, "unparseable classifier output")

    route = payload.get("route")
    if route not in _VALID_ROUTES:
        return ("fast", 0.0, f"invalid route: {route!r}")

    raw_confidence = payload.get("confidence")
    if not isinstance(raw_confidence, (int, float)) or isinstance(
        raw_confidence, bool
    ):
        return ("fast", 0.0, "non-numeric confidence")

    confidence = max(0.0, min(1.0, float(raw_confidence)))
    reason = str(payload.get("reason") or "")  # treat null/absent reason as ""
    return (route, confidence, reason)


def _extract_json(text: str) -> dict[str, object] | None:
    """Parse the first complete JSON object in the text (tolerating fences/prose).

    Uses ``raw_decode`` from the first ``{`` so a second JSON object or trailing
    prose (even one containing ``}``) after the first object is ignored rather
    than corrupting a greedy match.
    """
    start = text.find("{")
    if start == -1:
        return None
    try:
        parsed, _ = json.JSONDecoder().raw_decode(text, start)
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None
