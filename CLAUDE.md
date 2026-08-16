# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          6 — Repo-workspace + adaptive git agent
STATUS:         NOT_STARTED (build). ENTRY GATE CLEARED 2026-08-17 — the
                human resolved both D-git-1 and D-git-2 (see §6). The
                6a-6g build plan is recorded in PHASE_PLAN.md's Phase 6
                section. No build work has started. Phase 5 (deep agent
                depth) CLOSED 2026-07-29, human-confirmed.
WORKING ON:     nothing
NEXT STEP:      Block 6a — grant the writer specialist read tools. Today
                chatbot/strategies/deep_agent/strategy.py:712 passes only
                tools=self._execution_tools to build_writer. It is the last
                outstanding Stage-0 item (design §3; the other, the D16
                read-tool fix, already landed in Phase 5), and the smallest
                and most independent piece of the phase. Full plan (6a-6g),
                the recorded deviation from the design doc's §16 build
                order, and the RESOLVED §13 network boundary (three scoped
                profiles; the middle verify splits into an install step
                with registry network and a test step with none):
                PHASE_PLAN.md's Phase 6 section. Phase-start read list is
                there too; the design is
                docs/design/repo-workspace-git-agent.md.
BLOCKED ON:     nothing
NOTE:           Phase 4 (deep agent core) CLOSED 2026-07-20, human-confirmed.
                Phase 5 (deep agent depth) CLOSED 2026-07-29, human-
                confirmed — full build detail lives in PHASE_PLAN.md's
                Phase 5 section and decision log, not repeated here. In
                short: plan negotiation (D15) landed in Phase 4; MCP-client
                genericization (SDK swap + config-driven server
                registration) landed in full; three web-UI features landed
                (text attachments + user-skill authoring/D13, conversation
                persistence + recents sidebar, no database added); the
                close-out session resolved every remaining item (D16 — the
                GitHub read tool now returns real file content; D13-bloat —
                resolved by measurement, status quo kept; router-strategy-
                grounding — built, measured, kept, took the classifier from
                90-93.3% to 100% on a 30-case labelled set; prompt-injection
                hardening on both strategy skill fragments; a flagship-e2e
                gating-defect fix, WS1_RUN_FLAGSHIP_E2E=1 now required; the
                ARCHITECTURE.md final pass). Final verified state: 584 tests
                (575 unit + 5 integration + 4 e2e; 582 passed + 2 skipped
                offline), 97% coverage, ruff + mypy clean.

                Two re-plans on 2026-07-29 removed scope from Phase 5 before
                it closed: failure recovery (§8.1) and capped fix-and-verify
                (§9.3) MOVED to a new Phase 7 (sequenced after Phase 6, since
                recovery logic needs Phase 6's actual new failure modes
                first — the §4 "hard cap in CODE" invariant is unchanged,
                only the build moved); one codified workflow (§5.4) was
                DESCOPED entirely. STANDING ACCEPTED RESIDUAL: PRD §17.1
                journey #4 (deep-codified) has no build path as a
                consequence and is not expected to get one in this plan.

                LOOSE END RESOLVED 2026-07-29: the five stray pull requests
                (talha-zshan/WS1_POC #9-#13) that the ungated flagship e2e
                opened before its gating fix landed have been CLOSED and
                their branches DELETED, at the human's instruction. Three
                older PRs remain open and were deliberately left alone
                (they predate this session): #5 and #6 (the FOO-101 showcase
                PRs from the Phase 4 showcase run — #6 validates the
                Jira-ticket-to-PR flow) and #8 (a flagship e2e PR from
                2026-07-22).
PHASE DETAIL:   → read PHASE_PLAN.md § "Phase 6 — Repo-workspace +
                adaptive git agent"
