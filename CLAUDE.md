# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          5 — Deep agent depth
STATUS:         IN_PROGRESS (Phase 4 — deep agent core — CLOSED 2026-07-20,
                human-confirmed; Phase 5 started same day: MCP-client
                genericization is now DONE IN FULL — the MCP-SDK swap, then
                config-driven MCP tool registration at the server level,
                2026-07-21 — a web-UI feature (text attachments +
                user-skill authoring, D13 resolved) also landed 2026-07-21,
                and a further web-UI feature (conversation persistence +
                reopen + a recents sidebar, no database added) landed
                2026-07-22)
WORKING ON:     nothing in progress right now
NEXT STEP:      the remaining PRD steps: failure recovery (§8.1), capped
                fix-and-verify (§9.3), one codified workflow (§5.4); and the
                D16 GitHub read-tool file-content gap (§7 below). Plan
                negotiation (PRD step 24) is ALREADY DONE — it was pulled
                forward into Phase 4 as Decision D15 (see §6 K.1 below)
                rather than built here. Note: an "adding an MCP server"
                developer guide is deliberately still deferred — write it
                once a real second server actually needs the wrapper
                genericization, against whatever pattern that turns out to
                require (YAGNI; see the 2026-07-21 note below).
BLOCKED ON:     nothing
NOTE:           Phase 4 (deep agent core) CLOSED 2026-07-20, human-confirmed.
                TRACE_SCHEMA.md frozen amendment (Decisions P4-B + K) is
                applied; no further schema shape changes landed in Phase 4
                after that. Final Phase 4 state: blocks 4a/4-seam/4-loop/4c/
                4b/4d/4e + flagship groundwork + the gating e2e (D12,
                PASSED live twice) + the whole D14 web UI (chat tab + Jira
                board tab) + showcase preparation were all already BUILT +
                reviewed + green (full detail: PHASE_PLAN.md's Phase 4
                section and decision log — not repeated here now that the
                phase is closed). This session closed the phase with:
                (1) the SHOWCASE RUN — a human-driven run through the web UI
                plus a live 4-turn demo (fast -> react -> deep) that
                implemented Jira ticket FOO-101 end to end and opened a real
                PR (#6, branch foo101/summary-20d1cb68) with actions_taken
                populated (create_branch -> push_files ->
                create_pull_request), validating the Jira-ticket-to-PR flow;
                (2) DECISION D15 — the plan-refinement dialogue — pulled
                forward from Phase 5 (human request: "fix the plan-approval
                bug in this phase and remove it from phase 5") and BUILT +
                reviewed + committed on phase-4 (13ce642, 9d9a83a): the
                turn-2 user action is now an explicit structured
                ApprovalIntent (APPROVE / SUGGEST_CHANGES / ASK / CANCEL,
                chatbot/strategies/base.py) threaded through
                pipeline.process -> StrategyContext -> DeepAgentStrategy._
                resume — never inferred from message text. Only APPROVE
                reaches open_write_gate(); a missing/unknown intent
                defaults to SUGGEST_CHANGES (never APPROVE), matched via an
                exhaustive dispatch ending in assert_never (fail-safe, no
                fall-through-to-approve). suggest_changes revises the plan
                in place and re-pauses; ask answers and re-pauses (plan
                unchanged); cancel discards to IDLE with no LLM call — each
                path records its trace Plan block and runs the cross-ref
                audit. LEAN MODEL (explicit decision): a proposed/refined
                plan stores NO content hash (plan_hash=="" until approval);
                the hash is computed ONCE at approval, as the fingerprint of
                exactly what executes — the old between-turns
                re-hash-and-compare tamper check is INTENTIONALLY DROPPED,
                an accepted POC-scope residual risk (PHASE_PLAN.md decision
                log). New DeepAgentPhase.CANCELLED (state.py) and a
                "cancelled" PlanStatus (plan_store.py); web/chat.py's
                ChatRequest gains a typed `intent` field (422 on a garbage
                value) and PlanView gains `version`; PlanCard.tsx gained
                four affordances (Approve & run / Suggest changes / Ask a
                question / Cancel) and a free-text message during a pause
                now defaults to refine, never silent approval. This
                resolves Decision D15/K.1's 2026-07-13 tested-broken
                finding — see §6 K.1 below. No TRACE_SCHEMA.md shape change.
                (3) PHASE-CLOSE REVIEWS — both PASS: ws1-invariants full
                sweep (all 13 invariants + all four D4 sub-items enforced
                in code; D15 no regressions) and security-reviewer (no
                CRITICAL/HIGH; two new accepted POC-scope LOW notes in the
                decision log). (4) Final test/lint state: 513 unit + 5
                integration + 4 e2e tests (522 total; 516 offline, excluding
                the one live-gated flagship e2e) + 8 frontend Vitest tests,
                ~95% coverage, ruff + mypy --strict clean (verified via
                `pytest --collect-only`, not grep). (5) A NEW Phase 5 item
                surfaced during the showcase demo: the GitHub read tool
                (chatbot/tools/github_read_tool.py) returns file
                metadata/SHAs but not the file text body, so a researcher/
                reviewer can't actually read repo docs — see §7 below.
                Artifacts also landed this session: the WS1 handbook
                (docs/handbook/) and three draw.io architecture diagrams
                (docs/diagrams/).

                PHASE 5 STARTED (same day, 2026-07-20): first item done — the
                MCP-SDK swap. chatbot/tools/mcp_client.py was fully rewritten:
                McpClient is now a SYNCHRONOUS FACADE over the official `mcp`
                Python SDK (ClientSession + stdio_client, v1.28.1), replacing
                WS1's hand-rolled stdio/JSON-RPC 2.0 speaker. Like-for-like
                transport swap only — no strategy, trace schema, plan store,
                or gate logic changed; trace ownership is fully preserved
                (still WS1's own in-process client, not the Anthropic SDK's
                MCP connector — Decision K.1 unchanged). New McpToolClient
                Protocol (call_tool + server_version) is the narrow seam the
                GitHub tools now depend on. github_mcp.py updated at the
                margin (builds mcp.StdioServerParameters); pyproject.toml
                gains mcp>=1.0. Reviews: ws1-invariants CLEAN, security-
                reviewer CLEAN (net improvement — no more raw server stderr
                folded into traces), python-reviewer initially blocked on
                async-bridge robustness, all findings fixed (self-heal on
                session death, loop.close() fd-leak fix, lock-guarded enqueue
                race fix). Two accepted POC-scope residuals recorded in
                PHASE_PLAN.md's decision log (bounded-timeout-vs-completed-
                write ambiguity; asyncio.wait_for-bounded initialize). Tests:
                test_mcp_client.py rewritten (18->10, now against a local
                FastMCP subprocess); the three GitHub tool test files + test_
                live_tools.py inject a shared FakeMcpClient at the client
                level. 505 unit + 5 integration + 4 e2e (514 total; 508
                offline), ruff + mypy --strict clean. The live github-mcp-
                server integration test is being run separately by the human
                — pending/human-driven, not claimed as passed here.

                CONFIG-DRIVEN MCP REGISTRATION (2026-07-21): second and final
                sub-step of the MCP-client-genericization scope item, closing
                it in full. Live MCP tool registration is now config-driven at
                the SERVER level (minimal genericization — connection +
                registration only, wrappers stay hand-written). New
                config/mcp.yaml: per-stdio-server CONNECTION spec (command,
                args incl. the digest-pinned github-mcp-server image,
                required_env) — no tool schemas. New chatbot/tools/
                mcp_config.py's McpConfig: from_file(path), server_names(),
                build_server_params(name) -> mcp.StdioServerParameters
                (env=dict(os.environ)), require_env(name) (fail-fast, names
                only the variable; tolerant of present-but-null/non-list
                fields — clean ValueError, never a raw TypeError).
                chatbot/tools/github_mcp.py's build_github_mcp_client now
                sources its spec from McpConfig instead of the deleted
                _IMAGE/_DOCKER_ARGS constants; require_env("github") replaces
                the inline PAT check. chatbot/core/live_tools.py rewritten:
                per-server github_toolset(client) -> (read_tools,
                action_tools); a _SERVER_TOOLSETS registry (server name ->
                toolset builder); build_live_tools(config=None) iterates
                server_names(), builds a lazy client per server, aggregates —
                raising ValueError (before any spawn) if a configured server
                has no registered toolset. build_live_execution_tools (the
                Docker sandbox — not an MCP server) unchanged. The old
                build_live_read_tools/build_live_action_tools functions are
                REMOVED. chatbot/core/pipeline.py's live_external_tools block
                is now server-agnostic (read_tools, action_tools =
                build_live_tools()), no github import. The GitHub tool
                WRAPPER classes (github_read_tool.py, github_write_tool.py)
                are UNCHANGED — deliberately. Key properties preserved:
                offline default (live_external_tools=False) still registers
                no MCP tools and spawns nothing (actions_taken == [] holds);
                the three GitHub writes are still AccessMode.WRITE
                ActionTools behind the plan-approval write gate (Decision K);
                trace ownership intact. Adding a new MCP server is now: a
                config/mcp.yaml entry + one line in _SERVER_TOOLSETS + that
                server's wrapper classes — no pipeline.py edit. Reviews:
                security-reviewer CLEAN (PAT still off-argv/name-only, digest
                pin preserved byte-for-byte, require_env leaks no value,
                config file holds no secrets); ws1-invariants CLEAN (offline
                actions_taken==[], write gating, trace ownership, fail-fast
                all preserved); python-reviewer Warning then fixed (a
                present-but-null config field used to raise a raw TypeError —
                now degrades cleanly; added coverage for missing-command/
                non-mapping-document/non-list fields). Tests: test_live_
                tools.py grows 4->7 (github_toolset read/action,
                build_live_tools assembles/fails-fast/requires-env, plus the
                two unchanged sandbox tests); two new files, test_mcp_
                config.py (10 tests) and test_github_mcp.py (2 tests). 523
                offline; ruff + mypy --strict clean. Live-validated
                read-only against the real github-mcp-server this session
                (build_live_tools assembled the tools and read a public file
                through the real server); the pytest-marked integration test
                was not separately re-run. FORWARD NOTE (security review):
                build_server_params forwards the FULL process env
                (env=dict(os.environ)) to EVERY configured server, so a
                future second server would also receive the GitHub PAT —
                per-server env scoping is worth reconsidering once server #2
                lands (not a regression; matches prior single-server
                behavior). Full detail: PHASE_PLAN.md's Phase 5 decision log
                ("config-driven MCP registration — minimal").

                TEXT ATTACHMENTS + USER-SKILL AUTHORING (2026-07-21): a
                web-UI feature. web/chat.py's ChatRequest gains attachments
                (bounded <=10 items/<=1 MB text each at the Pydantic
                boundary); size_bytes/sha256 are derived server-side from
                the real content, never a client claim. strategies/react/
                strategy.py no longer refuses attachments (the old honest-
                refusal path is REMOVED) — _attachment_messages folds each
                text attachment into a user-role message the model actually
                sees; the system-prompt hash (audit fidelity) is unaffected.
                New Skills tab (frontend/src/skills/SkillsTab.tsx) + web/
                skills.py's SkillService/router: author one skill inline or
                import up to 5 .md files atomically (409 on any name
                collision, in-batch or against the store), via skills/
                ingest.py's new add_user_skill_content — still entirely
                outside the request pipeline/trace. THIS RESOLVES D13 (§7
                below, was deferred): SkillFragment gains an optional
                description (<=200 chars) that tools/skill_tool.py's catalog
                now shows instead of a scraped first line; a blank
                description is agent-generated at authoring time (skills/
                describe.py's generate_description, one cheap capped LLM
                call, untraced — same accepted pattern as the rest of skill
                ingestion). Reviews: ws1-invariants CLEAN, security-reviewer
                CLEAN after one MEDIUM fix (attachment bounds moved to the
                Pydantic boundary), python-reviewer Blocked then CLEAN after
                a CRITICAL fix (emoji/non-BMP description corruption via
                json.dumps default escaping -> ensure_ascii=False) and a
                HIGH fix (import atomicity — descriptions generated in a
                prepare pass before any write). 547 offline (544 unit + 5
                integration + 4 e2e = 553 total, minus the one live-gated
                flagship e2e); ruff + mypy --strict clean; frontend build +
                18 Vitest (5 new) green. Full detail: PHASE_PLAN.md's Phase
                5 decision log.

                CONVERSATION PERSISTENCE + RECENTS SIDEBAR (2026-07-22): a
                further web-UI feature. NO DATABASE ADDED — core/
                conversation_store.py's flat-JSON store already persisted the
                full history/state/pending_plan_id per conversation; this
                only surfaces it read-only. New ConversationStore.
                list_ids_by_recency() (mtime-desc directory scan) + new
                web/conversations.py's ConversationService: GET /api/
                conversations (recents: id, first-user-message preview,
                message_count) and GET /api/conversations/{id} (full history
                + state + pending_plan_id, and — for a paused conversation —
                the resolved plan card + awaiting_approval, so D15's
                approve/refine/cancel dialogue is reachable after a reopen).
                web/server.py now shares ONE ConversationStore + ONE
                PlanStore between ChatService (writer) and
                ConversationService (reader), which is why a reopened paused
                conversation resolves the same plan a live turn would.
                chat.py's private _plan_view is renamed to public plan_view
                and reused. Hardening (from python-reviewer): _deserialise
                now raises one ValueError on a malformed record instead of a
                raw KeyError (list skips it, get degrades to 404); save() is
                now atomic (temp file + rename). Frontend: App.tsx rewritten
                to a Claude-Desktop-style left rail (nav + New chat +
                Recents list), conversation identity lifted to App
                (activeId); ChatTab now takes a conversationId prop, loads
                that conversation's history on open (restoring the plan card
                if paused, guarded against a stale response by an `active`
                cleanup flag), and calls onTurnComplete to refresh recents
                after each turn. Reviews: ws1-invariants + security-reviewer
                CLEAN (single-writer preserved; path traversal double-guarded
                by validate_identifier; one LOW note — no pagination,
                accepted); python-reviewer Block then CLEAN after fixing one
                CRITICAL (list 500ing on a corrupt file) and two HIGH (get
                had no corruption handling; reopening a paused conversation
                dropped the plan card). New tests/unit/web/
                test_conversations.py (9 tests); test_conversation_store.py
                unchanged (5 tests — the new list/atomic-save/malformed-
                record behaviour is exercised indirectly through
                test_conversations.py, not directly — a gap worth a direct
                unit test later, not blocking); frontend ChatTab.test.tsx +2
                (10 total, 20 Vitest total). 553 unit + 5 integration + 4
                e2e (562 total); 556 offline (excluding the 6 live/infra-
                gated cases: 4 Docker sandbox-integration, 1 live-MCP
                integration, 1 live-stack flagship e2e); ruff + mypy
                --strict clean; frontend build + tsc clean. Full detail:
                PHASE_PLAN.md's Phase 5 decision log
                ("conversation persistence + recents sidebar").
