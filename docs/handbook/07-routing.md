# 07 — Routing & classification

> Part III · The reasoning tiers. How a fresh request gets its shape — the cheapest
> component in the system, and deliberately the dumbest.

The router (`chatbot/core/router.py:61`) has one job: decide where a message goes. It
**never executes work**, and it is **skill-blind** (Decision D10) — it classifies the
*shape* of the work, not which skills might help. It is a layered decision (Decision J).

## Layer 0 — read state first (before any model call)

`Router.route` (`router.py:73`) reads `conversation.state` before anything else. This
is the hinge from [04 — The state model](04-state-model.md):

```
state == BUSY            → RouteDecision(accepted=False)         → pipeline returns the busy reply
state == AWAITING_INPUT  → route back to conversation.active_strategy, is_continuation=True,
                           carries pending_plan_id   ← NO classification; this is how a
                           paused deep-agent plan resumes (router.py:90)
state == IDLE            → classify a fresh request (below)
```

A continuation never pays for a classifier call and is never re-interpreted as a new
request — the message goes straight back to the strategy that paused.

## Layer 1 — deterministic pre-check (IDLE, still no model call)

`_classify_new_request` (`router.py:104`) first checks a code rule that needs no LLM:
**an attachment routes to react** (`router.py:108`, PRD §12.1), recorded with
`deterministic_override="attachment"`. Obvious cases never pay for a model call.

## Layer 2 — the cheap Haiku classifier

Only if there is no attachment does the router call `RouteClassifier`
(`chatbot/core/classifier.py:62`). One Haiku `complete` call answers the two-question
rubric (`classifier.py:33`), skill-blind by instruction:

```
Q1 — Does answering require fetching external data or any action beyond pure
      reasoning?   No → "fast".   Yes → Q2.
Q2 — Is the work substantial enough to warrant showing a plan and getting the
      user's confirmation before executing?   No → "react".   Yes → "deep".
```

The model must reply with **only** a JSON object
`{"route", "confidence", "reason"}`. Two safety properties in the parse
(`classifier.py:89`):

- **Defensive parsing.** `_extract_json` uses `raw_decode` from the first `{`, so
  trailing prose or a second object can't corrupt the match. Any off-spec output —
  unparseable, an invalid route, a non-numeric confidence — collapses to the sentinel
  `("fast", 0.0, …)`.
- **The sentinel is sub-threshold on purpose.** Confidence `0.0` is below
  `LOW_CONFIDENCE_THRESHOLD = 0.6` (`classifier.py:25`), so an unparseable answer is
  treated as low-confidence and the router asks the user to clarify rather than
  guessing.

## From work-shape to strategy, and to the audit

The classifier names a *shape* (`fast`/`react`/`deep`); dispatch needs a *registered
strategy name*. The mapping `_STRATEGY_FOR_ROUTE` (`router.py:28`) is 1:1 for
fast/react and maps `deep → deep_agent`. The `RouteDecision` (`router.py:35`) carries
both a `strategy_name` (what to dispatch) and a `route_label` (what to record), so the
audit shows the decision as `"deep"` even though dispatch targets `deep_agent`, and a
non-dispatching `"clarification"` still records what was decided.

Low confidence (`router.py:137`) produces a decision with `strategy_name=None`,
`route_label="clarification"`, `low_confidence_action="clarify"` — the pipeline turns
that into a clarification reply and stays IDLE (no work began).

## Where cost is charged

The classifier module is **pure** — it makes the call and returns a result; it records
nothing and prices nothing. The **pipeline** prices the Haiku call into the same trace
as the strategy's cost, before any early return (`pipeline.py:191`,
`_record_classifier_cost`), using the *configured* classifier model id — so even a
clarification turn records what it cost (Decision D6). See
[13 — Models & cost](13-models-and-cost.md).

## The whole `RouteDecision`, and how it lands in the trace

`_to_routing` (`pipeline.py:443`) copies the decision field-for-field into the frozen
`Routing` trace block — `decision` (the label), `reason`, `confidence`, `method`
(`rejected`/`continuation`/`deterministic`/`classifier`), `classifier_model`,
`deterministic_override`, `low_confidence_action`, `is_continuation`,
`pending_plan_id` — with **no schema change**. Every routing choice, and why, is
reconstructable from the trace. See [14 — The trace](14-trace.md).

## Why this shape (Decision J)

Biased toward the cheaper tier under ambiguity (over-routing to deep is the expensive
mistake), the react/deep boundary is a consciously fuzzy seam that misroutes recover
from via clarification or a fresh turn. The rubric is a refinable starting point — see
[20 — Decision log](20-decision-log.md), Decision J.

---

*Next: [08 — Fast & ReAct](08-fast-and-react.md) — the two simpler tiers and the loop
that backs both react and the deep agent's specialists.*