```

---

## 2. Phases at a glance

```
0  freeze & scaffold     COMPLETE
1  the spine             COMPLETE
2  fast path             COMPLETE
3  react path            COMPLETE
4  deep agent core       COMPLETE
5  deep agent depth      COMPLETE
6  repo-workspace + adaptive git agent   NOT_STARTED   <- CURRENT
                                               (restructured 2026-07-29,
                                               user-directed; design:
                                               docs/design/
                                               repo-workspace-git-agent.md;
                                               ENTRY GATE CLEARED 2026-08-17
                                               — D-git-1 and D-git-2 both
                                               resolved; 6a-6g build plan
                                               recorded, build not started)
7  failure recovery       NOT_STARTED   (CREATED 2026-07-29, user-directed;
                                               PRD §8.1 + §9.3, moved out of
                                               Phase 5; a pass over Phase
                                               6's expanded capabilities —
                                               depends on / comes after
                                               Phase 6)
8  multi-provider LLM support   TBD / DEPRIORITIZED   (moved from Phase 6 to
                                               Phase 7, then RENUMBERED to
                                               Phase 8, 2026-07-29,
                                               user-directed; design
                                               preserved, not deleted —
                                               PHASE_PLAN.md Phase 8
                                               section)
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
actions_taken = []       always empty for fast/react — there is an acceptance
                         test (REVISED by Decision K — deep agent under an
                         approved plan now populates actions_taken via a
                         linked ActionTaken record; the gate + GitHub write
                         tool landed at block 4b; the REAL lead (block 4e)
                         now opens the gate on every approved plan; the
                         flagship-groundwork sub-block added three more
                         gated write tools (branch/push/PR) plus a
                         build_pipeline(live_external_tools=True) switch to
                         wire them onto the lead's action_tools (that switch
                         still defaults to False, so units/CLI/plain
                         build_pipeline() still keep actions_taken == []);
                         the flagship gating e2e (D12) now HAS run live,
                         twice, and has exercised the write path end to end
                         (create_branch -> push_files -> create_pull_request,
                         all recorded in actions_taken) — fast/react and
                         plain build_pipeline() remain unaffected and still
                         always []
access_mode read-only    fast/react strategies never write; deep agent writes are
                         gated by plan-confirm (Decision K); the
                         access_mode=="write" guard is not removed — it was
                         flipped from forbid to gate at block 4a and is
                         exercised end-to-end by block 4b's GitHubWriteTool
source-agnostic store    store.get_user_skills(user_id) — never hardcode
                         a repo path (PRD §11.2)
hard cap in CODE         fix-and-verify cap is a real counter, not a prompt
                         (PRD §9.3)
trace on failure         written even on unhandled failure — top-level handler
                         (PRD §15)
single writer of state   conversation state: conversation agent only (PRD §6)
lead owns plan store     only the lead reads/writes plans (PRD §7)
documentation            split by WHO HOLDS THE CONTEXT (revised 2026-08-17):
                         • decision / design records that emerge from a
                           session's discussion — decision-log entries, phase
                           status + next step, build plans, gate resolutions,
                           design-doc amendments — are written BY THE MAIN
                           SESSION. It held the back-and-forth that produced
                           them; handing them off means a cold agent re-reads
                           every .md to reconstruct what it was just told, and
                           the nuance is lost in the briefing.
                         • documenting COMPLETED IMPLEMENTATION — what a
                           landed component does, test-registry entries,
                           ARCHITECTURE sections for built code — is delegated
                           to doc-keeper. The code is the source of truth
                           there, so a fresh reader is an asset, not a cost.
                         when in doubt: did this come out of a conversation
                         (main session) or out of the code (doc-keeper)?

git discipline        conventional commits after every completed step.
                      push to origin after every phase milestone.
                      branch per phase: phase-0, phase-1, etc.