PHASE DETAIL:   → read PHASE_PLAN.md § "Phase 5 — Deep agent depth"
```

---

## 2. Phases at a glance

```
0  freeze & scaffold     COMPLETE
1  the spine             COMPLETE
2  fast path             COMPLETE
3  react path            COMPLETE
4  deep agent core       COMPLETE
5  deep agent depth      IN_PROGRESS   <- CURRENT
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
           originally grouped with (§7 below) is UNCHANGED and still deferred
           — this resolution is the discovery-index half only.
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

D13 — RESOLVED 2026-07-21 (moved to §6 "Resolved decisions"). Was: skill
  discovery index via `description` frontmatter. The description-index half is
  DONE (see §6 above); the fast-specific user-skill-bloat half below remains
  UNCHANGED and still deferred.

D13-bloat — fast user-skill bloat (the remaining, still-deferred half of D13)
  What it is: fast injects ALL user-skill bodies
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

D15 — RESOLVED 2026-07-20 (moved to §6 "Resolved decisions" via K.1's
  2026-07-20 revision note). Was: plan-approval needs a refine dialogue,
  not one-shot approve. Pulled forward from Phase 5 into Phase 4 and built.

D16 — GitHub read tool returns metadata, not file text          DEFERRED 2026-07-20
  What it is: chatbot/tools/github_read_tool.py (via the MCP get_file_contents
    + extract_text_content) returns file METADATA/SHAs but NOT the file text
    body, so a researcher/reviewer specialist cannot actually read repo docs.
    Surfaced during the 2026-07-20 showcase demo — a "summarize the repo"
    deliverable couldn't be verified, so the reviewer honestly blocked (the
    honesty cascade working as designed, not a crash). Worked around in the
    demo with a self-contained deliverable that didn't need to read existing
    repo content; NOT a Phase-4 blocker.
  Still to decide: how to fetch and surface actual file content (base64
    decode + size cap? a different MCP call?) behind the same GitHubReadTool
    seam.
  Revisit when: Phase 5 (deep agent depth) — needed for any specialist work
    that reads existing repo content rather than only writing new files.

