# Router strategy-shape grounding — refinement to Decision J

> **Status: IMPLEMENTED AND VALIDATED (2026-07-29).** Built and measured this
> session, not merely folded into scope — §3's "test, don't assume" posture
> was followed through to a result: on the 30-case labelled set in
> `demos/eval_router_grounding.py`, the ungrounded Q1/Q2 rubric scored
> 27-28/30 (90-93.3%) across baseline runs against real Haiku, every miss
> being react misrouted to deep (the expensive over-routing direction); WITH
> this grounding it scored 30/30 (100%) in every run. KEPT on that evidence.
> The 6 separately-reported react/deep "seam" cases moved 3/6 -> 4/6 and are
> NOT claimed as a win (judgement-call labels, tiny n) — consistent with §2
> constraint 4 below, which predicted grounding would sharpen the margin but
> not resolve the fuzzy seam itself. §2 constraint 5 (pluggability
> deliberately out of scope) still holds: `config/router.yaml` holds only
> the per-route shape copy, not a route roster — see CLAUDE.md Decision J
> and `chatbot/core/classifier.py` / `chatbot/core/router_config.py` for the
> shipped shape. Unrelated to `docs/design/repo-workspace-git-agent.md` (a
> separate topic, Phase 6) — deliberately kept out of that doc.

**Working title:** Router strategy-shape grounding.

---

## 1. Current state (for accuracy)

- The router classifier's rubric is HARDCODED as a string literal (`_RUBRIC`
  in `chatbot/core/classifier.py`): Decision J's two-question rubric —
  Q1 ("does answering require fetching external data or taking any action
  beyond pure reasoning?") and Q2 ("is the work substantial enough to
  warrant showing a plan and getting the user's confirmation before
  executing?") — mapping to fast / react / deep.
- Valid routes are a hardcoded `frozenset({"fast", "react", "deep"})`
  (`_VALID_ROUTES`); the route -> strategy name map is a hardcoded dict
  (`_STRATEGY_FOR_ROUTE` in `chatbot/core/router.py`: `fast -> fast`,
  `react -> react`, `deep -> deep_agent`).
- `config/models.yaml`'s `strategies:` block is MODEL config only (which
  model each tier/agent uses) — it carries no strategy description text
  today.
- So today the router classifier has no per-strategy description to read;
  the rubric already defines the tiers OPERATIONALLY, through Q1/Q2 alone.

---

## 2. The proposed refinement

Supplement the router classifier's rubric with per-strategy SHAPE
descriptions as grounding, to help the cheap (Haiku) classifier answer the
existing Q1/Q2 rubric better — e.g. something like "deep = substantial
multi-step work worth planning and confirming before acting" alongside the
rubric it already sees.

### Constraints on the refinement

1. **Augments, does not replace.** The Q1/Q2 decision procedure stays the
   PRIMARY classification logic. The descriptions are supplementary
   grounding context added to the classifier prompt — this is explicitly
   NOT replacing the rubric with description-matching.
2. **Shape/intent, not tool/capability inventory.** Descriptions must
   describe the SHAPE or INTENT of each tier, never its tool or capability
   inventory. Reason: tool-inventory descriptions drift toward
   capability-matching, which Decision D10 deliberately REJECTED — the
   router stays skill/tool-blind and classifies work-shape, not which tier
   happens to have the right tools. Capability-inventory descriptions are
   also brittle: every capability added to deep (e.g. the workspace + git
   agent design in `docs/design/repo-workspace-git-agent.md`) would force a
   router-description edit if descriptions named capabilities. Shape-only
   descriptions avoid that coupling entirely.
3. **Why it may help.** The classifier is a cheap model (Haiku) that
   benefits from concrete grounding more than a strong model would; richer
   shape-grounding can sharpen its Q2 judgment specifically (the
   react/deep boundary). This enriches definitions the rubric already
   carries IMPLICITLY via Q1/Q2 — it is not introducing tier definitions
   from zero.
