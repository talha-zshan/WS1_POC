# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          4 — Deep agent core
STATUS:         IN_PROGRESS (blocks 4a + 4-seam + 4-loop + 4c + 4b + 4d + 4e
                BUILT + reviewed + green; flagship-groundwork sub-block ALSO
                BUILT + reviewed + green; gating e2e (D12) PASSED live,
                twice; 460 unit+e2e tests + 5 integration tests + the live
                flagship e2e, 95% coverage)
WORKING ON:     block flagship — gating e2e (D12) DONE; the whole D14 web UI
                is DONE (D14-a read-only Jira board tab, D14-b chat tab +
                plan-card/approve, D14-c live progress via SSE + the
                "discuss in chat" ticket handoff), all built by the MAIN
                SESSION under normal TDD, per the REVISED sequencing agreed
                2026-07-05 (PHASE_PLAN.md decision log); showcase
                preparation is ALSO DONE (2026-07-07: a server-side
                live_external_tools toggle so the showcase can be driven
                through the web UI, a real Jira source option behind the
                JiraSource seam, and a board->chat handoff fix so the
                ticket prefill routes to the deep agent); now the showcase
                run itself
NEXT STEP:      the gating e2e, the whole D14 web UI (D14-a/b/c), and
                showcase preparation (live-tools toggle, real Jira source,
                handoff fix) are all DONE — see NOTE below. Remaining: (1)
                the showcase run itself: the deep agent implements a small
                ticket picked from the UI's Jira board tab (thin-reference
                handoff -> plan -> human approves on the plan card ->
                execute -> PR on a new branch), validating the
                Jira-ticket-to-PR flow end to end. (2) full D4 invariant
                sweep + security-reviewer -> human confirms before phase
                close
