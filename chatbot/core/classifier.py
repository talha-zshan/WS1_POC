"""Router classifier — Decision J's two-question rubric over one cheap call.

The router uses this to classify a new request into fast / react / deep. It is
deliberately skill-blind (D10): it judges the *shape* of the work, not which
skills are relevant. One Haiku ``complete`` call answers two yes/no questions:

  Q1 — Does answering require fetching external data or taking any action beyond
        pure reasoning?  No -> fast.  Yes -> Q2.
  Q2 — Is the work substantial enough to warrant showing a plan and getting the
        user's confirmation before executing?  No -> react.  Yes -> deep.

:func:`build_rubric` composes the system prompt from three parts: the Q1/Q2
procedure (above), supplementary per-route SHAPE grounding for the cheap model
(it augments the questions, never replaces them), and the output-format block.
Only the shape descriptions are config (``config/router.yaml``) — they are
tunable per-route copy; the questions are Decision J itself, and the output
format is coupled to :func:`_parse`, so both stay here in code.

Low confidence is the router's signal to ask for clarification rather than guess,
so parsing is defensive: any malformed or out-of-vocabulary output collapses to a
zero-confidence sentinel. This module is pure — it makes the classifier call and
returns a result; it records nothing into a trace and prices nothing (the router
does both when it wires this in).
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass

from chatbot.core.router_config import RouterConfig
from chatbot.models.client import LLMClient

LOW_CONFIDENCE_THRESHOLD = 0.6
# Canonical order — the rubric must render the shapes deterministically (a set's
# iteration order would make the system prompt, and its audit hash, unstable).
ROUTE_ORDER: tuple[str, ...] = ("fast", "react", "deep")
_VALID_ROUTES: frozenset[str] = frozenset(ROUTE_ORDER)

# The rubric system prompt begins with this sentence. Exposed so a test double
# can recognise a classification call by its system prompt without duplicating
# a marker string.
ROUTER_SYSTEM_PREFIX = "You are a request router."

# Decision J's two-question rubric — the PRIMARY classification procedure.
_RUBRIC_CORE = ROUTER_SYSTEM_PREFIX + """ Classify the user's message into exactly \
one of: fast, react, deep. Judge only the SHAPE of the work, never which skills \
or knowledge might help.

Answer two questions in order:
Q1. Does answering require fetching external data or taking any action beyond \
pure reasoning? If NO -> "fast". If YES, go to Q2.
Q2. Is the work substantial enough to warrant showing a plan and getting the \
user's confirmation before executing? If NO -> "react". If YES -> "deep"."""

_SHAPES_HEADER = "\n\nFor grounding, the three shapes are:"

_OUTPUT_FORMAT = """

Reply with ONLY a JSON object, no prose, no code fences:
{"route": "fast|react|deep", "confidence": 0.0-1.0, "reason": "<one short \
phrase>"}
confidence is how sure you are of the route. Use a low value (below 0.6) when \
the request is ambiguous enough that you would rather ask the user to clarify."""


def build_rubric(strategy_shapes: Mapping[str, str]) -> str:
    """Compose the classifier's system prompt around the per-route shape copy.

    ``strategy_shapes`` maps each route to its shape description (loaded from
    ``config/router.yaml``). It must cover exactly the routes this classifier
    knows: a typo'd or missing key would silently ship a degraded prompt, so it
    fails fast instead. An EMPTY mapping is the one legal exception — it yields
    Decision J's original ungrounded Q1/Q2 rubric, which is the baseline the
    grounding is measured against (demos/eval_router_grounding.py).
    """
    if not strategy_shapes:
        return _RUBRIC_CORE + _OUTPUT_FORMAT
    if set(strategy_shapes) != _VALID_ROUTES:
        raise ValueError(
            "router strategy_shapes must cover exactly "
            f"{sorted(_VALID_ROUTES)}, got {sorted(strategy_shapes)}"
        )
    # RouterConfig already rejects blank shapes, but this is a public function a
    # caller can hand a hand-built mapping — a blank value would silently ship a
    # dangling "- fast: " line in the prompt.
    blank = sorted(route for route, text in strategy_shapes.items() if not text.strip())
    if blank:
        raise ValueError(f"router strategy_shapes are blank for: {blank}")
    lines = "".join(f"\n- {route}: {strategy_shapes[route]}" for route in ROUTE_ORDER)
    return _RUBRIC_CORE + _SHAPES_HEADER + lines + _OUTPUT_FORMAT


def default_rubric() -> str:
    """The production rubric: Q1/Q2 grounded by ``config/router.yaml``'s shapes."""
    return build_rubric(RouterConfig.from_file().strategy_shapes)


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
        rubric: str | None = None,
    ) -> None:
        self._llm = llm_client
        self._model_id = model_id
        # Injectable only so a rubric variant can be measured against the same
        # labelled set (demos/eval_router_grounding.py). Left unset — including
        # by the pipeline — it is the configured production rubric.
        self._rubric = rubric if rubric is not None else default_rubric()

    def classify(self, message: str) -> ClassifierResult:
        result = self._llm.complete(
            model=self._model_id,
            messages=[{"role": "user", "content": message}],
            system=self._rubric,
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
