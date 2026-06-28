# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          4 — Deep agent core
STATUS:         NOT_STARTED (Phase 3 closed 2026-06-29; planning Phase 4 next)
WORKING ON:     nothing in progress (about to plan Phase 4)
NEXT STEP:      do the Phase 4 PHASE-START read + produce an implementation
                plan, then build PRD steps 18-23 (sandbox, code generator,
                plan store, specialists, lead, plan validation).
BLOCKED ON:     nothing
NOTE:           TRACE_SCHEMA.md is FROZEN (2026-06-22). Do not modify
                without explicit human decision.
PHASE DETAIL:   → read PHASE_PLAN.md § "Phase 4 — Deep agent core"
```

---

## 2. Phases at a glance

```
0  freeze & scaffold     COMPLETE
1  the spine             COMPLETE
2  fast path             COMPLETE
3  react path            COMPLETE
4  deep agent core       IN_PROGRESS   <- CURRENT
5  deep agent depth      NOT_STARTED
6  journeys & polish     NOT_STARTED
```

---

## 3. What to read — two session types

### First session of a NEW phase
Read the PHASE-START READ list in that phase's section in PHASE_PLAN.md.
It is broader than a normal session — it orients you on the territory before
you build into it.

### Continuation session (already in a phase)
**Always:** this file + the current phase section in PHASE_PLAN.md (§1 pointer).
**Then only the PRD sections covering what you are building this session:**

```
building / touching:             read these PRD sections:
  pipeline + conversation agent   §3, §6, §7
  router                          §6, §4.1, §13
  fast strategy                   §4.2, §10, §11, §12
  react strategy                  §4.3, §12, §12.1
  deep agent — planning           §5, §6, §7
  deep agent — execution          §5, §8, §9.3
  deep agent — codified workflow  §5.4
  skills                          §11, §11.1, §11.2, §11.3
  tools / MCP                     §12, §9.4
  validation                      §13
  tracing                         TRACE_SCHEMA.md + PRD §15
  models                          §10
  storage                         §14, §3.7
  sandbox                         §9.2
  e2e journeys                    §17.1
```

**ARCHITECTURE.md** — read at every phase start (it's short). Update only when a
component ends up genuinely different from what's described, or to fill in
"(pending)" sections as things land. Changes will be rare — the architecture
is settled; this doc describes it.

---

## 4. Critical rules — never violate

```
raw SDK only             no LangChain or agent framework (PRD §3.6)
freeze trace schema      before writing any strategy code (build step 1)
actions_taken = []       always empty in WS1 — there is an acceptance test
source-agnostic store    store.get_user_skills(user_id) — never hardcode
                         a repo path (PRD §11.2)
hard cap in CODE         fix-and-verify cap is a real counter, not a prompt
                         (PRD §9.3)
trace on failure         written even on unhandled failure — top-level handler
                         (PRD §15)
single writer of state   conversation state: conversation agent only (PRD §6)
lead owns plan store     only the lead reads/writes plans (PRD §7)
documentation            never written by the main session or any Opus agent.
                         always delegated to doc-keeper, no exceptions.

git discipline        conventional commits after every completed step.
                      push to origin after every phase milestone.
                      branch per phase: phase-0, phase-1, etc.