BLOCKED ON:     nothing
NOTE:           TRACE_SCHEMA.md frozen amendment (Decisions P4-B + K) APPLIED
                atomically at block 4a. Schema file is now up to date.
                4e BUILT + reviewed + green: the REAL lead
                (strategies/deep_agent/strategy.py) replaces the block
                4-seam stub. Turn 1 free-plans with ONE opus LLM call
                (model_source "strategy:deep_agent"); the response is parsed
                by the strict untrusted-output boundary in the new
                planning.py, then structurally validated by the new
                validation/plan.py (non-empty, registered agents, unique
                ids, valid + acyclic dependencies) — either failure halts
                the turn honestly with nothing stored. A passing plan is
                persisted with a content plan_hash and pauses at
                AWAITING_INPUT. Turn 2's continuation IS the approval
                (Decision K.1): the plan is re-hashed and compared against
                its stored hash (tamper/pre-4e-shape -> halted integrity
                checkpoint, never executes; already-approved -> refused, not
                re-executed); only a hash-verified approval calls
                open_write_gate() — the one and only call site in the whole
                codebase — before delegating each step to its block-4d
                specialist via run_specialist in dependency order (with
                dependency-result threading), stopping honestly on a failed
                required step, then synthesising the final answer with one
                more lead LLM call. D10: a new deep-work.md strategy skill
                fragment is composed onto every lead + specialist prompt.
                New non-halting cross_refs + action validation checkpoints
                run on every exit path. No write-capable tools are wired at
                4e (action_tools defaults to empty), so actions_taken stays
                [] in practice even with the gate open — the flagship block
                is what finally exercises a real write.
                364 unit + 5 integration tests (pre-4e) grew to 396 unit+e2e
                (393 unit + 3 e2e) + 5 integration at 4e; ruff+mypy strict
                clean (114 files); verified via `pytest --collect-only`
                (several new test files use parametrize, so a raw
                `grep -c "^def test_"` undercounts). No TRACE_SCHEMA.md
                shape change (3 pre-existing PROSE gaps flagged for later
                human-authorised reconciliation — PHASE_PLAN.md decision
                log).
                FLAGSHIP GROUNDWORK BUILT + reviewed + green (NOT the whole
                flagship block — the gating e2e, D14 UI, showcase run, and
                D4 sweep remain): two code guards plus the three GitHub
                write tools plus live pipeline wiring the flagship e2e will
                use. validation/paths.py (new): check_relative_path, a
                strict textual repo-relative path guard (rejects empty/
                overlong/absolute/drive/UNC/home/backslash paths, "."/".."/
                empty segments, and the full Unicode Cc/Cf control+format
                space) — the matching guard for the writer's
                extract_files() "paths returned UNVALIDATED" contract, for
                a consumer with no local filesystem to resolve against.
                validation/plan.py gains lead_steps_review_gated: any
                write-bearing `lead` step must depend, directly or
                transitively, on a REQUIRED `reviewer` step (an optional
                reviewer is no gate). github_write_tool.py gains three new
                gated WRITE ActionTools completing the D12 journey:
                GitHubCreateBranchTool, GitHubPushFilesTool,
                GitHubCreatePullRequestTool; push_files routes every path
                through check_relative_path before any MCP call and
                refuses in code a push to a protected branch (main/master)
                — the agent cannot bypass the PR by committing straight to
                main. core/live_tools.py (new) + core/pipeline.py gain
                build_pipeline(live_external_tools=True): spawns the real
                GitHub MCP client (fails fast without the PAT), registers
                the read tool, hands the lead the sandbox + gated writes —
                off by default, units/CLI stay fully offline. 455
                unit+e2e (452 unit + 3 e2e) + 5 integration tests green,
                95% coverage, ruff+mypy strict clean. Reviewed by
                python-reviewer, ws1-invariants (19/19 PASS), trace-builder,
                security-reviewer — all HIGH/MED fixed except two accepted
                POC-scope residual risks recorded in PHASE_PLAN.md's
                decision log: (1) the plan-hash/review-gate check the
                plan's SHAPE, not whether the approved step text matches
                the concrete write parameters chosen at execution time;
                (2) the review-gate is an ordering/audit guarantee (a
                required reviewer ran) not a content gate (its verdict
                isn't checked). No TRACE_SCHEMA.md change.
                GATING E2E (D12) PASSED live, twice (2026-07-06) — with a
                K.1 REVISION along the way: the writer specialist is now
                execute-scoped and self-verifying (require_execute_only +
                a real react loop holding ONLY the Docker sandbox, was
                toolless single-shot); the lead's action_tools now hold
                ONLY the three gated GitHub write tools. Execute and write
                live in different agents, so lead_steps_review_gated stays
                sound. Human-approved structural fix, not a prompt patch —
                full story + why in PHASE_PLAN.md's Phase 4 decision log
                (K.1 revision entry, 2026-07-06). tests/e2e/
                test_flagship_journey.py opened real PRs on a new branch of
                this repo; human PR merge is D12's second gate.
                4b BUILT + reviewed + green: WS1's own stdio/JSON-RPC MCP
                client (mcp_client.py, Decision K.1 option-b) spawns a
                digest-pinned github-mcp-server container; GitHubReadTool
                (ExternalDataTool) + GitHubWriteTool (ActionTool, gated by
                the write seam in react/loop.py's _run_tool — refuses a
                WRITE tool when the plan's write gate is closed, records a
                linked ActionTaken on success). ruff+mypy strict clean,
                security-reviewed (PAT never on argv/logged/traced; image
                pinned by digest).
                4d BUILT + reviewed + green: tool-capable specialists
                (researcher/writer/reviewer, claude-sonnet-4-6 via the
                agent-override resolver level) run on the shared
                react/loop.py through agents/base.py's run_specialist(),
                which records an AgentInvocation built straight from the
                LoopResult's returned ref tuples — correct-by-construction
                cross-refs, the lead never hand-assembles them. Loop outcome
                "completed" maps to invocation "success"; other outcomes
                ("step_limit"/"capacity"/"incomplete") are recorded verbatim;
                a loop-raised failure is recorded as an outcome="error"
                invocation with empty ref tuples before re-raising. Researcher
                and reviewer are structurally read-scoped (require_read_only()
                rejects any non-READ tool at construction); writer is toolless,
                single-shot (step_limit=1), and its LLM output IS the
                code_generator (Decision K.1) — extract_files() parses fenced
                `file=<relative-path>` blocks into {path: contents}, paths
                returned UNVALIDATED (consumers must reject traversal/
                absolute paths). No TRACE_SCHEMA.md change; write gate
                untouched (nothing in 4d calls open_write_gate).
                Build order: 4a, 4-seam, 4-loop, 4c, 4b, 4d, 4e, flagship
                groundwork, gating e2e all done; the D14 UI, showcase run,
                and D4 sweep remain.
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

D12 — RESOLVED 2026-07-05 (moved to §6 "Resolved decisions"). Was: write target
  for the e2e build-a-UI journey.

D13 — skill discovery index via `description` frontmatter (+ fast user-skill bloat)
  What it is: user skills are advertised for on-demand loading in react/deep via the
    `user_skills` tool, but the catalog "preview" is currently SCRAPED from the body's
    first non-empty line (chatbot/tools/skill_tool.py `_preview`). A curated, optional
    `description` frontmatter field on skill fragments would be a better discovery index
    (author-controlled, stable). Additive: chatbot/skills/fragment.py `load_fragment`
    already ignores unknown frontmatter keys; SkillFragment would gain a `description`
    field and skill_tool's catalog would use it, falling back to the first-line scrape.
  Fast-specific bloat (the trigger for this): fast injects ALL user-skill bodies
    always-on (one LLM call, no tools), so its system-prompt cost scales with the user's
    skill count. Lazy load CANNOT apply to fast — lazy load needs a discover-then-fetch
    second step that fast structurally lacks (adding a fetch tool would turn fast into
    react). Natural grain that bounds the problem: large procedural skills are
    react/deep-shaped (already lazy + model-selected); the small always-relevant
    personal-context skills fast actually needs are cheap to always-inject.
  Agreed approach: ADD the `description` frontmatter index (small, additive — improves
    react/deep discovery immediately and is the prerequisite for any future fast
    selector). To be slotted in alongside/just before further react/deep user-skill
    work — NOT part of block 4b. DEFER any fast-path cost reduction until fast prompts
    are MEASURED to actually bloat (YAGNI); if/when measured, options are (a) status quo
    bounded set, (b) code-side relevance selection at compose time using the
    `description` field (keeps one call; a code proxy for relevance, weaker than
    model-in-the-loop selection, and a miss is unrecoverable), or (c) let skill-heavy
    requests route to react/deep where lazy load already works. D10 is UNCHANGED (router
    stays skill-blind; model-in-the-loop selection preferred wherever a round-trip exists).
  Revisit when: doing the next react/deep user-skill work (add the frontmatter then), or
    when fast system prompts measurably bloat from large user-skill libraries.
  Grouped in session 2026-07-06 with a new Phase 5 scope item, MCP client
    genericization (config/registry-driven MCP tool registration, replacing
    per-integration edits to pipeline.py/strategy.py) — both are the same
    underlying refinement (config-driven capability registration instead of
    hardcoded wiring). See PHASE_PLAN.md's Phase 5 section and decision log.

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

D15 — plan-approval needs a refine dialogue, not one-shot approve
                                        DEFERRED 2026-07-13 (tested-broken; required Phase 5 item)
  What it is: the deep-agent plan-approval moment needs a multi-turn
    plan-refinement DIALOGUE (approve / refine / cancel each turn; the plan
    persists and can iterate before a final go-ahead) — today ANY turn-2
    continuation is unconditional approval regardless of message text,
    confirmed broken by human testing 2026-07-13. Full detail: Decision
    K.1's 2026-07-13 revision (§6 above) and PHASE_PLAN.md's Phase 5
    section + its 2026-07-13 decision-log entry.
  Revisit when: Phase 5 (deep agent depth).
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