D17 — multi-provider LLM support                            DEFERRED 2026-07-22
  What it is: a UI selector to switch the model provider between Claude,
    Gemini, and OpenAI-compatible (incl. GitHub Models — Copilot proper is
    an IDE product, editor-gated auth, not a general inference endpoint, so
    the real target is GitHub Models at github.com/marketplace/models,
    which is OpenAI-compatible). Human decided this is substantial enough to
    be its own phase-worth of work; parked in Phase 6, not folded into
    Phase 5. Tractable because `LLMClient` (`complete` / `complete_with_tools`
    -> `LLMResult`/`LLMToolResult`) is already a narrow waist —
    strategies/router/loops never talk to Anthropic directly, so a new
    provider is an adapter, not a rewire. The real work is four buckets:
    (1) per-provider `complete_with_tools` adapters translating WS1's tool
    defs -> the provider's function-calling format and the provider's
    tool-call response -> `LLMToolResult`, across differing message shapes
    (e.g. Gemini's `contents`/`parts`, `role: model`, separate system
    instruction), stop reasons, and JSON-schema dialects — the bulk of the
    effort/bug risk; (2) `models.yaml`/`pricing.yaml` gain a provider
    dimension, or the fail-fast pricing guard raises; (3) selector plumbing
    — a UI dropdown -> chat request -> pipeline, needing a client
    factory/registry (mirroring the Phase 5 config-driven MCP registration)
    since the LLM client is currently constructed in TWO places
    (`chatbot/core/pipeline.py::build_pipeline`, `chatbot/web/server.py`),
    with per-provider API keys in settings and only configured providers
    offered; the router classifier stays pinned to a fixed provider;
    (4) parity testing of the react/deep tool loops on each provider.
    Switching UX: allowed only at conversation IDLE (not BUSY/
    AWAITING_INPUT) — WS1 re-sends the full transcript every turn (providers
    are stateless; WS1 holds the memory), so a switch never loses context;
    the IDLE gate exists only to avoid splitting one multi-step operation
    (a paused plan authored by provider A, or an in-flight turn) across two
    providers. Capability caveat: an adapter *working* is a different axis
    from the deep agent planning/delegating as well on every model. Rough
    effort: ~1 week for the first alternate provider + a working selector
    end-to-end (2-4 days if OpenAI-compatible, e.g. GitHub Models); ~2-3
    days per additional provider once the framework exists.
  Still to decide: exact factory/registry shape; build order (Gemini vs.
    GitHub Models first — GitHub Models is easiest).
  Revisit when: Phase 6 (journeys & polish). Adjacency worth sequencing
    together: a thin universal transient-retry layer at the `LLMClient`
    seam (bounded retry on 429/5xx/timeout, benefiting all tiers), discussed
    under Phase 5's failure recovery (PRD §8.1) and living at the same seam.
    Full design detail: PHASE_PLAN.md's Phase 6 section and decision log,
    2026-07-22 entry.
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
