"""The router — reads conversation state FIRST, classifies only when IDLE (PRD §6).

Deliberately dumb: it never executes work, it only decides where a message goes,
and it is skill-blind (D10) — it classifies the *shape* of the work, not which
skills are relevant. Reading state before classifying is what lets a paused task
resume correctly instead of being treated as a new request.

Routing of a new (IDLE) request is layered (Decision J):
1. Deterministic pre-checks in code, before any model call: an attachment routes
   to react (§12.1).
2. A cheap Haiku classifier answers the two-question rubric -> fast / react /
   deep. Low confidence -> ask for clarification rather than guess. Each shape
   maps to a registered strategy (deep -> deep_agent); the trace records the
   shape via route_label while dispatch uses the strategy name.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from chatbot.core.classifier import LOW_CONFIDENCE_THRESHOLD, RouteClassifier
from chatbot.core.conversation import Conversation
from chatbot.core.state import ConversationState
from chatbot.tracing.schema import RoutingAlternative

# The classifier names a work-shape ("fast"/"react"/"deep"); dispatch needs the
# registered strategy name. fast/react match 1:1; "deep" dispatches to the
# deep_agent strategy (the audit still records the shape via route_label).
_STRATEGY_FOR_ROUTE: dict[str, str] = {
    "fast": "fast",
    "react": "react",
    "deep": "deep_agent",
}


@dataclass(frozen=True)
class RouteDecision:
    accepted: bool
    strategy_name: str | None
    reason: str
    method: str
    is_continuation: bool
    pending_plan_id: str | None
    # Classifier/routing detail for the trace's Routing block (Block 3e/3f). All
    # default so the pre-classifier construction sites (busy / continuation)
    # need no change (F1).
    confidence: float = 1.0
    classifier_model: str | None = None
    classifier_input_tokens: int = 0
    classifier_output_tokens: int = 0
    deterministic_override: str | None = None
    low_confidence_action: str | None = None
    alternatives: tuple[RoutingAlternative, ...] = ()
    # The authoritative label of this decision for the audit (e.g. "fast",
    # "react", "deep", "clarification"). When None the trace falls back to
    # strategy_name. Lets a non-dispatching decision (clarification) still record
    # what was decided, and keeps "deep" in the audit while dispatch targets the
    # deep_agent strategy (F2).
    route_label: str | None = None


class Router:
    def __init__(
        self,
        *,
        classifier: RouteClassifier,
        classifier_model_id: str,
        low_confidence_threshold: float = LOW_CONFIDENCE_THRESHOLD,
    ) -> None:
        self._classifier = classifier
        self._classifier_model_id = classifier_model_id
        self._threshold = low_confidence_threshold

    def route(
        self,
        conversation: Conversation,
        *,
        message: str,
        has_attachments: bool,
    ) -> RouteDecision:
        state = conversation.state
        if state is ConversationState.BUSY:
            return RouteDecision(
                accepted=False,
                strategy_name=None,
                reason="conversation is busy with a running task",
                method="rejected",
                is_continuation=False,
                pending_plan_id=conversation.pending_plan_id,
            )
        if state is ConversationState.AWAITING_INPUT:
            return RouteDecision(
                accepted=True,
                strategy_name=conversation.active_strategy,
                reason=(
                    "continuation of a paused task; "
                    "routed back to the waiting strategy"
                ),
                method="continuation",
                is_continuation=True,
                pending_plan_id=conversation.pending_plan_id,
            )
        return self._classify_new_request(message, has_attachments)

    def _classify_new_request(
        self, message: str, has_attachments: bool
    ) -> RouteDecision:
        # Layer 1 — deterministic pre-check (no model call): files go to react.
        if has_attachments:
            return RouteDecision(
                accepted=True,
                strategy_name="react",
                reason="attachment present; files route to react",
                method="deterministic",
                is_continuation=False,
                pending_plan_id=None,
                deterministic_override="attachment",
                route_label="react",
            )

        # Layer 2 — the cheap classifier. Build the fast/react decision, then
        # derive the clarification / deep variants from it (shared audit fields).
        result = self._classifier.classify(message)
        base = RouteDecision(
            accepted=True,
            strategy_name=_STRATEGY_FOR_ROUTE.get(result.route, result.route),
            reason=result.reason,
            method="classifier",
            is_continuation=False,
            pending_plan_id=None,
            confidence=result.confidence,
            classifier_model=self._classifier_model_id,
            classifier_input_tokens=result.input_tokens,
            classifier_output_tokens=result.output_tokens,
            route_label=result.route,
        )

        if result.confidence < self._threshold:
            return replace(
                base,
                strategy_name=None,
                reason=(
                    f"low confidence ({result.confidence:.2f}); "
                    "asking the user to clarify"
                ),
                low_confidence_action="clarify",
                route_label="clarification",
            )
        return base