build model         /model opus for all phases. Haiku only for the 
                    router classifier (that's a runtime config, not here).
```

---

## 5. Open decisions (do not invent — use the default, flag it)

```
which two MCPs          default: Jira, Confluence
ReAct step limit        default: 10
fix-and-verify cap      default: 5
low-confidence routing  default: ask for clarification
container runtime       confirm with platform team
Q1: user self-author?   policy — does not block POC build
```

---

## 6. Resolved decisions

> Decisions we have made and locked in. Each says what the issue was and what we
> decided. New resolved decisions go here (or, if narrowly phase-specific, the
> PHASE_PLAN.md decision log).

```
D1 — StrategyResult.next_state          RESOLVED 2026-06-23
  Issue:   the pipeline hardcoded the post-strategy conversation state to IDLE,
           so a strategy had no way to pause (AWAITING_INPUT) or stay BUSY.
  Decided: add a defaulted field next_state: ConversationState = IDLE to
           StrategyResult; the pipeline now transitions to result.next_state.
           Fast/ReAct are unchanged (default IDLE); the deep agent will return
           AWAITING_INPUT / BUSY in later phases. Implemented + tested.

D2 — frozen-dataclass mutable dict fields  RESOLVED 2026-06-23 (accept as-is)
  Issue:   ToolCall.input_params and Environment.mcp_server_versions are dict
           fields on frozen dataclasses; frozen=True does not freeze dict
           CONTENTS, so they can be mutated in memory.
  Decided: accept as-is, no hardening. to_dict() deep-copies on persist, so the
           written trace and integrity hash are safe; the system is
           single-threaded / single-conversation by design. No code change.

D3 — LLM-call builder ergonomics         RESOLVED 2026-06-23
  Issue:   recording an LLM call was fully manual (hand-pick the llm-N ref,
           add_blob, wire output_ref, record) — error-prone and about to be
           repeated by every strategy.
  Decided: add TraceBuilder.record_llm_call_with_blob(...) — auto-assigns
           sequential llm-N refs, stores the output blob, wires output_ref, and
           returns the ref. Landed BEFORE the fast strategy's first real call.
           Raw record_llm_call kept. Implemented + tested.

A — user-skill store: no external Bitbucket   RESOLVED 2026-06-24
  Issue:   the PRD default was a Bitbucket test repo as the POC user-skill
           source; unnecessary external dependency for a POC.
  Decided: POC user-skill store will be a LOCAL source behind the
           source-agnostic interface. No Bitbucket dependency. Lands in 2b.

B1 — strategies receive TraceBuilder via context  RESOLVED 2026-06-24
  Issue:   strategies needed a way to record llm_calls and cost into the
           per-request trace owned by the pipeline.
  Decided: add a `trace: TraceBuilder` field to StrategyContext. The strategy
           records into it; the pipeline remains the sole finaliser/writer
           (trace-on-failure invariant preserved; partial trace survives a
           mid-run crash). Implemented + tested.

C — thinking is off on the fast call       RESOLVED 2026-06-24
  Issue:   whether to enable extended thinking on the fast strategy's LLM call.
  Decided: thinking OFF for Phase 2 fast path (latency — fast = one pure-
           reasoning call, no tools). Temperature not sent (recorded as 1.0
           default for model-agnostic auditing).

D — router classifier stays a stub (Phase 2)  RESOLVED 2026-06-24
  Issue:   whether to build the real Haiku classifier in Phase 2.
  Decided: stub remains (everything routes to fast); the real cheap-model
           classifier is deferred to Phase 3 when react becomes a distinct
           routing target.

Cost pricing source                        RESOLVED 2026-06-24
  Issue:   how to price LLM calls for cost tracking in the trace.
  Decided: config/pricing.yaml — a versioned companion to models.yaml with
           per-million-token rates and a version string recorded in every
           trace's cost block. Fail-fast on unpriced model. Implemented.

E — user-skill scope is user-scoped / cross-conversation  RESOLVED 2026-06-24
  Issue:   clarify whether user skills are session-scoped or user-scoped.
  Decided: user skills are keyed by user_id (store.get_user_skills(user_id)),
           available across ALL of that user's conversations, read fresh at
           each request. NOT session-scoped. Session-scoped data is the
           conversation history in the conversation store — a separate,
           already-built thing. Strategy + org skills are always-on
           (dev-controlled, ship with code); user skills are always-on for
           that user across all conversations.

F — milestone 2b split into two stages    RESOLVED 2026-06-24
  Issue:   scope creep risk if user-skill ingestion mixed with the core
           three-tier composition build.
  Decided: Stage 1 — dev-controlled tiers: build fragment loader, composer,
           registry, store interface (LocalSkillStore returns empty user tuple
           from day one). Wire FastStrategy. Full three-tier composition live.
           Stage 2 — user-skill ingestion: a write-path helper OUTSIDE the
           request pipeline (copy + parse-check .md into
           data/user_skills/<user_id>/). Zero change to Stage 1 read path.
           Demonstrates source-agnostic additive write-path (PRD §11.2).
           Minimal — no validation/security gate (POC; Q1 deferred).

G — skills_resolved populates existing FROZEN block  RESOLVED 2026-06-24
  Issue:   confirm whether 2b requires a trace schema change.
  Decided: no schema change. The SkillRef, SkillsResolved dataclasses and
           TraceBuilder.set_skills_resolved / finalise wiring were already
           built in 2a. Milestone 2b POPULATES the frozen skills_resolved
           block; it invents nothing new in the schema.

H — doc reconciliation (Bitbucket→LOCAL; trace prose team→user)  RESOLVED 2026-06-24
  Issue:   PRD §11.2/§11.3 and ARCHITECTURE.md §10 still described Bitbucket
           as the POC user-skill source (superseded by decision A). TRACE_SCHEMA.md
           prose (~lines 349, 355) said "team" skills where the frozen JSON keys
           say "user_skills" — prose/key mismatch.
  Decided: PRD and ARCHITECTURE updated to describe LOCAL directory store.
           TRACE_SCHEMA.md prose-only correction (team→user); NO schema shape
           change; freeze intact. Human explicitly authorised the frozen-file
           prose touch.

I — ingest write path + user_skill_dir containment helper  RESOLVED 2026-06-24
  Issue:   user-skill ingestion needed a shared containment guard (empty user_id
           was resolving to the store root — a real bug found by python-reviewer).
  Decided: extracted user_skill_dir(root, user_id) helper into store_interface.py;
           returns None for empty or traversal user_ids. LocalSkillStore returns
           empty tuple; ingest raises ValueError. add_user_skill writes
           <store_root>/<user_id>/<name>.md entirely outside the request pipeline.
           Fixed + covered by new tests on both read and write sides.

J — router classification rubric            RESOLVED 2026-06-26
  Issue:   the router needs a concrete, reliable basis to classify a request
           into fast / react / deep that is skill-blind (per D10) and minimises
           misroutes.
  Decided: a layered rubric. FIRST, deterministic pre-checks in code (before
           the model): a paused deep agent for this conversation
           (is_continuation + pending_plan_id) -> deep (resume); an attachment
           present -> react. THEN a cheap Haiku classifier answers two yes/no
           questions:
             Q1 — Does answering require fetching external data or taking any
                   action beyond pure reasoning?  No -> fast.  Yes -> Q2.
             Q2 — Is the work substantial enough to warrant showing a plan and
                   getting the user's confirmation before executing?
                   No -> react.  Yes -> deep.
             (Soft guidance inside Q2: a plan that would be pure guesswork
             leans react; a big decomposable task whose plan can be sketched
             and revised leans deep — an input to the judgment, not a separate
             gate.)
           Low confidence on either question -> ask for clarification (the
           defaulted low_confidence_action).
  Mapping: fast = no external data (pure reasoning, one call); react = needs
           data but not plan-worthy; deep = needs data AND a confirmable plan
           is worth it (deep's defining plan-and-confirm behaviour).
  Why this shape: collapsed from an earlier three-question form — a separate
           "are the steps knowable upfront?" question folded into Q2 because
           the deep agent can re-plan (PlanRevision), so predictability is a
           soft input to plan-worthiness, not a hard gate; avoids mis-routing
           substantial-but-exploratory work to react. Biases toward the cheaper
           tier under ambiguity (matches misroute-cost asymmetry — over-routing
           to deep is the expensive mistake). The react/deep boundary (Q2) is
           the consciously-accepted fuzzy seam; misroutes there are recoverable
           via clarification and continuation.
  Architecture fit: stays skill-blind (D10); records into the FROZEN Routing
           trace block field-for-field (decision; reason = the branch path;
           confidence; classifier_model = haiku; deterministic_override = the
           pre-checks; low_confidence_action; is_continuation / pending_plan_id)
           with NO schema change. Build: Phase 3, replacing the stub (Decision
           D). Treat as a refinable starting rubric — validate/tune once react
           and deep actually run.
```

---

## 7. Come back to (deferred — decide later)

> Things we deliberately deferred to keep the POC moving. Each says what it is
> and what still needs deciding. Revisit at the noted trigger. New deferrals go
> here.

```
D4 — trace-invariant enforcement in code   DEFERRED 2026-06-23 (POC focus)
  What it is: TRACE_SCHEMA invariants are documented but NOT enforced in the
    dataclasses —
      (1) access_mode never "write" (ToolCall / ExecutionEvent /
          ExternalDataAccess),
      (2) ResourceLimits.network always "none" for execution_events,
      (3) AgentInvocation cross-refs (llm_call_ref / tool_call_refs /
          execution_event_refs) must point at refs that actually exist,
      (4) llm_call_ref singular vs plural — an agent can make multiple LLM
          calls; this may need to become llm_call_refs (tuple).
  Still to decide: whether to add __post_init__ guards for (1)-(3) (no
    schema-SHAPE change, safe) and whether (4) warrants amending the FROZEN
    TRACE_SCHEMA.md (requires explicit human sign-off).
  Revisit when: the deep agent (Phase 4) starts emitting agent invocations /
    tool calls / execution events — that is when these invariants first carry
    real weight. Nothing in Phases 2–3 emits them.

D5 — Environment.model_config_version not populated  DEFERRED 2026-06-24
  What it is: the trace Environment block has a model_config_version field
    that is not set. Model SELECTION is not fully reproducible from a trace
    yet (cost IS, via pricing_table_version).
  Still to decide: what to populate it with (models.yaml hash? version?).
  Revisit when: before any external-facing deploy.

D6 — multi-call cost accumulation          DEFERRED 2026-06-24
  What it is: set_cost is last-writer-wins. Fine for the single-call fast
    path, but ReAct/deep-agent (multiple LLM calls per request) need an
    add_cost accumulator that sums across calls.
  Revisit when: Phase 3 (ReAct loop makes multiple LLM calls).

D7 — no max input-length cap on pipeline.process  DEFERRED 2026-06-24
  What it is: there is no input text size limit. A very long message passes
    validation and is sent to the LLM as-is, with unbounded cost.
  Still to decide: add a max_input_length setting and reject oversized inputs
    at validation time.
  Revisit when: before any external-facing deploy.

D8 — trace/blob dirs hold raw user content  DEFERRED 2026-06-24
  What it is: data/traces/ and blobs/ store raw user input_text and full
    response blobs by design (audit). These directories hold user content and
    must be access-controlled.
  Still to decide: document the access-control requirement and ensure the
    deployment guide covers it.
  Revisit when: before any external-facing deploy.

D9 — cache tokens ignored in cost          DEFERRED 2026-06-24
  What it is: prompt caching is not used; cache_creation_input_tokens and
    cache_read_input_tokens are intentionally ignored in cost computation.
  Revisit when: if prompt caching is ever enabled.

D10 — how user skills are delivered across strategies  DECIDED 2026-06-26
  What it is: user skills are user-scoped and strategy-agnostic (cross-strategy)
    — keyed by user_id, never by strategy (builds on decision E). The
    store/registry are shared; any strategy resolves the same user skills.
    DELIVERY differs by strategy, and that difference is the defining line
    between fast and react/deep:
      - fast = skills are ALWAYS-ON: composed into the single system prompt
        (exactly what is built today). Fast is one pure-reasoning call with no
        moment to pull skills on demand — it injects the user's skills always-on
        and the model uses what is relevant. Fast is intentionally tool-less.
      - react / deep agent = user skills are pulled ON DEMAND by the agent
        itself, via a skill tool (list available user skills / read a skill body)
        backed by the registry accessors that already exist (user_skills(user_id)
        + the per-tier accessors). Relevance can only be known once the model
        engages the request (and in the deep agent it emerges mid-execution), so
        the agent pulls as the need surfaces rather than anything pre-selecting.
        These loads are tool calls, so they are recorded in the trace's
        tool_calls block — the "which user skills were used, and when" audit
        comes for free, with no schema change.
      - org + strategy tiers are ALWAYS code-injected, unconditionally — never
        the agent's choice. Org conventions/guardrails and the strategy's own
        instructions must always apply; only the user tier is agent-pulled
        (in react/deep) or always-on (in fast).
      - NO pre-dispatch / router-level skill selector. The router stays
        skill-blind and dumb (it classifies work-shape, not skill relevance);
        pre-selecting skills before the model engages the request was considered
        and rejected.
  Revisit when: nothing to build now — today's fast always-on composition is
    unchanged and correct. The skill tool (and on-demand delivery) is additive
    and lands when react/deep are built (Phase 3+). Revisit when building the
    second strategy.

D11 — cross-strategy escalation mid-run    DEFERRED 2026-06-26
  What it is: a strategy handing off when it discovers the work exceeds its
    shape (e.g. react hits its step cap or realises it needs decomposition ->
    hand to deep; or fast -> react). Considered during the routing design and
    deliberately left OUT of POC scope.
  Consequence of deferring: without it, a misroute degrades rather than
    self-heals — e.g. a deep-sized task mis-routed to react hits react's step
    cap and returns a partial answer instead of recovering. Acceptable for the
    POC (misroutes are recoverable via clarification / a fresh turn).
  Revisit when: hardening beyond the POC, once react and deep both exist and
    graceful misroute-recovery matters.
```

---

## 8. End-of-session update instructions

```
step 1 — PHASE_PLAN.md (always):
  • update this phase's status block (done, working, broken, next step)
  • add a session log entry
  • if an [OPEN] item was resolved, add it to the decision log

step 2 — ARCHITECTURE.md (only if a component differs from what's described
          or a pending section can now be filled in — otherwise skip):
  • update the relevant section

step 3 — PRD.md (only if a design decision changed — rare, deliberate):
  • update the relevant section and flag the change

step 4 — THIS FILE (always):
  • phase COMPLETE (human confirmed + said move on):
      update §1: new phase, NOT_STARTED, new next step, new PHASE DETAIL link
      update §2: mark old phase COMPLETE, new phase as CURRENT
  • phase NOT complete:
      update §1: new status + next step within the phase
      §2 unchanged

step 5 — commit everything
```

**The human confirms phase completion.** Claude Code never self-promotes to the
next phase. Only update to a new phase when explicitly told to move on.

---

*Snapshot only — no history here. Full record: PHASE_PLAN.md.*