4. **Bound / honest limit.** This helps at the MARGIN (clearer cases), not
   at the CORE. The react/deep fuzzy seam is ambiguity in the REQUEST
   itself ("is this substantial enough to plan?"), not the classifier
   model's ignorance of what the strategies are — so shape descriptions
   will NOT resolve the fuzzy seam. Do not oversell this as a fix for
   misroutes at that boundary; it is a sharpening, not a resolution.
5. **Pluggability note (deliberately out of scope).** Making the strategy
   roster + descriptions config-driven (versus today's hardcoded
   `_RUBRIC` / `_VALID_ROUTES` / `_STRATEGY_FOR_ROUTE`) is a reasonable
   cleanliness/grounding/documentation improvement, BUT strategy
   pluggability is NOT this system's growth axis. The extensibility that
   matters lives at the CAPABILITY layer inside deep (tools / agents /
   workspace — see the config-driven MCP registration already built in
   Phase 5, and the composable-capabilities framing in
   `docs/design/repo-workspace-git-agent.md`), which is already pluggable.
   So descriptions-in-config, if built, are for grounding and
   documentation — NOT to make new top-level strategies trivially
   pluggable. Adding a whole new strategy would still need router-boundary
   re-tuning regardless, since the tier descriptions are a
   mutually-exclusive partition (fast / react / deep), not an open set.

---

## 3. Posture: test, don't assume

This is a refinement to TEST, not an assumed win — consistent with
Decision J's own posture ("treat as a refinable starting rubric —
validate/tune once react and deep actually run").

Suggested validation approach:
1. Add shape-descriptions to the classifier prompt alongside the existing
   Q1/Q2 rubric (additive change to `_RUBRIC` or an adjacent grounding
   block).
2. Measure routing accuracy on a labeled request set, with vs. without the
   descriptions.
3. Keep the change only if the numbers move. Low risk, cheap to try — this
   is not a structural change and can be reverted trivially if it doesn't
   help.

---

## 4. Relationship to other decisions

- Extends Decision J (CLAUDE.md §6) — does not replace it or change its
  Q1/Q2 procedure.
- Respects Decision D10 (CLAUDE.md §6) — the router stays skill/tool-blind;
  this refinement must not become a capability-matching mechanism.
- Independent of the repo-workspace + git-agent design
  (`docs/design/repo-workspace-git-agent.md`) — that doc's composable-
  capability framing is referenced above only to illustrate why
  capability-inventory descriptions would be brittle; this note makes no
  other claim about that design and should not be merged into it.

---

## 5. Result (2026-07-29)

Built as designed: `chatbot/core/classifier.py`'s `build_rubric()` composes
the system prompt from the Q1/Q2 procedure (still in code, unchanged) plus
the per-route shape copy now loaded from `config/router.yaml` via the new
`chatbot/core/router_config.py`'s `RouterConfig` — shape-only text (§2
constraint 2 honoured; no tool or capability names appear in the file),
rendered in a fixed `ROUTE_ORDER` so the prompt is deterministic. Fail-fast
on a missing route, a blank shape, or a non-mapping document.

Measured with `demos/eval_router_grounding.py` against real Haiku (not
mocked), per §3's plan:

| Rubric        | 30-case labelled set | React/deep seam (6 cases) |
|---------------|-----------------------|----------------------------|
| Baseline Q1/Q2 (no grounding) | 27-28/30 (90.0-93.3%), 4 runs | 3/6 |
| With shape grounding          | 30/30 (100%), 4 runs         | 4/6 |

Every baseline miss was react misclassified as deep — over-routing to the
more expensive plan-and-confirm tier, never the reverse. Decision: KEEP the
grounding — the numbers moved, per §3's own bar. The seam-case improvement
(3/6 -> 4/6) is reported but not relied upon, per §2 constraint 4's own
prediction that grounding sharpens the margin, not the fuzzy seam itself.

Reviews: ws1-invariants confirmed the router stays skill/tool-blind (the
shipped shape descriptions name no tool, capability, MCP server, or tier
feature) and that Q1/Q2 remains primary, not replaced. Full session detail:
`docs/PHASE_PLAN.md`'s Phase 5 decision log, 2026-07-29 entry.