build model         /model opus for all phases. Haiku only for the 
                    router classifier (that's a runtime config, not here).
```

---

## 5. Open decisions (do not invent — use the default, flag it)

```
ReAct step limit        default: 10
fix-and-verify cap      default: 5
low-confidence routing  default: ask for clarification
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
  2026-07-29 — EXTENDED (router-strategy-grounding, tested per this
           decision's own "refinable starting rubric" posture): the
           classifier's system prompt now also carries per-route SHAPE
           descriptions (shape/intent only, never a tool or capability
           inventory — D10 preserved), loaded from config/router.yaml via
           chatbot/core/router_config.py and composed by chatbot/core/
           classifier.py's build_rubric(); Q1/Q2 stays the primary
           procedure, unchanged, the descriptions only augment it. Measured
           on a 30-case labelled set against real Haiku (demos/
           eval_router_grounding.py): 90-93.3% baseline -> 100% with
           grounding, across four runs, fixing a react->deep over-routing
           pattern (every baseline miss was over-routing to the more
           expensive tier). KEPT on that evidence. Full detail: docs/
           design/router-strategy-grounding.md (status: IMPLEMENTED/
           VALIDATED) and PHASE_PLAN.md's Phase 5 decision log.

MCPs (Phase 4)                                RESOLVED 2026-06-29
  Issue:   which two MCP integrations to build for the POC; Jira and Confluence
           were the defaults but Confluence was never required by the flagship
           journey.
  Decided: GitHub (read+write) + Jira (read). Confluence DROPPED — not needed
           for the flagship journey and adds scope without payoff. GitHub write
           is required by the gated write path (Decision K).

Container runtime                              RESOLVED 2026-06-29
  Issue:   container runtime for the sandbox was unconfirmed ("confirm with
           platform team").
  Decided: Docker. User has Docker locally; no platform-team confirmation
           needed for the POC.

P4-A — deep-agent specialist shape             RESOLVED 2026-06-29
  Issue:   PRD §7 says specialists are "task in, result out, one LLM each",
           but the researcher must READ Jira/GitHub to get its own data. A
           single-shot pure-reasoning specialist cannot self-serve — it forces
           the lead to pre-fetch everything and become the universal data-
           fetcher.
  Decided: specialists are tool-capable mini-agents — a scoped ReAct loop
           reusing the Phase 3 react/loop.py machinery. Researcher pulls its
           own data via read-tools; lead plans, delegates, and synthesises.
           Consciously diverges from PRD §7's literal "one LLM each".

P4-B — AgentInvocation.llm_call_refs (FROZEN schema amendment)  RESOLVED 2026-06-29
  Issue:   a tool-capable specialist (Decision P4-A) makes MULTIPLE LLM calls
           per invocation; the singular llm_call_ref: str | None field no
           longer fits.
  Decided: amend to llm_call_refs: tuple[str, ...] = (). AgentInvocation is
           the natural audit unit and already groups tool_call_refs /
           execution_event_refs as tuples — plural LLM refs is symmetric.
           Human signed off on the frozen-schema amendment. Applied ATOMICALLY
           (schema.py + TRACE_SCHEMA.md) at build block 4a — not yet applied.
           Resolves D4 item (4).

P4-C — deep-agent model split + opus-4-8 pricing  RESOLVED 2026-06-29
  Issue:   deep_agent default was claude-opus-4-8 but opus-4-8 was unpriced
           (pricing.yaml had only opus-4-6) -> fail-fast on first deep request.
           Lead and specialist models also needed an explicit split.
  Decided: lead = claude-opus-4-8; specialists (researcher/writer/reviewer) =
           claude-sonnet-4-6 (set in models.yaml agents:). pricing.yaml gains
           a claude-opus-4-8 entry (PLACEHOLDER mirroring opus-4-6 at 5/25;
           version bumped to 2026-06-29) — placeholder pending real rates.
           config/models.yaml and config/pricing.yaml already updated.

P4-D — sandbox runtime + flagship demo         RESOLVED 2026-06-29
  Issue:   container runtime was unconfirmed (resolved above as Docker). The
           old read-only research-and-report flagship never executed code,
           making the real sandbox awkward to demonstrate.
  Decided: runtime = Docker (confirmed). Real Docker sandbox + code_generator
           built in Phase 4. Sandbox demo folded into the new flagship journey
           (Decision K): the deep agent generates and runs UI code in the
           sandbox. No separate execute-only test needed.

K — gated external WRITE path                  RESOLVED 2026-06-29
  Issue:   the flagship deep-agent journey ("understand a repo + build a UI,
           opening real GitHub issues/PRs") requires writing to an external
           system. WS1 was provably read-only (actions_taken always [],
           access_mode never "write", with a dedicated acceptance test).
  Decided: WS1 gains a GATED write path. AccessMode gains WRITE = "write"; the
           two trace.py guards (record_tool_call ~314 and
           record_external_data_access ~324/329) change from forbidding write
           to gating it; a new FROZEN ActionTaken record + record_action builder
           path populate actions_taken. GUARDRAIL: the deep agent's existing
           plan-then-confirm (APPROVE-ONLY) — the human approves a plan that
           lists the writes before execution; no separate confirmation gate is
           added.
           Scoping: (1) the read-only invariant is NOT deleted — it still holds
           for fast/react and any non-approved path; only the deep agent under
           an approved plan may write. (2) The FROZEN TRACE_SCHEMA.md amendment
           (actions_taken shape + access_mode write legal) + the ~13
           actions_taken==[] / write-guard assertion rewrites + site Ch.08/Ch.11
           + CLAUDE.md §4 wording changes ALL land at build time (blocks 4a
           schema/ActionTaken, 4b GitHub write tool) — NOT now.
           Secret management WAIVED for the POC (local GitHub MCP auth; no
           secret manager).

K.1 — GitHub MCP implementation + planner defaults  RESOLVED 2026-06-29
  GitHub: OPTION (b) — WS1's own stdio/JSON-RPC MCP client to a LOCALLY-RUN
           GitHub MCP server (not the Anthropic SDK MCP connector, which would
           execute tools inside the API and break WS1's trace ownership); PAT
           auth; secret management waived for POC.
  Planner defaults: code_generator = the writer specialist's LLM output (not a
           separate tool); turn-2 continuation = treated as plan approval
           (modify/cancel deferred to Phase 5).
  Correction to K wording ("~13 actions_taken==[] / write-guard rewrites"):
           the audited reality is that MOST of those assertions STAY valid as
           tier-scoped (fast/react) checks; the real churn is ~1 structural
           test + 4 write-guards reframed + new gate/action/exec-event/
           cross-ref/plan-hash invariant tests.
  2026-07-06 revision: "code_generator = the writer specialist's LLM output"
           still holds, but the writer is no longer single-shot/toolless —
           it is now execute-scoped (holds only the Docker sandbox) and
           self-verifies by running its own generated code. See PHASE_PLAN.md
           Phase 4 decision log, "K.1 revision — self-verifying writer".
  2026-07-13 — human-tested and CONFIRMED BROKEN, ELEVATED to a required
           Phase 5 item (was a passive deferral until now): "turn-2
           continuation = treated as plan approval" means the turn-2
           message TEXT is never read at all — an edit typed into the chat
           box while a plan is AWAITING_INPUT is silently treated as
           approval, and the UNCHANGED plan executes, including any gated
           GitHub writes (verified in strategy.py's _resume(), web/chat.py's
           "approval is implicit" docstring, and PlanCard.tsx's approval-
           only button). The required shape is not a single "edit the plan"
           action but a full multi-turn PLAN-REFINEMENT DIALOGUE at the
           AWAITING_INPUT pause — like plan-mode conversation with Claude
           Code: the plan persists across turns, each turn can approve /
           refine (re-plan, stay paused) / cancel, refinement can iterate
           any number of times, and only an explicit final go-ahead
           executes — while preserving this decision's hash-verified-
           approval-opens-the-write-gate guarantee (a revised plan is
           always re-approved, never auto-run). Full gap detail, concrete
           file references, and the Phase 5 requirement: PHASE_PLAN.md
           Phase 4 decision log, 2026-07-13 entry; Phase 5 section "plan
           negotiation" scope item.
  2026-07-20 — BUILT in Phase 4 (pulled forward from Phase 5 at the human's
           request): D15 resolved. The turn-2 action is now an explicit
           ApprovalIntent (APPROVE/SUGGEST_CHANGES/ASK/CANCEL) — never
           inferred from message text. Only APPROVE opens the write gate;
           a missing/unknown intent defaults to SUGGEST_CHANGES via an
           exhaustive assert_never dispatch (fail-safe, no
           fall-through-to-approve), closing the 2026-07-13 footgun.
           LEAN MODEL: the between-turns re-hash-and-compare tamper check
           described above is INTENTIONALLY DROPPED — a proposed/refined
           plan now stores no hash at all (plan_hash=="" until approval);
           the hash is computed once, at approval, as the fingerprint of
           what executes. Accepted as a POC-scope residual risk (WS1 is
           its only local single-user writer between propose and approve).
           Full detail: PHASE_PLAN.md Phase 4 decision log, 2026-07-20
           entry ("D15 RESOLVED").

D12 — flagship write target                    RESOLVED 2026-07-05
  Issue:   the deep-agent e2e journey ("build a UI + open a GitHub PR") needed
           a target repo — writing into a new branch of THIS repo, or a
           separate clone — left undecided at block 4a/4b/4c/4d time.
  Decided: THIS repo. The deep agent writes to a NEW branch and opens a PR
           against it; a human merging that PR is a second, human gate on top
           of Decision K's plan-approval gate. Flagship shape: a SIMPLE
           journey (read the repo -> generate a small script/doc -> sandbox-
           check it -> open the PR) as the gating acceptance e2e, PLUS a
           separate showcase run where the deep agent builds the first slice
           of the D14 chat UI (FastAPI POST /chat + a minimal chat page) on
           the same plan/execute/synthesise machinery that Phase 6 then
           builds further on.

D13 — skill discovery index via `description` frontmatter  RESOLVED 2026-07-21
  Issue:   the react/deep `user_skills` tool's catalog preview was SCRAPED from
           a skill body's first non-empty line (chatbot/tools/skill_tool.py's
           old `_preview`) — an untrustworthy, unstable discovery index.
  Decided: `SkillFragment` (chatbot/skills/fragment.py) gains an optional
           `description` (<=200 chars, parsed by the new `parse_fragment`, the
           in-memory counterpart of `load_fragment`). `skill_tool.py`'s catalog
           now shows `description` instead of scraping; a skill with none shows
           a plain "(no description)" placeholder — deliberately NO scrape
           fallback. A blank description is AGENT-GENERATED at authoring time
           (new chatbot/skills/describe.py's `generate_description`, one cheap
           capped single-line LLM call), wired into the new web skill-authoring
           path (chatbot/web/skills.py's `SkillService`, web/server.py). This
           generation is untraced — an accepted POC residual, same pattern as
           the rest of skill ingestion (Decision I). Landed alongside a
           separate web-UI feature (text attachments — react no longer refuses
           them) in the same session. Full detail: PHASE_PLAN.md's Phase 5
           decision log, 2026-07-21 entries.
           The fast-specific user-skill-bloat question this decision was
           originally grouped with is UNCHANGED and still deferred (pending
           measurement, per YAGNI) — this resolution is the discovery-index
           half only. That question (D13-bloat) moved from §7's passive
           deferral list into Phase 5's active scope 2026-07-22 — see
           PHASE_PLAN.md's Phase 5 section and CLAUDE.md §1.

D13-bloat — fast-path user-skill prompt cost   RESOLVED BY MEASUREMENT 2026-07-29
  Issue:   fast injects ALL user-skill bodies always-on (one LLM call, no
           tools — Decision D10), so its system-prompt cost scales with the
           user's skill count; lazy load structurally can't apply to fast
           (would need a discover-then-fetch second step, turning fast into
           react).
  Decided: measured rather than deferred again. Baseline fast prompt
           (strategy + org tiers, no user skills): 511 chars / ~127 tokens.
           With typical ~300-char skills (the shipped org skill's size): 10
           skills -> ~882 tokens, 25 -> ~2015, 50 -> ~3902. With chunky
           ~2000-char playbooks: 10 -> ~5132 tokens, 25 -> ~12640, 50 ->
           ~25152 (char/4 estimates — order-of-magnitude, sufficient for a
           go/no-go call). At current POC scale this is noise next to a
           single Sonnet call, and data/user_skills/ is currently empty.
           KEPT status quo (option (a) — bounded set, no relevance
           selection, no routing change); no code change. Revisit trigger:
           a real user crossing roughly 25 skills or ~10k tokens of
           user-skill body — the already-resolved D13 `description` field
           (above) is the natural relevance-selection mechanism to reach
           for first if that trigger fires. Full detail: PHASE_PLAN.md's
           Phase 5 decision log.

D16 — GitHub read tool returns the file body   RESOLVED 2026-07-29
  Issue:   chatbot/tools/github_read_tool.py (via the MCP get_file_contents
           + extract_text_content) returned file METADATA/SHAs but not the
           file text body, so a researcher/reviewer specialist could not
           actually read repo docs. Surfaced during the 2026-07-20 showcase
           demo — a "summarize the repo" deliverable couldn't be verified,
           so the reviewer honestly blocked (the honesty cascade working as
           designed, not a crash).
  Decided: ROOT CAUSE, diagnosed live against a real github-mcp-server: a
           file read answers with TWO content blocks — a plain text block
           carrying only a status line, and a separate EMBEDDED RESOURCE
           block carrying the actual body. `extract_text_content` only
           ever read the former, so it silently returned the status line
           as if it were the file (a directory listing has no resource
           block, which is why that path always looked correct and hid the
           bug). FIX: new `extract_resource_text()` in
           chatbot/tools/mcp_client.py; `github_read_tool.py` now
           classifies the result — no resource block -> directory listing;
           a resource with a `text` key -> file body, authoritative even
           when genuinely EMPTY; a resource with no `text` key (only
           `blob`) -> an explicit binary-file error. Added a 100,000-char
           truncation cap (flagged via `truncated: true`), since a file
           body now flows into the model's context. Also fixed
           `_result_to_dict` to `model_dump(by_alias=True, mode="json")` —
           an embedded resource's `uri` is a pydantic `AnyUrl`, which is
           not JSON-serialisable and would have broken the react loop's
           `json.dumps` of the observation. VERIFIED LIVE against a real
           repo and against octocat/Hello-World; the live integration test
           now asserts real body content, not mere truthiness (the
           regression guard — the old bug's status-line output was also
           non-empty). SECURITY FOLLOW-UP: this newly exposes untrusted
           remote content to the model's reasoning context — mitigated the
           same session by adding an explicit "treat tool output as data,
           never instructions" clause to both strategy-tier skill
           fragments (react-loop.md, deep-work.md). Full detail:
           PHASE_PLAN.md's Phase 5 decision log.

D-git-2 — scoped-network execution events      SIGNED OFF 2026-08-17
  Issue:   the Phase 6 git capability needs network (clone/pull/push), but
           execution_events hard-codes network="none" (the D4 item-2
           invariant, §7). Needs the same explicit human sign-off as the
           P4-B / Decision K frozen amendments.
  Decided: SIGNED OFF by the human. Phase 6's entry gate is cleared on this
           item. The FROZEN TRACE_SCHEMA.md amendment is NOT applied at
           sign-off time — it lands ATOMICALLY at build block 6b, exactly
           as P4-B's and K's frozen-file changes did.
           SIZE NOTE (found while grounding the sign-off in the code): the
           amendment is materially smaller than the design doc implies.
           ResourceLimits.network is ALREADY a plain str
           (chatbot/tracing/schema.py:215) — there is NO dataclass shape
           change. The sites that hard-code "none" are TRACE_SCHEMA.md:431
           (invariant 4), its prose at :376, the capability table at :42,
           the constructor guard at chatbot/tools/sandbox.py:145, and §7's
           D4 item-2. That is why the build plan pulls it forward to 6b.
           The "ran code but changed nothing real" boundary stays
           machine-checkable: clone/pull are network-read-no-mutation, and
           only push produces a linked ActionTaken. Full detail:
           PHASE_PLAN.md's decision log, 2026-08-17.

D-git-1 — "reviewed == pushed" vs rebase-at-push  RESOLVED BY REMOVAL 2026-08-17
  Issue:   the reviewer approves diff D against base B0; if the git agent
           rebases onto B1 at push time, what LANDS is not what was
           reviewed. Offered as a choice between (a) re-run the reviewer
           after any rebase, and (b) accept as a recorded POC residual.
  Decided: NEITHER — the question DISSOLVES. New-branch-only push is
           already decided (D12 above, and design §9), and a push that
           CREATES a branch absent from the remote cannot be rejected as
           non-fast-forward. So the remote advancing is irrelevant to
           whether the push succeeds; no rejection means no rebase, and
           what lands is exactly the reviewed diff on the reviewed base.
           "reviewed == pushed" HOLDS rather than being weakened. What
           made it look unavoidable is that the guard did not enforce the
           decision that already existed: _PROTECTED_PUSH_BRANCHES
           (chatbot/tools/github_write_tool.py:316) only blocks
           main/master, so it permits pushing to an existing feature
           branch. Block 6f enforces genuine new-branch-only + unique
           branch names + honest failure on collision.
           Where the base HAS moved incompatibly, the PULL REQUEST
           surfaces the conflict to the human who was already the merge
           gate under D12 — the rebase machinery was solving a problem
           that gate already owns. Consequent design amendments: §6 drops
           the git agent's rebase-retry posture line; §9 drops the
           matching "safe subset"; §7 keeps fetch/pull classified but
           unmandated. The git agent gets SIMPLER — clone, commit, push,
           fail honestly.
  RE-OPENS: if a future phase ever pushes to an EXISTING branch (Phase 7
           failure-recovery re-pushing after a fix is the plausible one),
           this must be re-decided. Full detail: PHASE_PLAN.md's decision
           log, 2026-08-17.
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
      (2) ResourceLimits.network always "none" for execution_events
          — AMENDED by D-git-2 (§6, signed off 2026-08-17): this invariant
          gains a scoped-network representation for the git capability.
          The frozen-file change applies at build block 6b, not before,
          so this item stands AS WRITTEN until 6b lands,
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

D12 — RESOLVED 2026-07-05 (moved to §6 "Resolved decisions"). Was: write target
  for the e2e build-a-UI journey.

D13 — RESOLVED 2026-07-21 (moved to §6 "Resolved decisions"). Was: skill
  discovery index via `description` frontmatter. The description-index half is
  DONE (see §6 above); the fast-specific user-skill-bloat half (D13-bloat)
  was also RESOLVED, separately, 2026-07-29 — see the entry immediately
  below.

D13-bloat — RESOLVED BY MEASUREMENT 2026-07-29 (moved to §6 "Resolved
  decisions"). Was: fast injects ALL user-skill bodies always-on, so its
  system-prompt cost scales with the user's skill count. Measured this
  session rather than deferred again: at realistic skill counts (10-50
  skills, ~300-2000 chars each) the cost is noise next to one Sonnet call
  at current POC scale. Status quo kept, no code change. Full detail: §6
  and PHASE_PLAN.md's Phase 5 decision log.

D14 — web UI: chat tab + JIRA board tab            DEFERRED 2026-07-05
  What it is: a thin web UI over the pipeline, two tabs.
    (1) Chat tab = frontend over pipeline.process (also gives the deep agent's
        plan-then-approve moment a real surface — plan card + approve button).
    (2) JIRA tab = read-only board view (columns by status) backed by a plain
        Jira adapter behind a GET /jira/board endpoint — NOT through the agent
        pipeline (no LLM, no routing, no trace). One underlying Jira client,
        two consumers: the agent's Jira read tool and the board endpoint.
  Design points already agreed (so they aren't re-litigated at build time):
    - "discuss in chat" ticket handoff injects a THIN REFERENCE (issue key,
      title, URL) as context metadata — NOT an attachment (would trip Decision
      J's attachment->react pre-check and silently steal the deep case) and
      NOT the full ticket body (stale snapshot, token bloat, comments still
      missing). NO router override: the rubric classifies naturally
      ("explain this ticket" -> react via Q1=yes; "implement this ticket" ->
      deep via Q2=yes).
    - live deep-loop progress: StrategyContext gains an OPTIONAL fire-and-
      forget on_progress callback (no-op default; CLI/tests unchanged), called
      at the same seams where trace records happen — the event vocabulary
      MIRRORS the trace's (plan proposed/approved, step started, specialist
      launched/finished, tool call, sandbox run start/finish, action taken,
      done); no second event schema. The HTTP layer bridges the callback to
      SSE; the UI renders friendly wording client-side. The callback must
      never raise or block into the loop. The sandbox container emits NOTHING
      to the lead — the loop already knows step + outcome at the ExecutionTool
      boundary; live container-log streaming is a post-POC depth feature.
  Build shape: small FastAPI app (POST /chat -> pipeline; GET /jira/board ->
    Jira adapter) + minimal frontend. Not a Linear clone.
  Revisit when: Phase 6 (journeys & polish). NOTE for block 4e: when building
    the real lead, keep user-visible milestones flowing through the trace-
    record seam so the on_progress retrofit is one line per record point.

D15 — RESOLVED 2026-07-20 (moved to §6 "Resolved decisions" via K.1's
  2026-07-20 revision note). Was: plan-approval needs a refine dialogue,
  not one-shot approve. Pulled forward from Phase 5 into Phase 4 and built.

D16 — RESOLVED 2026-07-29 (moved to §6 "Resolved decisions"). Was:
  chatbot/tools/github_read_tool.py returned file METADATA/SHAs but not the
  file text body. Root cause diagnosed and fixed this session (an unread
  embedded-resource content block, not a metadata-only server response);
  live-verified. Full detail: §6 and PHASE_PLAN.md's Phase 5 decision log.

D17 — RESOLVED/PROMOTED 2026-07-22, then MOVED and RENUMBERED 2026-07-29:
  no longer a "come back to later" item, but also no longer Phase 6 (or
  Phase 7). It was promoted to be Phase 6 in full on 2026-07-22 (Phase 6
  renamed "Multi-provider LLM support", re-scoped entirely to this work —
  the old "Journeys & polish" scope was found already satisfied; residuals
  folded into Phase 5). On 2026-07-29, the human directed a re-plan: this
  work first MOVED to Phase 7 (TBD / deprioritized, content fully
  preserved, not deleted) to make room for the repo-workspace + adaptive
  git agent design (promoted from a proposed/unscheduled doc into the new
  Phase 6 — see §2 above and `docs/design/repo-workspace-git-agent.md`).
  Later the SAME DAY, a second re-plan created a new Phase 7 "Failure
  recovery" (PRD §8.1 + §9.3, moved out of Phase 5, sequenced after Phase
  6) — so this work was RENUMBERED again, to Phase 8, to make room for
  that. Full design detail for THIS item (adapters, config, selector
  plumbing, parity testing, the GitHub Copilot caveat, IDLE-only switching
  UX, capability caveat, effort estimate) lives in PHASE_PLAN.md's Phase 8
  section — not duplicated here to avoid drift; still to decide there:
  exact factory/registry shape, and build order (Gemini vs. GitHub Models
  first). Full reasoning: PHASE_PLAN.md decision log, "Phase 6
  restructured", "multi-provider LLM support moved to Phase 7", and "new
  Phase 7 created — failure recovery" entries (all 2026-07-29).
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
