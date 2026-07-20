# WS1 — Phase Plan & Build Status

> **This is the full build record.** Claude Code reads only the CURRENT PHASE
> section at session start (CLAUDE.md §1 tells you which one). Read the full
> file only when resuming cold after a long gap or something is broken.
>
> **Update rules:**
> - This file: every session (status, session log, decision log).
> - CLAUDE.md: every session (extract current state from this file).
> - ARCHITECTURE.md: read at every phase start (short, describes the built landscape). Update only when a component differs from what's described, or to fill in a pending section. Changes will be rare — the architecture is settled.
> - PRD.md: only when a design decision changes (rare, deliberate).
>
> **Phase completion:** the human confirms tests pass and says "move on."
> Claude Code never self-promotes to the next phase.

---

## Build approach

Build in vertical slices — one phase per session or a few sessions for the
bigger phases. Each phase ends in something **runnable + tested + committed.**
Do not build everything at once; verification gates between phases catch errors
against a known-good baseline.

**Per-session loop:**
```
1. read CLAUDE.md + this phase's section below
2. confirm what's being built this session
3. build the slice + write its tests in the same session
4. human runs it and verifies it works end to end
5. update this file + CLAUDE.md (+ ARCHITECTURE.md only if something differs
   from what's described or a pending section can now be filled in)
6. commit — this is the known-good baseline for the next session
```

**85% coverage:** written WITH each slice, never retrofitted.
**Build with Opus** — architecturally dense work with cross-component consistency.

---

## Phase status overview

| Phase | Status | Notes |
|-------|--------|-------|
| 0 — Freeze & scaffold | COMPLETE | Schema frozen 2026-06-22; scaffold in place |
| 1 — The spine | COMPLETE | Spine done end to end; 87 tests, 100% cov; human-confirmed 2026-06-23 |
| 2 — Fast path | COMPLETE | Milestone 2a + 2b done (three-tier skills, user-skill ingest, 157 tests/98% cov); human-confirmed 2026-06-29 |
| 3 — ReAct path | COMPLETE | Router classifier + react done; 233 tests/98% cov; H3/H4 frozen-doc reconciliation done; human-confirmed 2026-06-29 |
| 4 — Deep agent core | COMPLETE | All blocks (4a–4e, flagship groundwork, gating e2e D12, D14 web UI, showcase prep) + the showcase run itself + D15 (plan-refinement dialogue, pulled forward from Phase 5) + full D4 invariant sweep + security-reviewer all done; 513 unit + 5 integration + 4 e2e tests (522 total, 516 offline), 8 frontend Vitest, ~95% coverage; human-confirmed 2026-07-20 |
| 5 — Deep agent depth | NOT_STARTED | Plan negotiation (PRD step 24) already done via D15 in Phase 4; remaining scope: failure recovery, capped fix-and-verify, one codified workflow, MCP genericization |
| 6 — Journeys & polish | NOT_STARTED | |

---

## Phase 0 — Freeze & scaffold

**Goal:** trace schema frozen; repo skeleton, config, empty registries exist.
Nothing is runnable yet — this phase is about locking the foundation everything
else emits into, then creating the frame.

**Status:** COMPLETE

**PRD build-order steps:** 1 (freeze TRACE_SCHEMA), 2 (config), 5 (empty registries)

**PHASE-START READ (first session of this phase):**
```
TRACE_SCHEMA.md     full — you are about to freeze it; review every field
PRD §3              architecture overview (frame for everything you're scaffolding)
PRD §15             tracing (confirms what TRACE_SCHEMA.md must support)
PRD §16             directory structure (what you're creating)
ARCHITECTURE.md     full — sets the frame; sparse now but establishes orientation
```

**What was done:**
```
- TRACE_SCHEMA.md reviewed and FROZEN (2026-06-22)
- repo structure created (per PRD §16 directory layout)
- config/settings.py + config/models.yaml already populated
- chatbot/strategies/base.py: Strategy protocol + StrategyContext/StrategyResult
- chatbot/tools/interface.py: Tool protocol + AccessMode enum
- chatbot/core/registries.py: empty StrategyRegistry + ToolRegistry (singleton instances)
- mypy strict + ruff clean
```

**Done:** all items
**Working:** —
**Broken / in progress:** —
**Next step:** Phase 1 — the spine

---

## Phase 1 — The spine

**Goal:** a message flows through the whole pipeline and a trace comes out —
using a trivial echo strategy. The architecture visibly works before any real
intelligence. This is the confidence-building phase.

**Status:** COMPLETE — human-confirmed 2026-06-23

**PRD build-order steps:** 3 (tracing), 4 (state), 6 (conversation agent),
7 (router — stubbed classification), 8 (input validation)

**PHASE-START READ (first session of this phase):**
```
PRD §3              architecture — the pipeline you are building
PRD §6              state model — the IDLE/AWAITING_INPUT/BUSY machine
PRD §7              agents — four roles, who owns what
PRD §8              failure model — honest failure from the start
PRD §14             storage — conversation store, how it's loaded/saved
PRD §15             tracing — one trace per request, even on failure
ARCHITECTURE.md     full — understand what the spine should look like when done
(skip TRACE_SCHEMA.md re-read — it was just frozen in Phase 0)
```

**What needs to happen:**
```
- tracing/: schema dataclasses (mirror TRACE_SCHEMA.md), trace builder,
  store (write trace + blobs)
- core/state.py: three conversation states + phase→state mapping table
- core/conversation_agent.py: loads conversation, single writer of state,
  saves conversation, hands to router
- core/router.py: reads state first; if IDLE → stubbed classifier (just
  returns "fast" for everything for now); if AWAITING_INPUT → route back;
  if BUSY → reject
- core/pipeline.py: the request entry point, orchestrates the whole flow
- validation/input.py: well-formed check, 10MB attachment size cap
- a trivial echo strategy: receives context, returns "echo: <input>",
  writes a complete trace
- acceptance test: every run produces a trace; actions_taken is always []
- run it: send a message, see the echo response + a trace file. done.
- commit: "Phase 1 complete — spine working, trace on every run"
```

**Done (full spine):**
- `tracing/` — hashing, schema (mirrors frozen TRACE_SCHEMA), TraceBuilder,
  write-once TraceStore. No config dependency (paths injected).
- `core/state.py` — ConversationState + DeepAgentPhase + phase→state map.
- `core/conversation.py` — immutable Conversation + Message.
- `core/conversation_store.py` — flat-JSON persistence (paths injected).
- `core/conversation_agent.py` — single writer of conversation state.
- `core/router.py` — reads state first; IDLE → stub classify → "fast";
  AWAITING_INPUT → route back; BUSY → reject.
- `core/dispatcher.py` — resolve strategy from registry + execute.
- `core/pipeline.py` — entry point; owns the trace; writes one trace on EVERY
  path (success / validation-fail / busy-reject / unhandled error). Plus
  `build_pipeline(settings)` factory.
- `validation/input.py` — well-formed + 10MB cap; NO type gating (PRD §12.1).
- `strategies/base.py` — refined Strategy/StrategyContext/StrategyResult
  (pipeline owns the trace, so StrategyResult is just the response).
- `strategies/fast/strategy.py` — trivial echo placeholder named "fast"
  (Phase 2 makes it a real one-LLM-call answer).
- Tests: unit per module + `tests/unit/core/test_pipeline.py` (integration)
  + `tests/e2e/test_spine.py` (acceptance: trace on every run, actions_taken
  always []). 87 tests, 100% coverage on chatbot/, mypy strict + ruff clean.

**Working:** —
**Broken / in progress:** —
**Next step:** Phase 1 COMPLETE (human-confirmed 2026-06-23). Next phase is
Phase 2 — fast path (not started). To reproduce a spine run locally:
`.venv/bin/python demos/run_spine.py "how many cm in 5 meters"` and inspect the
printed `data/traces/<id>.json`.

---

## Phase 2 — Fast path

**Goal:** ask a simple question, get a real answer, with a complete trace.
First genuinely useful slice. Exercises most of the spine with real intelligence.

**Status:** IN_PROGRESS (milestone 2a complete; milestone 2b COMPLETE — both stages done; awaiting human confirmation to close phase)

**PRD build-order steps:** 9 (skills), 10 (model resolver), 11 (fast strategy),
12 (route validation)

**PHASE-START READ (first session of this phase):**
```
PRD §4.1, §4.2      routing distinctions + fast strategy
PRD §10             model selection — what the resolver must do
PRD §11             skills — all three tiers, store interface, Q1 note
PRD §12             tools table (fast uses none but you're building the layer)
PRD §13             validation — route + input checkpoints
ARCHITECTURE.md     full — understand the built spine you're adding into
```

**What needs to happen:**
```
- skills/registry.py: resolves strategy + org + user skills (three tiers)
- skills/composer.py: composes system prompt in fixed order, returns hash
- skills/store_interface.py: source-agnostic interface (get_user_skills);
  POC impl reads the Bitbucket test repo
- skills/org/: at least one org skill .md fragment (dev-controlled)
- strategies/fast/skills/: at least one strategy skill .md fragment
- models/resolver.py: three-level resolution (agent→strategy→system default);
  only strategy level populated; walks all three from day one
- strategies/fast/strategy.py: one LLM call, composed system prompt, no tools;
  writes complete trace; no attachments accepted (routes to react)
- validation/route.py: attachment present → must be react, not fast
- run it: ask a question, get a real answer, see the full trace with
  skills_resolved + prompt hash + llm_call recorded
- commit: "Phase 2 complete — fast path end to end"
```

**Done (milestone 2a — model resolver, pricing, LLM client, fast strategy, route validation):**
- `models/resolver.py` — ModelResolver: three-level resolution (agent, strategy,
  system default). ModelChoice(model_id, source). from_file() loads
  config/models.yaml. Only strategy level populated; walks all three from day one.
- `models/pricing.py` — Pricing: cost from a VERSIONED table
  (config/pricing.yaml). cost_for() returns Cost + ModelBreakdown with
  pricing_table_version. Fail-fast (raises) on an unpriced model.
- `models/client.py` — LLMResult dataclass, LLMClient Protocol,
  AnthropicLLMClient (the ONLY place the raw Anthropic SDK is touched).
  Single Messages call, no tools, thinking off (latency). Redacting __repr__
  so the key never leaks. Prompt caching NOT used; cache tokens ignored.
- `config/pricing.yaml` — versioned pricing companion: version "2026-06-23" +
  per-million-token rates for claude-sonnet-4-6, claude-haiku-4-5-20251001,
  claude-opus-4-6.
- `validation/route.py` — validate_route(): the route checkpoint (PRD §13 #2).
  Rule: attachment present and routed to fast → halt with honest failure.
- `tracing/formatting.py` — shared summarise() helper (DRY; used by both
  pipeline and fast strategy).
- `strategies/base.py` — StrategyContext gains a `trace: TraceBuilder` field
  (decision B1).
- `strategies/fast/strategy.py` — real fast path: resolve model, send
  conversation history as messages, one LLM call, record the llm_call (records
  the API-echoed model id for audit) and set real Cost (priced by the resolver's
  configured model id). System prompt is None in 2a (skills_resolved stays null,
  system_prompt_hash is the hash of the empty string). Skills land in 2b.
- `core/pipeline.py` — passes TraceBuilder into StrategyContext (B1); adds the
  route validation checkpoint after routing; build_pipeline wires the fast-path
  deps with a test-injection seam; _safe_error() sanitises top-level exceptions
  (redacts sk-ant-... tokens).
- `tracing/trace.py` — add_blob() rejects unsafe names (path separators / "..").
- `tests/helpers.py` — shared test doubles: FakeLLMClient, build_fast_strategy,
  make_principal, make_trace_builder, CANNED_ANSWER.
- Tests: new test files (test_resolver, test_pricing, test_route) + rewritten
  test_fast + updated conftest/pipeline/dispatcher/e2e tests. 118 tests, 98%
  coverage, ruff + mypy --strict clean.
- Demos: chat.py (interactive REPL), show_traces.py (per-turn audit viewer).
  Phase 2 demos make real Claude calls and need a real ANTHROPIC_API_KEY.

**Working:** —
**Broken / in progress:** —
**Done (milestone 2b Stage 1 — dev-controlled skill tiers, read path; 2026-06-24):**

Stage 1 — COMPLETE:
  - chatbot/skills/fragment.py — SkillFragment(name, version, body) frozen
    dataclass + load_fragment() (.md frontmatter loader) + load_fragments()
    (sorted by filename, empty tuple if dir absent)
  - chatbot/skills/composer.py — pure compose(): fixed order strategy→org→user,
    concatenates with blank-line separator, returns (composed_prompt,
    SkillsResolved); name-collision conflict detection (higher tier wins; dropped
    fragment excluded from composed prompt and its tier's SkillRef list, recorded
    in conflicts_detected); resolved_system_prompt_hash = hash_text(composed)
  - chatbot/skills/store_interface.py — SkillStore Protocol
    (get_user_skills(user_id)) + LocalSkillStore (reads
    <root>/<user_id>/*.md; empty tuple for unknown user; user_id path-escape
    treated as no skills — security finding from python-reviewer, fixed + tested)
  - chatbot/skills/registry.py — SkillRegistry: three-tier assembly (strategy
    dir, org dir, user via store); with_defaults() resolves shipped
    dev-controlled paths relative to the package module (not CWD)
  - skill fragments: chatbot/strategies/fast/skills/direct-answer.md (strategy
    tier, v1.0.0) and chatbot/skills/org/communication-standard.md (org tier,
    v1.0.0)
  - chatbot/strategies/fast/strategy.py — now injects SkillRegistry, composes
    system prompt (strategy+org; user tier empty by default), passes
    system=composed_prompt to LLM call, records skills_resolved, assigns
    system_prompt_hash directly from resolved_system_prompt_hash (equal by
    construction — no recompute); removed dead _NO_SYSTEM_PROMPT_HASH constant
  - chatbot/core/pipeline.py — build_pipeline gained injectable skill_registry
    param; defaults to SkillRegistry.with_defaults over a LocalSkillStore at
    settings.user_skills_dir; PipelineSettings Protocol gained user_skills_dir
  - config/settings.py — new user_skills_dir path field (LOCAL user-skill store,
    Decision A), keyed by user_id; pre-existing skills_store_url/token noted as
    reserved for a future remote source (unused in POC)
  - tests/helpers.py — build_skill_registry() helper + build_fast_strategy()
    wires a registry over real shipped strategy+org skills with empty user store
  - canary tests flipped: test_fast.py asserts skills resolve and LLM call's
    system_prompt_hash == hash_text(system sent); e2e spine test asserts
    populated three-tier skills_resolved block and hash match
  - demos/chat.py: pre-existing encodings= → encoding= typo fixed (real TypeError)
  - Verification: 139 tests pass, 98% coverage, ruff clean, mypy strict clean;
    flow verified offline with FakeLLMClient (no API key needed)
  - Reviews: ws1-invariants PASS (all invariants hold — frozen schema only
    populated, hash equal-by-construction, source-agnostic store, actions_taken
    == [] intact, pipeline sole finaliser, fixed deterministic compose order);
    python-reviewer "good for POC" — MEDIUM finding (user_id path escape in
    LocalSkillStore) fixed + covered by new test before completion

**Done (milestone 2b Stage 2 — user-skill ingestion write path; 2026-06-24):**

Stage 2 — COMPLETE:
  - chatbot/skills/ingest.py (NEW) — add_user_skill(*, source, user_id,
    store_root) -> SkillFragment: the POC write path. Validates source parses
    as a skill (FileNotFoundError if missing, ValueError if malformed), guards
    user_id containment, writes <store_root>/<user_id>/<name>.md (named by
    skill name — re-adding updates in place). Lives OUTSIDE the request
    pipeline; never touches the LLM or trace.
  - chatbot/skills/store_interface.py — extracted shared user_skill_dir(root,
    user_id) containment helper (returns the per-user dir or None if user_id
    is empty or escapes root); used by both LocalSkillStore (empty tuple) and
    ingest (raises). Fixed an empty-user_id bug (was resolving to store root).
  - demos/add_user_skill.py (NEW) — CLI: `python demos/add_user_skill.py
    <user_id> <path.md> [--store-root DIR]`; derives store root from project
    layout; runs offline (no API key needed).
  - Verification: 148 tests pass, 98% coverage, ruff clean, mypy strict clean.
    Demonstrated offline end-to-end with FakeLLMClient-based read path: an
    ingested user skill appears in composition_order as user:<name> with zero
    read-path change.
  - Reviews: ws1-invariants PASS (write path isolated from request flow, no
    trace contact, actions_taken==[] intact, frozen schema untouched, pipeline
    still sole finaliser); python-reviewer "good for POC" — fixed one real bug
    (empty user_id resolved to store root in containment helper), locked with
    new tests on both read and write sides.

**Gating decisions — ALL RESOLVED 2026-06-23** (full record: CLAUDE.md §6/§7):
  - **D1. `StrategyResult.next_state`** — RESOLVED: added the field now
    (defaulted to IDLE); pipeline transitions to `result.next_state`.
    Implemented + tested.
  - **D2. Frozen-dataclass mutable dict fields** — RESOLVED: accept as-is.
    `to_dict()` deep-copies on persist; single-threaded by design. No change.
  - **D3. LLM-call ergonomics** — RESOLVED: added
    `TraceBuilder.record_llm_call_with_blob(...)` with auto `llm-N` refs +
    blob wiring, before the fast strategy's first real call. Implemented + tested.
  - **D4. Trace-invariant enforcement in code** — DEFERRED (POC focus); revisit
    in Phase 4 when the deep agent emits invocations/tool/execution events.
    Detail + what's left to decide: CLAUDE.md §7 "Come back to".
  - RESOLVED: concurrency / atomic-write (TOCTOU) — permanently out of scope
    (ARCHITECTURE §13: single conversation, single-threaded by design).

**Milestone 2a decisions (2026-06-24):**
  - **A. User-skill store** — RESOLVED: POC store = LOCAL source behind the
    source-agnostic interface. No Bitbucket dependency. Lands in 2b.
  - **B1. Strategies receive TraceBuilder via context** — RESOLVED: added
    `trace: TraceBuilder` to StrategyContext. Pipeline remains sole
    finaliser/writer. Implemented + tested.
  - **C. Thinking off on fast call** — RESOLVED: thinking OFF for latency.
    Temperature not sent (recorded as 1.0 default).
  - **D. Router classifier stays a stub (Phase 2)** — RESOLVED: everything
    routes to fast; real Haiku classifier deferred to Phase 3.
  - **Cost pricing source** — RESOLVED: config/pricing.yaml, versioned
    companion with per-million-token rates. Implemented.

---

## Phase 3 — ReAct path

**Goal:** a tool-using question works end to end. Real Haiku router classifier and
a ReAct loop with tool recording proven.

**Status:** COMPLETE — human-confirmed 2026-06-29

**PRD build-order steps covered:** real router classifier (Decision J), tool
interface + registry + POC tools, ReAct loop with hard step cap, pipeline wiring
for clarification + deep-stub + classifier cost accumulation.

**PHASE-START READ (first session of this phase):**
```
PRD §4.1, §4.3      routing distinctions + react strategy
PRD §12, §12.1      tools layer + attachment handling (10MB, no type gate)
PRD §9.4            MCP + per-user capability
PRD §3.6            raw SDK reminder — tool loop is plain Python
ARCHITECTURE.md     full — understand the fast path you're building on top of
```

**What was done (blocks 3a–3g):**
```
3a — tracing/trace.py: add_cost() multi-call accumulator (D6). Additive cost
     accumulation replaces last-writer-wins set_cost for the multi-call react
     loop. 9 new unit tests.

3b — models/client.py: complete_with_tools() + LLMToolResult + ToolUseBlock.
     SDK tool-use normalisation: _extract_text, _extract_tool_uses. 6 new unit
     tests in test_client_tools.py.

3c — tools/interface.py: AccessMode enum + Tool protocol already existed;
     tools/jira_stub.py (JiraSearchIssuesStub, canned read, external=True,
     system="jira") and tools/skill_tool.py (SkillTool, on-demand user skill
     access for react/deep, D10) added. Write-guard added to TraceBuilder:
     record_tool_call and record_external_data_access raise ValueError on
     access_mode=="write". 14 new unit tests across test_jira_stub.py,
     test_skill_tool.py, and test_trace.py (write-guard).

3d — strategies/react/strategy.py + loop.py: ReAct strategy and loop.
     reason→act→observe loop with hard step cap (real counter, default 10),
     tool dispatch through ToolRegistry, per-tool error capture, multi-tool
     batching, max_tokens honest failure, skill tool on-demand (D10), cost
     accumulated via add_cost across each LLM call. 14 new unit tests in
     test_react.py.

3e — core/classifier.py: RouteClassifier. A cheap Haiku call answers Decision J's
     two-question rubric (Q1: external data? Q2: plan-worthy?). Defensive JSON
     parsing with zero-confidence sentinel on malformed output. Token usage
     carried on ClassifierResult for D6 cost threading. 15 new unit tests in
     test_classifier.py.

3f — core/router.py rewrite + pipeline.py updates: Router now owns a
     RouteClassifier. RouteDecision gained route_label + classifier_model +
     deterministic_override + classifier_input_tokens / classifier_output_tokens.
     Deterministic pre-checks: attachment → react (no classifier call). Low
     confidence → clarification (route_label="clarification"). Deep → recorded
     honestly but not dispatched (POC stub). Pipeline: accumulates classifier
     cost via add_cost before early returns; handles clarification + deep-stub
     paths before the strategy_name guard; _to_routing records route_label
     field-for-field into the FROZEN Routing block (NO schema change). 9 new
     unit tests in test_router.py (old 3-test stub removed); 4 new pipeline
     tests; test_spine.py updated to assert 2 model breakdowns.

3g — doc reconciliation (this pass): tests_registry.md, ARCHITECTURE.md,
     PHASE_PLAN.md updated. TRACE_SCHEMA.md NOT touched (frozen; prose
     conflicts H3/H4 flagged for human sign-off).
```

**Reviews (pre-3g):**
- python-reviewer: APPROVE-WITH-FIXES (all fixes applied before completion)
- ws1-invariants: invariant-clean, 0 findings

**Verification:**
233 tests, 98% coverage, ruff + mypy --strict clean (on 3a–3f completion).

**Gating decisions for Phase 3 — all resolved:**
- **D6 RESOLVED** — `add_cost` accumulator built in block 3a. Full record: CLAUDE.md §6/§7.
- **Decision J RESOLVED** — real Haiku classifier wired (block 3e/3f). Record: CLAUDE.md §6.
- **D10 DECIDED** — user-skill delivery split confirmed. Record: CLAUDE.md §7 D10.
- **D11 DEFERRED** — cross-strategy escalation not in POC. Record: CLAUDE.md §7 D11.
- **D4 PARTIAL** — write-guard (access_mode=="write" raises) implemented in block 3c.
  The remaining D4 items (cross-ref invariants, llm_call_refs singular/plural) are still
  deferred to Phase 4 (deep agent emits these). Full record: CLAUDE.md §7 D4.

**Done:** all blocks 3a–3g.
**Working:** —
**Broken / in progress:** —
**Next step:** Phase 3 CLOSED — human confirmed complete 2026-06-29 (router classifier + react, 3a–3g, 233 tests, H3/H4 frozen-doc reconciliation done). Phase 4 is the current phase.

---

## Phase 4 — Deep agent core

**Goal:** a multi-step request plans, confirms, executes, synthesises —
free-planned, happy path only. This is the hardest phase.

**Status:** COMPLETE — human-confirmed 2026-07-20. All blocks (4a, 4-seam, 4-loop, 4c, 4b, 4d, 4e, flagship groundwork, gating e2e D12, D14 web UI D14-a/b/c, showcase preparation) BUILT + reviewed + green; the showcase run itself DONE (a human-driven UI run plus a live 4-turn fast→react→deep demo implementing Jira ticket FOO-101 end to end and opening real PR #6); Decision D15 (multi-turn plan-refinement dialogue) pulled forward from Phase 5 and BUILT + reviewed + green, closing the 2026-07-13 tested-broken "any message approves" footgun; the full D4 invariant sweep and a security-reviewer pass both PASSED clean for phase close. 513 unit + 5 integration + 4 e2e tests (522 total; 516 offline, excluding the one live-gated flagship e2e) + 8 frontend Vitest tests, ~95% coverage, ruff + mypy --strict clean.

**PRD build-order steps:** 18 (sandbox), 19 (code generator), 20 (plan store),
21 (specialists), 22 (lead), 23 (plan validation)

**PHASE-START READ (first session of this phase — broadest read, most complex phase):**
```
PRD §5              plan-then-confirm — the whole flow, both planning modes
PRD §6              state model — phase→state mapping, AWAITING_INPUT mechanics
PRD §7              agents — lead vs specialists, who owns what
PRD §8              failure model — classification rule (ran+failed ≠ step failure)
PRD §9.2            sandbox — premade Dockerfile, two-layer protection
PRD §9.3            fix-and-verify cap — hard counter in code
PRD §14             storage — plan store bridges turns, lead-only
PRD §15             tracing — new blocks: plan, execution_events, agent_invocations
TRACE_SCHEMA.md     skim §3 — you are now populating plan + execution blocks
ARCHITECTURE.md     full — understand the full built system you're adding into
```

**What needs to happen (finalized 8-block walking-skeleton order):**
```
Block 4a — Schema + trace foundations (Decisions P4-B + K):
  - schema.py: AgentInvocation.llm_call_refs: tuple[str, ...] (plural) — applied
    ATOMICALLY with TRACE_SCHEMA.md (frozen amendment, human signed off). ONLY
    block that edits the frozen TRACE_SCHEMA.md.
  - AccessMode.WRITE = "write"; flip the two trace.py write-guards from forbid
    to GATE (flag-based write gate on TraceBuilder, default closed).
  - Design the ActionTaken frozen record (fields: system, operation, target,
    access_mode="write", result_status, result_ref, error, invoked_by_agent,
    step_id, at, reversible) + record_action (gated) + populate actions_taken
    at finalise.
  - Add record_execution_event guards (access_mode=="execute",
    resource_limits.network=="none").
  - Add builder-owned next_tool_ref()/next_exec_ref() counters.
  - Add a NON-RAISING validate_cross_refs() — NOT called inside finalise
    (finalise must stay raise-free, TRACE_SCHEMA inv.1).
  - Keep tier-scoped actions_taken==[] assertions for fast/react.
  - Test churn: ~1 structural test + 4 write-guards reframed + new invariant
    tests. Most existing assertions stay valid as tier-scoped (fast/react) checks.

Block 4-seam — Deep dispatch + state skeleton:
  - Add StrategyResult.pending_plan_id + StrategyContext.pending_plan_id.
  - ConversationAgent: set/clear pending_plan_id (single-writer preserved).
  - Router: deep -> deep_agent name translation.
  - Remove pipeline deep-stub; add plans_dir in settings.
  - plan_store.py (lead-only accessor).
  - STUB lead: fake plan -> AWAITING_INPUT; turn-2 trivial -> IDLE.
  - Note: Conversation.with_pending_plan_id already exists and router already
    reads pending_plan_id — only the carrier + conv-agent set/clear are new.

Block 4-loop — React loop refactor for reuse:
  - Fix the tool-ref collision: replace loop-local tool_seq with builder-owned
    next_tool_ref so refs are globally unique per request.
  - Loop returns a LoopResult (text + llm_call_refs + tool_call_refs +
    execution_event_refs + outcome).
  - Thread step_id; add ExecutionTool protocol branch recording ExecutionEvent.
  - REGRESSION-GATE: react's existing 14 tests must all pass after refactor.

Block 4c — Sandbox + code generator (Docker confirmed):
  - tools/sandbox.py: Docker --network none, resource limits, PRD §8.2
    ran-vs-could-not-run outcome classification, implements ExecutionTool.
  - tools/code_generator.py: writer specialist LLM output — produces code,
    never executes it.
  - +security-reviewer. Docker mocked in unit tests; real-Docker as a marked
    integration test.

Block 4b — GitHub MCP tools (read then write) + Jira stub retained:
  - tools/mcp_client.py: OUR OWN stdio/JSON-RPC client to a LOCALLY-RUN
    GitHub MCP server (option b — NOT the Anthropic SDK MCP connector, which
    would break trace ownership); PAT auth, secret mgmt waived for POC.
  - tools/github_read_tool.py: ExternalDataTool, READ.
  - tools/github_write_tool.py: WRITE; records ActionTaken; runtime assertion
    the write gate is open.
  - +security-reviewer (PAT never enters the trace).

Block 4d — Tool-capable specialists:
  - strategies/deep_agent/agents/base.py: specialist interface backed by a
    scoped ReAct loop (reuses react/loop.py); model = claude-sonnet-4-6.
  - strategies/deep_agent/agents/researcher.py: read tools, self-serves.
  - strategies/deep_agent/agents/writer.py: uses code_generator.
  - strategies/deep_agent/agents/reviewer.py.
  - Lead assembles AgentInvocations from returned refs.

Block 4e — Real lead planning + plan validation:
  - Replace the stub lead: free-plan on claude-opus-4-8; store; present
    AWAITING_INPUT; turn-2 continuation treated as APPROVAL (modify/cancel
    deferred to Phase 5); open write gate post-approval; delegate; build
    cross-ref-clean AgentInvocations; call validate_cross_refs() before finalise
    inside the pipeline try/except; explicit phase updates;
    current_plan_hash/approved_version.
  - validation/plan.py: steps reference registered agents+tools, no cycles,
    non-empty.

Block flagship — E2E journey + D4 sweep:
  - Real repo -> build UI -> open real GitHub PR/issue, gated by plan-confirm.
  - Trace: plan, plan_hash, agent_invocations (llm_call_refs),
    execution_events, populated actions_taken.
  - Resolve D12 (write target) at run time.
  - D4 invariant sweep: full D4 resolution across all four sub-items.
  - Human confirms before phase close.

Per-block conventions (apply to every block):
  TDD (tests first), 85%+ coverage, ruff + mypy --strict clean.
  Reviewers: tdd-guide -> python-reviewer + ws1-invariants + trace-builder;
  +security-reviewer on blocks 4b, 4c, flagship;
  mle-reviewer ONLY if model-selection/eval code changes.
  Conventional commit + push on phase-4 branch per block.
  config/models.yaml stays unstaged (not committed mid-phase).
```

**Operational prerequisite:** blocks 4b + flagship require a locally-run GitHub
MCP server + a PAT in env; everything through blocks 4a–4c is buildable and
testable offline.

**Done:** Block 4a — schema + trace foundations (llm_call_refs plural, AccessMode.WRITE, write-gate flip forbid→gate, ActionTaken + record_action + tool_call_ref field, exec-event invariant-4 guards, builder-owned next_tool_ref/next_exec_ref counters, non-raising validate_cross_refs). TRACE_SCHEMA.md frozen amendment applied atomically. 259 tests green, ruff + mypy strict clean. Reviewed by python-reviewer + ws1-invariants + trace-builder (all approve). Block 4-seam — deep dispatch + state skeleton + pending_plan_id channel + stub lead: PlanStore + StoredPlan (flat-JSON, one file per plan); DeepAgentStrategy stub (turn 1 → fake plan + AWAITING_INPUT; turn 2 treated as approval → IDLE; missing-plan-on-resume → graceful IDLE); StrategyContext/Result.pending_plan_id fields; conversation_agent.record_response threads pending_plan_id, to_idle clears it; router dispatches "deep" to deep_agent strategy; pipeline removes deep-stub, threads pending_plan_id in/out, wires PlanStore. 274 tests green, ruff + mypy strict clean. Reviewed by python-reviewer + ws1-invariants (all 6 invariants PASS). Block 4-loop — React loop refactor for deep-agent specialist reuse: LoopResult frozen dataclass returned by run_react_loop (was str) — carries text, outcome Literal ("completed"/"incomplete"/"capacity"/"step_limit"), and llm_call_refs/tool_call_refs/execution_event_refs tuples so the lead can assemble cross-ref-clean AgentInvocations correct-by-construction; refs builder-owned via TraceBuilder.next_tool_ref()/next_exec_ref() (globally unique per request, no collision when specialists share one trace); step_id: int | None threaded into every recorded ToolCall and ExecutionEvent (None for react, authorising plan step for deep specialists); ExecutionTool Protocol branch in _dispatch_tool — execution tools record ExecutionEvent (not ToolCall), gated by invariant-4 guard (access_mode="execute", network="none"); describe_execution(call_raised: bool) encodes PRD §8 classification at Protocol level: a sandbox that raised → outcome="could_not_run" (step failure); one that returned normally → other outcomes (step success, even if tests failed); describe_execution/describe_access wrapped so a buggy tool implementation cannot break the loop's never-raises contract. ReactStrategy adapted to LoopResult.text; logs warning on non-completed outcome. ExecutionTool Protocol added to chatbot/tools/interface.py. 15 new loop-level contract tests in test_react_loop.py; react's existing 14 tests regression-pass unchanged. 289 tests green, ruff + mypy --strict clean, loop.py 100% coverage. Reviewed by python-reviewer + ws1-invariants (all 6 invariants PASS) + trace-builder (all approve). Block 4c — Docker sandbox: tools/sandbox.py adds DockerSandbox (tool name "run_in_sandbox", access_mode EXECUTE, implements ExecutionTool); DockerRunner (docker-py SDK, injectable via SandboxRunner protocol for offline unit tests); SandboxResult frozen dataclass (exit_code, stdout, stderr, duration_ms, timed_out); _safe_target filename containment guard; _classify_outcome per PRD §8.2 (a run that happened is a step SUCCESS even on non-zero exit, outcome="completed_with_failures"; only could-not-run cases are step failure); _materialise_files + _capture_logs (256KB/2000-line byte/tail cap). Hardening: --network none, cap_drop ALL, no-new-privileges, mem/cpu/pids limits, per-run timeout, non-root invoking user, disposable TemporaryDirectory, container removed in finally. Invariant-4 enforced three ways: construction rejects non-"none" network limit; DockerRunner hardcodes network_mode="none"; describe_execution hardcodes access_mode="execute"; TraceBuilder re-asserts both on record. sandbox/Dockerfile: premade POC image (python:3.12-slim, non-root USER, /workspace). pyproject.toml: integration pytest marker + mypy override for docker.* (docker-py ships no stubs). 22 unit tests (fake runner, fully offline) + 4 live-Docker integration tests (marked integration). 311 tests green, ruff + mypy --strict clean (49 files). Reviewed by python-reviewer (1 HIGH + 4 MED + 2 LOW fixed), security-reviewer (1 HIGH + 1 MED fixed; disk-quota MED documented as POC-scope; 2 LOW POC-acceptable), ws1-invariants (5/5 PASS), trace-builder (5/5 PASS). No TRACE_SCHEMA.md change. code_generator is NOT in this block (Decision K.1 — writer specialist's LLM output, lands in block 4d). Block 4b — GitHub MCP tools + the gated write seam: chatbot/tools/mcp_client.py is WS1's own synchronous stdio/JSON-RPC 2.0 MCP client (Decision K.1 option-b — spawns the MCP server as a local subprocess, preserving WS1's trace ownership instead of the Anthropic SDK MCP connector); McpClient does the handshake (initialize -> notifications/initialized -> tools/call), matches responses by id, skips unmatched notifications (capped at 100), lazily initialises, and is a context manager; close() resets the handshake so the client can be reused; server_version and McpError surface diagnostics. StdioTransport is the real-subprocess implementation (line-delimited JSON over stdio; a daemon reader thread + queue gives every read a timeout (default 60s) and a 10MB line-size cap; stderr is captured to a temp file and tailed into error messages; teardown terminates then kills a stuck subprocess). Also exports extract_text_content(), the shared MCP content-block text helper. chatbot/tools/github_read_tool.py: GitHubReadTool, a READ ExternalDataTool wrapping get_file_contents, records ExternalDataAccess. chatbot/tools/github_write_tool.py: GitHubWriteTool, a WRITE ActionTool wrapping create_issue; its describe_action builds the linked ActionTaken (reversible=True, tool_call_ref pointing at its ToolCall). chatbot/tools/github_mcp.py: build_github_mcp_client() factory — PAT read from the GITHUB_PERSONAL_ACCESS_TOKEN env var (never argv or logs), spawns `docker run` of ghcr.io/github/github-mcp-server pinned by image digest (a security-reviewer finding: an unpinned :latest tag could swap in an image that exfiltrates the PAT once it's in the container's env). THE WRITE SEAM lands in chatbot/strategies/react/loop.py (shared by react and, from block 4d, deep-agent specialists): `_run_tool` refuses a WRITE-access_mode tool when `builder.write_gate_open` is False — no ToolCall, no external side effect, no ref recorded; after a successful write ToolCall, `isinstance(tool, ActionTool)` builds and records the linked ActionTaken; a `_fallback_action` covers a `describe_action` that raises, staying loud (mirrors the existing execution-event fallback) rather than swallowing the error. Two review-driven hardenings: `_Dispatched.ref` is now `str | None` (None = nothing recorded — a structural replacement for a bare recorded flag), and a new structural guard in `_dispatch_tool` refuses any tool that claims to be BOTH an ExecutionTool and WRITE-access (the execution branch has no gate check, so that shape could otherwise have bypassed Decision K). chatbot/tools/interface.py gains the `ActionTool(Tool)` Protocol (`@runtime_checkable`, `describe_action(...)`); its docstring documents an accepted POC gap — a write tool whose `call()` raises *after* the external write has already landed server-side is under-reported (a ToolCall error with no ActionTaken); closing it needs idempotency/read-back and is deferred. chatbot/tracing/trace.py: `validate_cross_refs()` now also checks `actions_taken[].tool_call_ref` resolves to a recorded ToolCall (None is legal — a future lead-direct write with no tool call). Tests: mcp_client units over a fake transport (handshake, idempotent init, auto-init, unique ids, notification skipping, JSON-RPC error, skip-cap, close-resets-handshake, context manager, extract_text_content) plus StdioTransport robustness units over trivial local subprocesses (read timeout, stderr surfaced on server death, oversized-line rejection, invalid-JSON rejection, send-to-dead-server McpError, close-kills-a-TERM-ignoring-process); 21 GitHub read/write tool units; 3 new react-loop write-seam tests (gate-open records ToolCall + linked ActionTaken; gate-closed refuses with no side effect; describe_action-raise falls back) + a test that a tool claiming both execution and write is refused; 2 new trace cross-ref tests (dangling action tool_call_ref flagged; linked-or-toolless action accepted); a live integration test reading octocat/Hello-World through the real github-mcp-server (skipped unless Docker + a PAT are present — PASSED live). 349 unit tests (5 deselected without Docker/PAT) + 5 integration tests, 96% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer (fixed 2 HIGH — kill-on-teardown-timeout, read timeout — plus MEDs and LOWs), security-reviewer (gated-write sound; PAT never on argv/logged/traced; no injection, argv-list Popen with params only entering the JSON-RPC payload; fixed 2 MED — DoS timeout/caps, image digest pin; documented-as-POC-scope: PAT visible via `docker inspect` while the short-lived container runs, full host env forwarded to the docker CLI subprocess), ws1-invariants (all 13 invariants PASS, Decision K gate PASS, no TRACE_SCHEMA shape change — ActionTaken's shape landed at 4a, 4b only populates it), trace-builder (approve). Block 4d — Tool-capable specialists: chatbot/strategies/deep_agent/agents/base.py — Specialist + SpecialistResult frozen dataclasses; require_read_only() shared guard (rejects any non-READ tool at construction); run_specialist() resolves the model through the agent-override resolver level (resolver.resolve("deep_agent", agent=name) → e.g. "agent:deep_agent.researcher", P4-C: all three specialists = claude-sonnet-4-6), runs the shared react/loop.py with the specialist's own system prompt + fixed tool set, then records an AgentInvocation built straight from the LoopResult's returned ref tuples — correct-by-construction cross-refs, the lead never hand-assembles them. Outcome mapping: loop "completed" → invocation "success" (TRACE_SCHEMA example wording); non-success loop outcomes ("step_limit"/"capacity"/"incomplete") recorded verbatim; a loop-raised failure (LLM/client failure — tool failures never propagate) is recorded as an outcome="error" invocation with empty ref tuples before re-raising to the pipeline's trace-on-failure handler, so the delegation trail shows the specialist was launched and died. chatbot/strategies/deep_agent/agents/researcher.py — build_researcher(tools=...): read-scoped (structural, not prompt-level), self-serves data via READ tools (P4-A). chatbot/strategies/deep_agent/agents/writer.py — build_writer(): toolless, step_limit=1 single-shot (Decision K.1: code_generator IS the writer's LLM output, not a tool/module); output contract = fenced blocks with `file=<relative-path>` markers; extract_files() parses them to {path: contents} (last block wins for a repeated path; unterminated block dropped; paths returned UNVALIDATED — consumers must reject traversal/absolute paths, documented in the docstring). chatbot/strategies/deep_agent/agents/reviewer.py — build_reviewer(tools=()): read-scoped, ends with a "VERDICT: approve|revise" line the lead can branch on. 15 new unit tests in tests/unit/strategies/test_specialists.py (invocation recording + field fidelity, agent-override model resolution, step_id threading, cross-ref validation clean, two-specialists-one-trace ref disjointness, honest non-completed outcome, error-invocation-on-crash, read-scoping rejections, writer parser cases). Also fixed 58 pre-existing mypy 2.1.0 strict errors in 5 untouched test files (typing-only, no behavior change: tests/unit/tracing/test_trace.py, test_store.py, tests/unit/models/test_pricing.py, tests/unit/core/test_registries.py, test_pipeline.py). 364 unit + 5 integration tests green (15 new), ruff clean, mypy --strict clean (109 files). Reviewed by python-reviewer (APPROVE — 0 HIGH; 3 LOW addressed: extract_files docstring path-validation contract, hash_text("") canonical-no-prompt comment, resolve-is-total comment), ws1-invariants (ALL PASS — 7 requested + 6 additional invariants; no schema change; write gate untouched, nothing in 4d calls open_write_gate; actions_taken stays []), trace-builder (APPROVE — field-for-field schema fidelity; error path non-violating; no dangling refs possible). No TRACE_SCHEMA.md change. No security-reviewer needed (no secrets/external IO in 4d). Block 4d COMPLETE. Block 4e — real lead planning + plan validation: chatbot/strategies/deep_agent/strategy.py — full rewrite of the DeepAgentStrategy (replaces the block 4-seam stub). Turn 1: one lead LLM call on opus (model_source "strategy:deep_agent") free-plans in strict JSON; chatbot/strategies/deep_agent/planning.py's parse_plan_text is the strict untrusted-output boundary (type-checks ids/agent/task/required/depends_on, raises ValueError with a reason on any malformed shape); chatbot/validation/plan.py's validate_plan (new) is the structural checkpoint (non-empty, every step assigned to a registered agent, unique ids, valid + acyclic dependencies via iterative DFS colouring) — either failure records a halted "plan" ValidationCheckpoint and fails the turn honestly with nothing stored. A passing plan is persisted as a StoredPlan (plan_store.py extended with steps/plan_hash/version, defaulted so pre-4e files still load) with plan_hash_for's canonical content hash, shown step-by-step via present_plan, and the turn pauses at AWAITING_INPUT with pending_plan_id set; the trace Plan block records status="proposed"/phase="awaiting_confirmation". Turn 2 (Decision K.1): the continuation IS the approval. The stored plan is re-hashed and compared against its stored plan_hash — a mismatch (tampering, or a step-less pre-4e file) halts with an integrity checkpoint and never executes; a plan not in "proposed" status (already approved — e.g. a crash after approval) is refused rather than re-executed; a missing plan resumes gracefully to IDLE. Only after the hash-verified plan flips to "approved" does the lead call context.trace.open_write_gate() — Decision K's gate opens here and ONLY here in the whole codebase. _execute_steps then delegates each step to its block-4d specialist via run_specialist in topological (Kahn) dependency order, threading each dependency's result text into the next step's task, and stopping (remaining steps "not_run") the first time a REQUIRED step fails. A synthesis LLM call (lead, opus) produces the final answer from the step results; the trace Plan finalises as "complete"/"failed" with approved_version and per-step result blobs. Two new non-halting validation checkpoints run on every exit path: stage="cross_refs" (validate_cross_refs()) and, on execution turns, stage="action" (an explicit "not_applicable" when no writes occurred this turn — 4e wires no write-capable tools yet — vs. pass/fail against the approved plan's step ids once a future block does). D10 compliance: chatbot/strategies/deep_agent/skills/deep-work.md (new strategy-tier fragment) plus org tier are composed via _with_always_on into EVERY lead and specialist prompt this turn, and skills_resolved is recorded once per request — a python-reviewer HIGH finding from the first pass, fixed before completion. chatbot/tracing/trace.py gains a read-only actions_taken property so the lead's action-audit checkpoint can inspect what was recorded without reaching into builder internals. chatbot/core/pipeline.py's build_pipeline wires the real lead (action_tools defaults to empty — GitHub write tools land at the flagship block, on "lead"-assigned steps). config/settings.py: Settings.Config gains extra="ignore" (a github_pat-shaped key in .env for the MCP integration tests was crashing startup under pydantic's default "forbid" AND echoing the secret's value into the validation error — documented trade-off: a genuine WS1 setting-name typo is now silently defaulted instead of raising). 396 unit+e2e tests green (393 unit + 3 e2e) + 5 integration, ruff clean, mypy --strict clean (114 files); verified via `.venv/bin/python -m pytest --collect-only`, not a raw grep count (several new test files use `@pytest.mark.parametrize`). LIVE-VALIDATED twice against the real Anthropic API: opus produced a valid 3-step researcher→writer→reviewer plan with a dependency and an optional step; approval opened the gate; specialists ran on sonnet (including an on-demand user_skills pull); synthesis ran on opus; cross-refs stayed clean; actions_taken == [] throughout; ~$0.09-0.13 per full run. Reviewed by python-reviewer (1 HIGH — D10 composition — fixed with the new fragment + test; 1 MED settings-comment + 2 LOW — all fixed), ws1-invariants (all 9 requested + 13 additional invariants PASS, no findings), trace-builder (no HIGH/CRITICAL; 1 MED — action-checkpoint — fixed; 1 LOW — early-return cross-ref audits — fixed; PROSE-only gaps noted for later human-authorised reconciliation, see the decision log entry below). No TRACE_SCHEMA.md shape change. Block 4e COMPLETE. Block flagship groundwork — the two code guards + the three GitHub write tools + live pipeline wiring the flagship e2e will use (NOT the whole flagship block — the gating e2e, the D14 web UI, the showcase run, and the D4 invariant sweep all still remain): chatbot/validation/paths.py (new) — check_relative_path, a strict textual repo-relative path guard (rejects empty/overlong/absolute/drive/UNC/home/backslash paths, "."/".."/empty segments, and the full Unicode Cc/Cf control+format space — zero-width/RTL-override characters that could otherwise hide an invisible character in a PR diff) — the matching guard for the writer's extract_files() documented "paths returned UNVALIDATED" contract, for a consumer (the GitHub write tools) with no local filesystem to resolve against. chatbot/validation/plan.py gains a new lead_steps_review_gated structural check: any lead (action) step must depend, directly or transitively, on a REQUIRED reviewer step — an optional reviewer is no gate — plus the matching rule described in the planning prompt (planning.py). chatbot/tools/github_write_tool.py gains three new gated WRITE ActionTools completing the D12 journey: GitHubCreateBranchTool, GitHubPushFilesTool, GitHubCreatePullRequestTool (the two branch-scoped ones share a _GitHubBranchScopedWrite base for identity + ActionTaken shape). push_files routes every model-generated path through check_relative_path before any MCP call, and refuses in code a push to a protected branch (main/master) — the agent cannot commit straight to main and bypass the PR, preserving D12's two-gate model (plan approval, then a human merging the PR). chatbot/core/live_tools.py (new) + chatbot/core/pipeline.py gain the build_pipeline(live_external_tools=True) flagship switch: spawns WS1's own GitHub MCP client (fails fast without the PAT), registers the GitHub read tool, and hands the lead its action toolset (the Docker sandbox plus the three gated writes) — off by default, so units and the plain CLI stay fully offline. 455 unit+e2e tests green (452 unit + 3 e2e) + 5 integration, 95% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer, ws1-invariants (19/19 PASS), trace-builder (emission correct), security-reviewer. All HIGH/MED findings fixed except two accepted POC-scope residual risks (see the decision log entries below): (1) the plan-hash + review-gate check the plan's SHAPE, not whether the approved natural-language step text matches the concrete write parameters (owner/repo/branch/files/message) the lead's ReAct loop actually chooses at execution time; (2) the review-gate is an ordering/audit guarantee (a required reviewer step must have RUN before a dependent write) not a content gate (a reviewer that verdicts "do not proceed" is still outcome="completed" and the dependent write still executes). No TRACE_SCHEMA.md change. Block flagship — K.1 revision (self-verifying writer) + gating e2e (D12) PASSED live, twice: three live runs surfaced the need for a design change, which the human approved as a structural fix rather than a prompt patch (full story in the decision log below). The writer specialist gains require_execute_only (chatbot/strategies/deep_agent/agents/base.py — mirrors require_read_only but rejects any non-EXECUTE tool at construction) and now runs a real react loop (step_limit 10, was 1) holding ONLY the Docker sandbox ExecutionTool, self-verifying its own generated code by executing it; extract_files() and the file=<path> fenced-block contract are unchanged, and the writer's FINAL reply is still the deliverable. The lead's action_tools now hold ONLY the three gated GitHub write tools — the sandbox moved out of the lead entirely, so execute and write live in DIFFERENT agents and validation/plan.py's lead_steps_review_gated stays sound (no single agent holds both capabilities, and every lead step is still review-gated). DeepAgentStrategy gains an execution_tools constructor param; chatbot/core/live_tools.py split into build_live_execution_tools (sandbox) + build_live_action_tools (three writes); build_pipeline(live_external_tools=True) wires both. Planning/reviewer prompts updated to match: the writer is described as verifying runnable code itself by executing it in an isolated sandbox; the planner is told not to plan a separate run-it step; the lead prompt excludes research, generation, and running code; the reviewer's rubric is pinned to the task's STATED criteria only ("do not add requirements of your own") and told that absence from a repo/tracker mid-plan is never a finding. tests/e2e/test_flagship_journey.py (new, pytest -m integration, auto-skipped without Docker + a GitHub PAT): a live two-turn deep-agent journey through build_pipeline(live_external_tools=True) — turn 1 plans + pauses (deep routing, proposed plan + sha256 hash, zero actions/events, AWAITING_INPUT); turn 2 approval executes (outcome success, plan complete, hash-verified against the stored plan, invocations carry llm_call_refs, sandbox events all execute/network-none/step-attributed, actions_taken exactly create_branch → push_files → create_pull_request all success + step-linked + tool_call_ref-resolving, cross_refs + action checkpoints pass, IDLE after) — PASSED live twice: a first pass opened PR #1, and a clean confirmation pass (after the user made main the current default branch) opened PR #3 on branch flagship/e2e-5c45a82f against talha-zshan/WS1_POC; a human merging that PR is D12's second gate; ~$0.48/run. demos/run_flagship.py (new): an interactive CLI driver running the same journey with a human y/N approval prompt standing in for the future D14 plan card. 460 unit+e2e (offline) + 5 integration tests + the live flagship e2e green, 95% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer (APPROVE — its MEDIUM on the writer prompt's empty-sandbox-start-dir warning and LOW on python-dotenv missing from pyproject dependencies both fixed), ws1-invariants (13/13 PASS), security-reviewer (clean — no CRITICAL/HIGH; LOW notes on unchanged groundwork files consistent with the already-accepted POC posture); trace-builder review skipped (zero tracing-code changes in the diff). No TRACE_SCHEMA.md change. Block D14-a — read-only Jira board, the first sub-block of the D14 web UI (chat tab + Jira board tab), built by the MAIN SESSION under normal TDD, not the deep agent: chatbot/tools/jira_source.py (new) — JiraSource + JiraIssue (frozen dataclass), the single canned Jira data source behind Decision D14's "one source, two consumers" split (search_issues() returns the historical agent-tool key/summary/status shape; board_issues() returns the full records incl. url the UI renders); chatbot/tools/jira_stub.py now reads from an injected JiraSource (default DEFAULT_JIRA_SOURCE) instead of an inline tuple — public interface and behaviour unchanged. chatbot/web/ (new package): app.py (create_app FastAPI factory — CORS for the Vite dev origin, board router mounted under /api, serves the built frontend/dist SPA at / when present) and jira_board.py (GET /api/jira/board — groups issues into fixed status columns Open/In Progress/Done with unknown statuses appended; a plain adapter that never touches the pipeline/LLM/trace). frontend/ (new): a React + TypeScript + Vite + Tailwind app — tab shell (Chat | Jira Board), BoardTab/BoardColumn/IssueCard components, typed api.ts, Vitest tests; the chat tab is a placeholder until D14-b. demos/serve.py (new): uvicorn launcher. fastapi + uvicorn[standard] added to pyproject.toml; frontend/node_modules and frontend/dist gitignored. The canned Jira sample grew from 2 to 5 issues when JiraSource was extracted board-first (a real board needs issues spanning multiple columns) — see the decision log entry below for the resulting records_accessed change on the react path. Tests: tests/unit/tools/test_jira_source.py (5, new) + tests/unit/web/test_jira_board.py (6, new), both fully offline (FastAPI TestClient) plus frontend Vitest. 477 unit+integration+e2e tests green (468 unit + 5 integration + 4 e2e), ruff + mypy --strict clean, endpoint verified live. Reviewed by python-reviewer (Approve, no CRITICAL/HIGH). No TRACE_SCHEMA.md change. Block D14-b — chat tab + plan-card/approve, the second sub-block of the D14 web UI, built by the MAIN SESSION under normal TDD, not the deep agent: chatbot/web/chat.py (new) — ChatService.send() drives pipeline.process(...) then RELOADS the conversation from the store (PipelineResult carries only response + trace_id, not the resulting state or pending_plan_id); when the deep agent paused (AWAITING_INPUT + a pending plan) it loads the StoredPlan from the plan store and projects it into a PlanView/PlanStepView DTO — a structured plan card the UI renders with an Approve button. Pydantic ChatRequest/ChatResponse; `POST /api/chat` registered via build_router(service). The web layer is a pure READER of conversation + plan state (single-writer rule preserved — it never calls .save() on either store) and never constructs a trace or opens the write gate; approval is implicit — any next message on a paused conversation resumes and IS the approval (Decision K.1's turn-2-is-approval, now reachable from the UI). chatbot/web/app.py — create_app gains an optional chat_service param and registers the chat router under /api; the module-level `app = create_app()` was REMOVED so create_app stays a pure, settings-free, offline factory (unit tests importing it never load settings or build a pipeline). chatbot/web/server.py (new) — the production uvicorn entrypoint (`chatbot.web.server:app`): imports config.settings, builds the real pipeline via build_pipeline, constructs ChatService over the settings-configured ConversationStore/PlanStore dirs with a fixed demo Principal, mirroring demos/chat.py. demos/serve.py retargeted to chatbot.web.server:app. frontend/src/chat/ (new): ChatTab (conversation switcher + thread + composer), Message, PlanCard (renders StoredPlan steps + an Approve button — approve POSTs a plain confirmation message; modify/cancel is Phase 5, per Decision D14), Vitest-covered. Two review-driven hardenings (both python-reviewer MEDIUM, both fixed): a `_MAX_CONVERSATION_ID` = 128 cap on ChatRequest.conversation_id (an unbounded all-alnum id passes the identifier charset guard but would blow the OS path limit at write time — the id becomes a filename in both stores) returning 422; and `_safe_get_conversation`/`_safe_get_plan` wrapping the post-turn store reads so a corrupt store/plan file degrades to a 200 with no plan card instead of a 500 on a turn that already ran successfully (also closes two python-reviewer LOW findings: PlanView.status is now the PlanStatus Literal, not a bare str, and `awaiting_approval` is defined to imply a non-null plan, never true when the reload failed). Tests: tests/unit/web/test_chat.py (7, new, fully offline via FakeLLMClient — fast-idle-no-plan, deep-plan-card-awaiting-approval, plan-step field shape, continuation-is-approval, unsafe/overlong conversation-id 422s, corrupt-plan-reload degrades not 500) + 3 frontend Vitest chat tests. 484 unit+integration+e2e tests green (475 unit + 5 integration + 4 e2e; 478 offline), ruff + mypy --strict clean. Reviewed by python-reviewer (Warning-level approve — the two MEDIUM + two LOW above, all fixed and covered by new tests) and ws1-invariants (all PASS: single writer of conversation state, lead owns plan store — see the decision log entry below on the read-only view-projection distinction —, trace ownership, actions_taken/access_mode unaffected). No TRACE_SCHEMA.md change. Block D14-c — live progress via SSE + the "discuss in chat" thin-reference ticket handoff, the third and final sub-block of the D14 web UI, built by the MAIN SESSION under normal TDD, not the deep agent: chatbot/strategies/base.py gains a frozen ProgressEvent(kind, step_id, agent, detail) + PROGRESS_* kind constants + a ProgressSink type + emit_progress(sink, event) — the single fire-and-forget choke point (no-op on a None sink; logs and swallows any callback exception so a raising or slow callback can never break or block the run). StrategyContext gains on_progress: ProgressSink | None = None (frozen, defaulted None so the CLI, tests, and every strategy stay byte-for-byte unchanged when unset). chatbot/core/pipeline.py threads on_progress through process(...) into the StrategyContext. chatbot/strategies/deep_agent/strategy.py emits at the already-existing trace-record seams (plan_proposed, plan_approved after open_write_gate, step_started/step_finished around each run_specialist call, synthesising, done) — the on_progress retrofit really was one line per record point, as anticipated when D14 was designed. Per the human-agreed extension of the original D14-c design (this session): chatbot/strategies/react/loop.py now also emits a thinking event per loop iteration and a tool_call event (detail = tool name) per tool, threaded through by react/strategy.py; deep-agent specialists (agents/base.py's run_specialist) deliberately do NOT pass on_progress into their own run_react_loop call, so specialist sub-loops never double-emit against the lead's own step_started/step_finished milestones. chatbot/strategies/fast/strategy.py emits a single thinking event so even the one-call fast path isn't a blank UI. chatbot/web/progress.py (new): event_to_dict + sse_frame, tiny pure helpers turning one ProgressEvent into a JSON payload and an SSE data: frame. chatbot/web/chat.py: ChatService.stream() runs the turn in a daemon worker thread (pipeline.process is synchronous and blocking) whose on_progress sink pushes events onto a queue.Queue; the generator drains the queue and yields SSE progress frames followed by one final result frame carrying the full ChatResponse. New route POST /api/chat/stream (StreamingResponse, media_type="text/event-stream") shares the same conversation-id boundary validation as POST /api/chat. Frontend: api.ts gains streamChat (fetch + ReadableStream SSE parsing); frontend/src/chat/ProgressStream.tsx (new) renders friendly milestone labels; ChatTab now streams and shows live progress. The board→chat thin-reference handoff also landed this block: an issue card's "Discuss in chat" button composes a key/title/url message and switches to the chat tab (App.tsx keeps both tabs mounted so the handoff doesn't lose chat state) — per Decision D14's design, this is a thin reference, not an attachment (would wrongly trip Decision J's attachment→react pre-check) and not the full ticket body (stale snapshot, token bloat). Tests: 3 new tests in tests/unit/strategies/test_deep_agent.py (turn-1 plan_proposed event, full turn-2 milestone sequence in order, a raising callback never breaking the run) + 1 new test in tests/unit/strategies/test_react.py (thinking + tool_call emission) + 3 new tests in tests/unit/web/test_chat.py (fast stream, deep stream, unsafe-id-rejected-on-the-stream-route) + 8 frontend Vitest tests total (progress-milestone rendering in ChatTab.test.tsx, discuss-in-chat handoff in BoardTab.test.tsx). While reconciling test_deep_agent.py's row count for this pass, also backfilled tests/tests_registry.md's pre-existing gap for test_writer_step_self_verifies_in_the_sandbox (K.1 revision, landed at the flagship gating e2e block but never catalogued). 491 unit+integration+e2e tests green (482 unit + 5 integration + 4 e2e; 486 unit+e2e, 485 offline) + 8 frontend Vitest, ruff + mypy --strict clean. Reviewed by python-reviewer (Approve, no CRITICAL/HIGH), ws1-invariants (all PASS, no TRACE_SCHEMA shape change), security-reviewer (no CRITICAL/HIGH; the SSE worker-thread streaming path's residual risk recorded in the decision log below as an accepted POC-scope gap). Live-verified: a fast turn streamed a thinking frame then a result frame carrying a real Anthropic API response. Block D14-c COMPLETE — the whole D14 web UI (chat tab + Jira board tab, D14-a/b/c) is now done. Showcase preparation (2026-07-07, three commits, MAIN SESSION, not the deep agent) — three small changes get the showcase run itself ready: (1) a0f5279, a `live_external_tools: bool = False` setting (config/settings.py) that `web/server.py`'s `build_web_app` reads and passes through to `build_pipeline`, so a human can drive the flagship journey (pick a Jira ticket → plan → approve on the plan card → execute → real PR) through the web UI instead of only `demos/run_flagship.py`'s CLI driver; off by default keeps the default server/units/CLI fully offline. `chatbot/tools/github_mcp.py` gains the shared `load_pat_from_dotenv` (lifts the PAT from `.env` into `os.environ`, never printed, so the MCP subprocess receives it) — it only runs on the live-tools path. The canned Jira tickets were reframed to WS1's own backlog (keys FOO-101..105), FOO-101 the showcase target. Reviewed by python-reviewer (approve) and ws1-invariants (all PASS — offline-by-default airtight, single `open_write_gate()` call site unchanged, writer/lead separation intact, no TRACE_SCHEMA.md change); formal reviews + this doc-keeper pass were initially deferred to a rate limit and caught up together. (2) 5f8254e, a real Jira source: `chatbot/tools/jira_real.py`'s `RealJiraSource` (Jira Cloud REST via `httpx`) + `build_jira_source`, selected from config — when `use_real_jira` is set and all four of `jira_base_url` (must be `https`), `jira_email`, `jira_api_token`, `jira_project_key` are present, BOTH the board tab and the agent's `jira_search_issues` tool read a real site (one source, two consumers, per Decision D14); otherwise the canned stub (default, offline). Wired via `build_pipeline(jira_source=...)` + `web/server.py`; the board surfaces a `JiraError` as a 502, the agent tool as a correctable observation. Reviewed by python-reviewer (approve) and security-reviewer (no CRITICAL/HIGH — token only in the auth header, never in URL/logs/errors/traces; no SSRF; TLS on). Robustness fixes applied during review: any unexpected/hostile response (bad shape, `InvalidURL`, non-JSON) normalises to `JiraError`; a non-`https` base URL falls back to the stub (no cleartext Basic auth); the `httpx` client closes on app shutdown via FastAPI's lifespan. (3) 15a9f0e, the board→chat "Discuss in chat" prefill (`frontend/src/App.tsx`) now frames a full piece of work that REQUIRES external action (read the repo, then open a PR against a named target repo, never pushing straight to main) so the router classifies it to the deep agent — a bare "write a script" ask was being classified fast and answered inline, silently defeating the showcase. Also hardened the live-tools offline test to assert the PAT loader is NOT called when `live_external_tools` is False (a python-reviewer gap on commit a0f5279). 505 unit+e2e tests (501 unit + 4 e2e) + 5 integration tests + 8 frontend Vitest, 504 offline (verified via `pytest --collect-only`, per [[pytest-collect-not-grep-for-test-counts]]). No TRACE_SCHEMA.md change across any of the three. Showcase run (2026-07-20) — the final remaining item: (a) the human ran the Jira-ticket-to-PR flow through the web UI; (b) a live 4-turn demo drove ONE conversation routed fast → react → deep in sequence, with the deep turn implementing Jira ticket FOO-101 and opening real PR #6 (branch foo101/summary-20d1cb68) with actions_taken populated (create_branch → push_files → create_pull_request, all success + step-linked) — validating the Jira-ticket-to-PR flow end to end. Decision D15 — the plan-refinement dialogue — MOVED from Phase 5 into Phase 4 at the human's request ("fix the plan-approval bug in this phase and remove it from phase 5") and BUILT + reviewed + committed + pushed on phase-4 (13ce642 feat(deep-agent), 9d9a83a feat(web)): it replaces the one-shot "any turn-2 message = approval" (the tested-broken footgun from 2026-07-13, Decision K.1) with a multi-turn confirmation dialogue driven by an explicit structured `ApprovalIntent` (APPROVE/SUGGEST_CHANGES/ASK/CANCEL, `chatbot/strategies/base.py`) — never inferred from message text — threaded `pipeline.process(approval_intent=)` → `StrategyContext.approval_intent` → `DeepAgentStrategy._resume`. Only `ApprovalIntent.APPROVE` reaches `open_write_gate()`; a missing/unknown intent defaults to `SUGGEST_CHANGES` (never `APPROVE`), matched via an exhaustive dispatch ending in `assert_never` (fail-safe, no fall-through-to-approve). `_resume` branches into `_cancel` / `_discuss` (ask) / `_revise` (suggest_changes) / `_revision_failed` / `_approve_and_execute`: `suggest_changes` revises the plan in place and re-pauses; `ask` answers and re-pauses (plan unchanged); `cancel` discards to IDLE with no LLM call; each re-pause and halt path records its trace `Plan` block and runs the cross-ref audit. LEAN MODEL (explicit decision): a proposed/refined plan stores NO content hash (`plan_hash==""` until approval); the hash is computed ONCE at approval, as the fingerprint of exactly what executes. Consequence: the old between-turns re-hash-and-compare tamper check is INTENTIONALLY DROPPED — an accepted POC-scope residual risk (decision log below). New `DeepAgentPhase.CANCELLED` (projects to IDLE) in `chatbot/core/state.py`; `PlanStatus` gains `"cancelled"` in `plan_store.py`. `planning.py` gains `REVISE_SYSTEM_PROMPT`/`PREFIX` + `DISCUSS_SYSTEM_PROMPT`/`PREFIX` (revise reuses `parse_plan_text`/`validate_plan`/`plan_hash_for`). `_trace_plan` now records a user-driven `"revised"` `PlanRevision` (origin + change text) on a refine. NO TRACE_SCHEMA.md shape change (the `"cancelled"` status/phase strings + `"revised"` origin already fit the frozen shape). Web: `ChatRequest.intent: ApprovalIntent | None` (pydantic enum → 422 on a garbage intent), `PlanView.version`. `chat.py`'s docstring contract changed from "approval is implicit" to the explicit-intent contract. Frontend: `PlanCard.tsx` now has four affordances (Approve & run / Suggest changes / Ask a question / Cancel); a free-text message typed during a pause defaults to refine, never a silent approval. `demos/chat.py` gained `/approve` `/cancel` `/ask` commands; the flagship e2e + `demos/run_flagship.py` now pass explicit `ApprovalIntent.APPROVE`. Reviews (all HIGH/MED fixed): python-reviewer (HIGH = fail-safe `assert_never` instead of fall-through-to-approve; MED = `_revision_failed` must record the plan block; LOW = stale plan_store hash comment), ws1-invariants (7/7 PASS), trace-builder (gaps closed — `_revision_failed`/empty-plan-halt/already-handled all now call `set_plan`; `origin="revised"` on refine), security-reviewer (clean; added a 422 test for a garbage intent). Live-verified against the real opus model: propose → suggest_changes (genuinely revised the plan) → ask → a bare no-intent message (refused to execute) → approve (opened the gate) — only APPROVE opened it. This resolves Decision D15 / the K.1 2026-07-13 "tested broken" finding (moved to §6 "Resolved decisions" in CLAUDE.md). PHASE-CLOSE REVIEWS: ws1-invariants full sweep (all 13 invariants + all four D4 sub-items enforced in code + all architectural invariants; D15 no regressions; invariant-clean for close) and security-reviewer (no CRITICAL/HIGH; phase security-clean) both PASS — two new accepted POC-scope LOW notes recorded in the decision log below; the five prior residuals still hold. Test/lint state at close: 513 unit + 5 integration + 4 e2e tests (522 total; 516 offline, excluding the one live-gated flagship e2e) + 8 frontend Vitest, ruff + mypy --strict clean, ~95% coverage (verified via `pytest --collect-only`, not grep). Artifacts committed this session: the WS1 handbook (daee03c) and three draw.io architecture diagrams under `docs/diagrams/` (70588bc). A new Phase 5 item surfaced during the showcase demo: the GitHub read tool returns file metadata/SHAs but not the file text body, blocking a researcher/reviewer from reading existing repo content (see Phase 5 section below). Phase 4 CLOSED — human-confirmed 2026-07-20.
**Working:** —
**Broken / in progress:** —
**Next step:** Phase 4 is CLOSED (human-confirmed 2026-07-20). All planned Phase 4 scope — the flagship block (groundwork, gating e2e D12, the whole D14 web UI, showcase preparation, the showcase run itself), the full D4 invariant sweep, and Decision D15 (pulled forward from Phase 5) — is done. Next: Phase 5 — deep agent depth (failure recovery, capped fix-and-verify, one codified workflow, MCP client genericization; plan negotiation is already done via D15).

---

## Phase 5 — Deep agent depth

**Goal:** the messy paths — plan negotiation, failure recovery, sandbox
execution, capped fix-verify loop, one codified workflow.

**Status:** NOT_STARTED

**PRD build-order steps:** 24 (plan negotiation), 25 (failure recovery),
26 (capped fix-verify), 27 (codified workflow)

**PHASE-START READ (first session of this phase):**
```
PRD §5.3            plan negotiation — revise not regenerate, AWAITING_INPUT loop
PRD §5.4            codified workflows — workflow registry, plan_origin field
PRD §8.1            failure recovery — retry/skip/cancel, user-driven, unbounded
PRD §9.3            fix-and-verify cap — hard counter, cap → AWAITING_INPUT
ARCHITECTURE.md     full — you are extending the deep agent you built in Phase 4
(no need to re-read the full deep agent sections from Phase 4 unless stuck)
```

**What needs to happen:**
```
- plan negotiation (§5.3): DONE — landed in PHASE 4, not here. Pulled
  forward from this section at the human's request 2026-07-20 ("fix the
  plan-approval bug in this phase and remove it from phase 5") as
  Decision D15: a multi-turn PLAN-REFINEMENT DIALOGUE at the
  AWAITING_INPUT pause, driven by an explicit structured `ApprovalIntent`
  (approve / suggest_changes / ask / cancel) rather than the old one-shot
  "any turn-2 message = approval". Full build detail: Phase 4 section
  above ("Done" paragraph, 2026-07-20) and the decision log's 2026-07-20
  "D15 RESOLVED" entry. Nothing remains to build here for plan negotiation.
- NEW (2026-07-20): the GitHub read tool
  (`chatbot/tools/github_read_tool.py`) returns file metadata/SHAs but not
  the file text body (via the MCP `get_file_contents` + `extract_text_
  content`), so a researcher/reviewer specialist cannot actually read
  existing repo content. Surfaced during the showcase demo — a
  "summarise the repo" deliverable couldn't be verified, so the reviewer
  honestly blocked (the honesty cascade working as designed, not a
  crash); worked around in the demo with a self-contained deliverable.
  Not a Phase-4 blocker; needed for any Phase 5 specialist work that
  reads existing repo content rather than only writing new files.
- failure recovery (§8.1): execution step fails → AWAITING_INPUT; offer
  retry/skip/cancel; user-driven, no limit; cancel always returns to IDLE;
  cascading failures each get their own pause; cause surfaced in message
- capped fix-verify (§9.3): hard counter in code (not a prompt); default
  cap [OPEN: 5]; each iteration a separate execution_event; on cap →
  AWAITING_INPUT (keep-trying / accept-partial / stop)
- codified workflow (§5.4): one simple read-only workflow in
  strategies/deep_agent/workflows/<name>/workflow.yaml; lead checks
  workflow registry before free-planning; plan_origin: codified; same
  execution machinery, different plan source
- [SCOPE ADDITION, agreed in session 2026-07-06 — beyond the PRD's steps
  24-27 above] MCP client genericization: today adding a new MCP tool
  integration (e.g. Jira write, Bitbucket) means touching main code in
  multiple places — a new tool file, plus wiring into
  chatbot/core/pipeline.py's build_pipeline() (the live_external_tools
  block) and chatbot/strategies/deep_agent/strategy.py. Replace with a
  config/registry-driven way to register a new MCP integration: drop in
  the new tool file (still following the read/write split by AccessMode,
  per Decision K — this split is load-bearing for the write-gate/plan-
  approval machinery, not just style) plus a config entry, with NO further
  edits needed to pipeline.py or strategy.py. Lands alongside D13 (skill
  discovery `description` frontmatter, CLAUDE.md §7) — same underlying
  refinement (config-driven capability registration instead of hardcoded
  wiring), agreed together in the same 2026-07-06 session.
- run it: (a) plan negotiation — modify, re-present, approve;
  (b) failure mid-execution — skip one step, continue;
  (c) codified workflow runs to completion
- commit: "Phase 5 complete — deep agent full behaviour"
```

**Done:** plan negotiation (§5.3) — see the "removed from this section" note above; it landed in Phase 4 as Decision D15.
**Working:** —
**Broken / in progress:** —
**Next step:** Phase 4 CLOSED 2026-07-20, human-confirmed. Begin Phase 5 planning: failure recovery (§8.1), capped fix-and-verify (§9.3), one codified workflow (§5.4), MCP client genericization (2026-07-06 scope addition), and the GitHub read-tool file-content gap (2026-07-20 item, above).

---

## Phase 6 — Journeys & polish

**Goal:** all four E2E journeys pass; coverage ≥ 85%; ARCHITECTURE.md final;
30-minute comprehension verified.

**Status:** NOT_STARTED

**PRD build-order steps:** 28 (integration tests), 29 (e2e journeys), 30 (architecture doc)

**PHASE-START READ (first session of this phase):**
```
PRD §17.1           the four journeys — exactly what must pass
PRD §17             build order — confirm nothing was missed
TRACE_SCHEMA.md     skim §6 invariants — e2e tests assert against these
ARCHITECTURE.md     full — you are about to finalise this; read it critically.
                    does it match the built system? can someone unfamiliar
                    understand it in 30 minutes? fix what's wrong.
```

**The four journeys (PRD §17.1):**
```
1. FAST       "Why am I getting this error?"
              inline error, pure reasoning, no tools, complete trace
2. REACT      "What's the status of ticket FOO-123?"
              tool loop: fetch ticket → follow links → answer
3. DEEP free  "Research how our services handle retries, write a comparison"
              free-planned: plan → confirm → specialists → synthesis
4. DEEP cod.  "Summarise open FOO tickets, draft a Confluence update"
              codified workflow, plan_origin: codified
(optional 5)  test-repo: "read repo, run tests, report" — sandbox demo
```

**What needs to happen:**
```
- tests/integration/: one test per routing path (fast, react, deep)
- tests/e2e/: one test per journey — runs the full pipeline, asserts
  the trace is complete and correct, asserts actions_taken == []
- coverage pass: run coverage, identify gaps, fill to ≥ 85%
- ARCHITECTURE.md: final pass — does it reflect the built system?
  can someone unfamiliar understand it in 30 minutes?
- commit: "Phase 6 complete — WS1 POC done"
```

**Done:** —
**Working:** —
**Broken / in progress:** —
**Next step:** blocked on Phase 5

---

## Decision log

> Build-time decisions and [OPEN] resolutions. One entry per decision.
> Format: date · decision · reason.
> When an [OPEN] item from the PRD is resolved, record it here AND update
> the PRD §19.1 (resolved) table.

| Date | Decision | Reason |
|------|----------|--------|
| pre-build | Raw Anthropic SDK, no agent framework. | Explicit auditable orchestration; trace needs us to own every call; WS5 migration; orchestration already designed. PRD §3.6. |
| pre-build | API is stateless — WS1 holds all state and replays per call. | Rationale for all three stores. Standard chatbot pattern. PRD §3.7. |
| pre-build | Org conventions owned by the WS1 team → org skills dev-controlled, ship with code. | Team designing WS1 owns org conventions for the POC. PRD §11.1. |
| pre-build | User-skill store via source-agnostic interface; POC store = Bitbucket test repo. | WS1 is read-path only; source-agnostic keeps future contribution method cheap. Bitbucket maps to a central authority. PRD §11.2. |
| pre-build | Sandbox = single premade Dockerfile, fixed contents, one known test repo. | Dependencies known in advance; proves the pattern without arbitrary-repo complexity (deferred to WS2). PRD §9.2. |
| pre-build | Two-layer protection: network perimeter (firewall/Artifactory) + sandbox (execution containment). | They guard different things; both matter for MRV story. PRD §9.2. |
| pre-build | Attachments → ReAct; 10 MB cap; no type gating; honest failure if unreadable. | Model reads common formats natively; size cap is the only real concern; crisp routing rule; honest failure over pre-rejection. PRD §12.1. |
| pre-build | No MLflow. Trace schema IS the tracing — richer than MLflow's. | MLflow is experiment tracking / observability; WS1's trace is MRV evidence with tamper-evidence, invariants, hash chain. Adding MLflow would be double-logging a weaker record. Revisit for WS4 evaluation. |
| 2026-06-23 | Spine strategy is named "fast" (not a separate "echo" strategy). | The router stub returns the real strategy name; "echo" was only shorthand for "the spine e2e is trivial". The Phase 1 fast strategy is a no-LLM echo placeholder that Phase 2 fleshes out — same name/interface, no churn. |
| 2026-06-23 | Pipeline owns the per-request trace (not the strategy). | Guarantees one trace per request even when a strategy raises (top-level handler), per PRD §15. StrategyResult is therefore just the response. |
| 2026-06-23 | tracing/ and the stores take paths by injection; no config import. | Keeps them pure, independently unit-testable seams and avoids coupling tests to env (anthropic_api_key). The pipeline factory injects settings at wiring time. |
| 2026-06-23 | Identifiers used as filenames (conversation_id, trace_id) are validated against `^[A-Za-z0-9_-]+$` before touching the filesystem. | Prevents path traversal (e.g. "../../etc/...") found by the python-reviewer subagent. New leaf module chatbot/identifiers.py. |
| 2026-06-23 | TraceStore takes only traces_dir; blobs always live at traces_dir/blobs. | The previous blobs_dir override was a dead path (write ignored it) and a separate dir would break the "blobs/..." refs stored in the trace. Refs must resolve against traces_dir. |
| 2026-06-23 | Concurrency / atomic-write (TOCTOU) permanently out of scope. | WS1 is single-conversation, single-threaded by design (ARCHITECTURE §13). Not a concern now or later; the exists-then-write check is sufficient. No security-reviewer pass needed for the POC. |
| 2026-06-23 | D1 RESOLVED: add `StrategyResult.next_state` now (defaulted IDLE); pipeline transitions to `result.next_state`. | Cheap forward-compat for the deep agent's AWAITING_INPUT/BUSY returns; removes a hardcoded IDLE from the pipeline. Fast/ReAct unchanged. Full record: CLAUDE.md §6. |
| 2026-06-23 | D2 RESOLVED: accept frozen-dataclass mutable dict fields as-is (no MappingProxyType). | `to_dict()` deep-copies on persist so the written trace + integrity hash are safe; single-threaded by design. CLAUDE.md §6. |
| 2026-06-23 | D3 RESOLVED: add `TraceBuilder.record_llm_call_with_blob(...)` with auto `llm-N` refs + blob wiring before the fast strategy's first real call. | Removes error-prone manual ref/blob assembly every strategy would otherwise repeat. CLAUDE.md §6. |
| 2026-06-23 | D4 DEFERRED: trace-invariant enforcement in code. Revisit Phase 4. | POC focus; nothing in Phases 2–3 emits agent invocations/tool/execution events, and part (4) would touch the FROZEN schema → needs human sign-off. CLAUDE.md §7. |
| 2026-06-24 | A RESOLVED: POC user-skill store = local source, not Bitbucket. | No external dependency for the POC; source-agnostic interface preserved. |
| 2026-06-24 | B1 RESOLVED: strategies receive TraceBuilder via StrategyContext.trace. | Strategies record into the trace; pipeline remains sole finaliser/writer (trace-on-failure invariant preserved). |
| 2026-06-24 | C RESOLVED: thinking OFF on the fast call. | Latency — fast = one pure-reasoning call, no tools. Temperature not sent (recorded as 1.0 default). |
| 2026-06-24 | D RESOLVED: router classifier stays a stub in Phase 2. | Everything routes to fast; real Haiku classifier deferred to Phase 3 when react becomes a distinct target. |
| 2026-06-24 | Cost pricing source RESOLVED: config/pricing.yaml. | Versioned companion with per-million-token rates; pricing_table_version recorded in every trace. Moved from CLAUDE.md §5 open decisions. |
| 2026-06-24 | E RESOLVED: user skills are user-scoped (keyed by user_id), available across ALL conversations, read fresh per request. Not session-scoped. | Clarifies that session-scoped data is the conversation history (already built); user skills are always-on for that user across conversations. Full record: CLAUDE.md §6. |
| 2026-06-24 | F RESOLVED: milestone 2b split into Stage 1 (dev-controlled tiers: fragment loader, composer, registry, local store, wire FastStrategy) and Stage 2 (user-skill ingestion write-path helper, additive, zero read-path change). | Reduces scope risk; Stage 1 delivers full three-tier composition; Stage 2 is independently verifiable. CLAUDE.md §6. |
| 2026-06-24 | G RESOLVED: 2b populates the existing FROZEN skills_resolved block — no schema change needed. | SkillRef, SkillsResolved, TraceBuilder.set_skills_resolved + finalise wiring already built in 2a. 2b fills them in. |
| 2026-06-24 | H RESOLVED: doc reconciliation — PRD §11.2/§11.3 + ARCHITECTURE §10 updated Bitbucket→LOCAL (superseded by decision A); TRACE_SCHEMA.md prose corrected "team"→"user" (prose-only, freeze intact, human-authorised). | Keeps written docs consistent with locked decisions and the frozen JSON keys (user_skills). |
| 2026-06-26 | D10 DECIDED: user-skill delivery differs by strategy. Fast = always-on (composed into system prompt). React/deep = on-demand via a skill tool (agent pulls user skills as needed; loads are trace tool_calls — audit for free). Org + strategy tiers always code-injected unconditionally. No router-level skill selector. Nothing to build now; skill tool lands at Phase 3+. | Defines the fast vs react/deep delivery split for user skills. CLAUDE.md §7 D10. |
| 2026-06-26 | J RESOLVED: router classification rubric — layered: deterministic pre-checks first (paused deep agent -> deep resume; attachment -> react), then cheap Haiku classifier with two yes/no questions: Q1 external-data-needed? (no -> fast, yes -> Q2); Q2 plan-worthy? (no -> react, yes -> deep). Low confidence -> clarify. Skill-blind (D10). Maps field-for-field to the frozen Routing trace block — no schema change. Build: Phase 3, replacing the stub (Decision D). Also: D11 DEFERRED — cross-strategy escalation mid-run (strategy hands off when work exceeds its shape) left out of POC scope; misroutes degrade rather than self-heal, acceptable for POC. | Concrete rubric for the real router classifier (Phase 3). CLAUDE.md §6 J + §7 D11. |
| 2026-06-28 | D6 RESOLVED: `add_cost` multi-call accumulator built in Phase 3 block 3a. Replaces last-writer-wins `set_cost` for multi-call strategies (react/deep). Additive accumulation across models; merges same-model breakdowns; raises on pricing_table_version mismatch. | Required for react: classifier (Haiku) + strategy steps all price into one trace. CLAUDE.md §6. |
| 2026-06-28 | D4 PARTIAL RESOLVED (write-guard only): `record_tool_call` and `record_external_data_access` now raise ValueError when `access_mode=="write"` (block 3c). D4 items (2)-(4) (network=none for execution events, cross-ref existence, llm_call_ref plural) remain deferred to Phase 4 — no agent invocations or execution events emitted until deep agent. CLAUDE.md §7 D4. | Prevents the trace from recording a write in WS1's read-only audit trail. |
| 2026-06-29 | MCPs (Phase 4): GitHub (read+write) + Jira (read); Confluence DROPPED. | Confluence not needed for flagship journey; GitHub write is required by Decision K. Replaces the "Jira, Confluence" default. CLAUDE.md §6. |
| 2026-06-29 | Container runtime RESOLVED: Docker (user has Docker locally; no platform-team confirmation needed for POC). | Unblocks Phase 4 sandbox build. Replaces the "confirm with platform team" open item. CLAUDE.md §6. |
| 2026-06-29 | P4-A RESOLVED: specialists are tool-capable mini-agents (scoped ReAct loop, reuse react/loop.py). Diverges from PRD §7 "one LLM each". | Researcher must read external data (Jira/GitHub); a pure-reasoning single-shot specialist can't self-serve, forcing the lead to become the universal data-fetcher. CLAUDE.md §6. |
| 2026-06-29 | P4-B RESOLVED: AgentInvocation.llm_call_ref -> llm_call_refs: tuple[str, ...] = (). FROZEN schema amendment (human signed off). Applied atomically at block 4a. Resolves D4 item (4). | Tool-capable specialists (P4-A) make multiple LLM calls per invocation; singular ref no longer fits; symmetric with existing tuple groupings. CLAUDE.md §6. |
| 2026-06-29 | P4-C RESOLVED: lead model = claude-opus-4-8; specialists = claude-sonnet-4-6. pricing.yaml gains opus-4-8 entry (PLACEHOLDER at 5/25 per million; version 2026-06-29). config/models.yaml + config/pricing.yaml already updated. | opus-4-8 was unpriced — fail-fast on first deep request; lead/specialist model split matches reasoning depth required. CLAUDE.md §6. |
| 2026-06-29 | P4-D RESOLVED: Docker sandbox + code_generator built in Phase 4. Sandbox demo folded into flagship journey (Decision K) — no separate execute-only test. | Container runtime confirmed Docker; old read-only flagship never ran code — awkward sandbox demo. CLAUDE.md §6. |
| 2026-06-29 | K RESOLVED: WS1 gains a GATED write path. AccessMode.WRITE added; trace guards flipped from forbid to gate; ActionTaken FROZEN record + record_action builder path. GUARDRAIL: plan-then-confirm (APPROVE-ONLY). Scoped to deep agent under approved plan — fast/react remain read-only. Full amendments (schema, ~13 test rewrites, site Ch.08/Ch.11) land at blocks 4a + 4b. Secret management waived (POC). | Flagship journey requires real GitHub PR/issue writes; write path is gated, not open — audit guarantees preserved for non-write paths. CLAUDE.md §6 K. |
| 2026-06-29 | D12 DEFERRED: write target for e2e build-a-UI journey (new branch in this repo vs. a separate clone). Does not block build — GitHub write tool takes repo coordinate at call time (target-agnostic). Revisit before running e2e. | Target-agnostic by design; defer until e2e is about to run. CLAUDE.md §7 D12. |
| 2026-06-29 | Phase 4 implementation shape adopted: (1) GitHub MCP = option (b) — WS1's own stdio/JSON-RPC client to a locally-run GitHub MCP server (not the Anthropic SDK connector, which executes tools inside the API and breaks trace ownership); PAT auth; secret management waived for POC. (2) Planner defaults: code_generator = writer specialist's LLM output (not a separate tool); turn-2 continuation = plan approval (modify/cancel deferred to Phase 5). (3) 8-block walking-skeleton order finalised (4a → 4-seam → 4-loop → 4c → 4b → 4d → 4e → flagship). | Seals Phase 4 build plan before the first block. See Phase 4 block list above. CLAUDE.md §6 K.1. |
| 2026-06-30 | ExecutionTool.describe_execution(call_raised: bool) — PRD §8 sandbox outcome classification encoded at the Protocol seam. A tool that raises (could not run) maps to outcome="could_not_run" (step failure); one that returns normally (ran, may have reported failures) maps to a success-class outcome — even a non-zero exit code is step success. Boolean param makes the distinction impossible to misclassify at the call site. Wrapping the call in the loop preserves the never-raises contract even if a tool's describe_execution implementation itself raises. | Encodes the ran+failed≠step-failure rule (PRD §8) as an interface contract rather than a caller convention; lets the loop remain invariant-clean regardless of tool quality. |
| 2026-07-03 | Block 4b security deferrals recorded as POC-scope (security-reviewer, not fixed): (1) the GitHub PAT is visible via `docker inspect` on the running github-mcp-server container for the short lifetime of a call (inherent to passing secrets with `docker run -e`); (2) `build_github_mcp_client` forwards the full host environment to the `docker run` subprocess, not a minimal allow-list. Both fixed items (DoS read-timeout/line-size caps, image digest pin) were applied; these two were not — no secret manager or env allow-listing exists in the POC. | Secret management was already WAIVED for the POC by Decision K; these are the concrete instances of that waiver surfacing in block 4b's implementation. Revisit if WS1 ever runs against a real/sensitive GitHub org. |
| 2026-07-05 | D12 RESOLVED: the flagship e2e write target is THIS repo — the deep agent writes to a NEW branch and opens a PR against it (a human merging the PR is the second, human, gate on top of Decision K's plan-approval gate). Flagship shape settled as a SIMPLE journey (read the repo → generate a small script/doc → sandbox-check it → open the PR) as the gating acceptance e2e, PLUS a separate showcase run where the deep agent builds the first slice of the D14 chat UI (FastAPI `POST /chat` + a minimal chat page) on the same plan/execute/synthesise machinery — Phase 6 then builds further on that PR's UI slice. | Unblocks the flagship block's GitHub write-tool wiring (branch/push/PR, not just the read+issue tools built at 4b); keeps the gating e2e small and honest while still demonstrating the sandbox + a real external write end to end. Moved from CLAUDE.md §7 deferred to §6 resolved. |
| 2026-07-05 | trace-builder review of block 4e flagged three PROSE-only gaps in TRACE_SCHEMA.md, left UNFIXED pending human sign-off (the file is frozen; recorded here rather than touched): (1) the doc's `model_source` vocabulary example ("system_default/strategy/agent_override") doesn't show the actual emitted colon-convention values (`"strategy:deep_agent"`, `"agent:deep_agent.researcher"`) — pre-existing since Phase 2, not introduced by 4e; (2) invariant-5's prose doesn't explicitly say `approved_version` may be `None` on a turn-1 (proposed, not yet approved) trace; (3) the worked example's "all_tools_available" plan-validation check isn't actually implemented — block 4e's plan steps don't name tools, only agents, so there is nothing for that check to inspect. | Same pattern as Decision H (prose-only frozen-file fixes need explicit human authorisation before editing) — these are flagged, not silently left for a future session to rediscover. No schema shape change proposed. |
| 2026-07-05 | Flagship block sequencing REVISED (refines the D12 shape recorded earlier this date): (1) the gating e2e runs FIRST, CLI-driven, before any UI work — D12's simple journey (read this repo → generate a small script/doc → sandbox-check → open a real PR on a NEW branch of this repo); smallest blast radius for the first real gated write, validated before UI layers are added (no failure recovery exists until Phase 5). (2) two code guards land in the flagship block BEFORE the gating e2e, in CODE not prompts (CLAUDE.md §4): (a) the lead validates writer `extract_files()` paths — rejects traversal/absolute paths — before pushing any file to GitHub, closing the block-4d "paths returned UNVALIDATED" gap at its first consumer; (b) `validation/plan.py` gains a shape rule that a write-bearing lead step must depend on a reviewer step, so no approved plan can reach an external write without an upstream review step. (3) D14's web UI is PULLED FORWARD from Phase 6 into the flagship block and built by the MAIN SESSION under normal TDD, NOT by the deep agent (no failure recovery yet — a stalled half-built UI would block the demo). Two stories: chat interface (FastAPI `POST /chat` over `pipeline.process`, plan card + approve button for the deep agent's AWAITING_INPUT moment, SSE progress via the already-designed `on_progress` callback) and Jira board tab (`GET /jira/board` via a plain Python REST Jira adapter, outside the agent pipeline — no LLM, no routing, no trace — per the existing D14 design points). Tracked as Jira Epic "WS1 Web UI" → 2 stories → backend/frontend sub-tasks (tickets drafted, pending human sign-off before creation). (4) the SHOWCASE run changes: instead of the deep agent building a D14 UI slice, it now implements a small, crisply-scoped ticket selected from the UI's own Jira board tab, via the "discuss in chat" thin-reference handoff → plan → human approves on the plan card → execute → PR on a new branch — validating the Jira-ticket-to-PR flow end to end. Ticket kept small (3–5 step plan) because failure recovery is Phase 5; worst case on an honest stop is a stray branch with no PR (manual cleanup, reversible). (5) unchanged: full D4 invariant sweep + security-reviewer on the flagship block; human confirms before phase close. | Validates the gated write machinery on the smallest possible journey before layering UI work on top; puts path-traversal and write-without-review guards in code rather than relying on plan-time trust alone; keeps the UI build off the deep agent's still-recovery-less critical path while still demonstrating a real ticket-to-PR journey end to end. CLAUDE.md §1. |
| 2026-07-05 | Phase 5 candidates noted (not built now): (a) roster registry — the lead's planning prompt currently hardcodes four one-line agent descriptions in `planning.py`'s `PLANNING_SYSTEM_PROMPT` alongside the `PLAN_AGENT_ROSTER` constant in the same file; if the roster grows in Phase 5, generate both the prompt roster section and the validation set from one registry (name/description/model/tool-scope) to remove the prompt-vs-roster sync hazard — token cost today is trivial (~5 lines), YAGNI for now. (b) D13 (skill `description:` frontmatter) slots into Phase 5 alongside further react/deep user-skill work; the on-demand two-step (catalog → fetch body) already exists for react/deep via SkillTool — only fast injects full bodies always-on, unchanged by design. | Captured while agreeing the flagship block's revised shape so these don't need rediscovering at Phase 5 kickoff. CLAUDE.md §7 D13. |
| 2026-07-05 | Flagship groundwork RESIDUAL RISK 1 (security-reviewer H2), accepted for the POC: the human approves a plan whose steps are natural-language task text; `plan_hash` covers that text, and `lead_steps_review_gated` checks the dependency graph's SHAPE only. Nothing reconciles the approved text against the actual owner/repo/branch/files/commit-message arguments the lead's ReAct loop chooses at execution time — a step that targets a different repo/branch than what was shown for approval (model error, or a prompt injection carried in research content) is not caught by any structural or hash check. | Inherent to free-text NL plan steps (Decision K's plan-then-confirm shape); the protected-branch push guard (`_PROTECTED_PUSH_BRANCHES` in `github_write_tool.py`) narrows the blast radius (no direct-to-main) but does not close this fully. Post-POC mitigation would bind approval to concrete write parameters, not just step text. Revisit if WS1 ever targets a real/sensitive repo. |
| 2026-07-05 | Flagship groundwork RESIDUAL RISK 2 (security-reviewer M3), accepted for the POC: `lead_steps_review_gated` is an ordering/audit guarantee, not a content gate — it requires a REQUIRED `reviewer` step to have RUN (`outcome=="completed"`) before a dependent `lead` write step, not that the reviewer's verdict was "approve". A reviewer specialist that outputs "VERDICT: revise" (do not proceed) is still recorded as a completed invocation, and the dependent write step still executes. | Intentional given the human approves the whole plan upfront (Decision K) — the gate's job is proving a review happened, not blocking on its content. The tool docstrings' phrasing ("an external action is never taken unreviewed") should not be read as a stronger content-blocking guarantee than this. Revisit if plan approval ever becomes per-step rather than whole-plan (Phase 5 modify/cancel is the natural seam). |
| 2026-07-06 | K.1 revision — self-verifying writer (sandbox moves writer-side), superseding part of Decision K.1's "writer is toolless single-shot": the writer specialist gains `require_execute_only` (agents/base.py, mirrors `require_read_only` but rejects any non-EXECUTE tool at construction) and a real react loop (step_limit 10, was 1) holding ONLY the Docker sandbox — it now self-verifies its own generated code by executing it. The lead's `action_tools` narrow to ONLY the three gated GitHub write tools (the sandbox moved out of the lead). Execute and write now live in different agents, keeping `validation/plan.py`'s `lead_steps_review_gated` sound (no single agent holds both capabilities). The user explicitly chose this structural fix over a prompt-only patch — a prompt fix was impossible: only the lead held the sandbox, and `lead_steps_review_gated` can never let a pre-review lead sandbox-run step exist, since a required-reviewer ancestor cannot come before the very step it would need to review. An in-loop critic/self-correction mechanism was considered and explicitly ruled OUT of POC scope (Phase 5 territory) — the fix stays structural (tool re-scoping) plus prompt-level (reviewer rubric pinning), not a new retry/critique layer. | Three live gating-e2e runs each surfaced a distinct blocker, all of them the honesty cascade working as designed (reviewer blocks → lead refuses → zero writes), not bugs in the gate itself. Run 1: the planner assigned the sandbox-run step to the then-toolless writer (nobody advertised execute capability); the reviewer failed the unverified script — fixable only structurally, per the reasoning above. Run 2: the writer self-verified fine, but the reviewer invented an extra requirement not in the task (a file-must-already-exist check), 404'd GitHub, and blocked; fixed by pinning the reviewer rubric to the task's stated criteria only. Run 3: the e2e request's premise was stale (the target repo's default branch lacked the expected file); the researcher honestly reported it and the cascade blocked; fixed by correcting the request (and the user separately made `main` the repo's current default branch). CLAUDE.md §1/§6 K.1. |
| 2026-07-06 | D14-a: the canned Jira sample grew from 2 to 5 issues when the shared `JiraSource` was extracted board-first (`chatbot/tools/jira_source.py`) — a real board needs issues spanning multiple status columns, not a 2-issue set. This changes the agent's `jira_search_issues` tool's trace `ExternalDataAccess.records_accessed` from 2 to 5 on the react path. | Expected side effect of the D14-a merge (one source, two consumers), not a regression — flagged by python-reviewer as a LOW forward-looking note during D14-a review. CLAUDE.md §7 D14. |
| 2026-07-06 | Phase 5 scope addition agreed in session: MCP client genericization — a config/registry-driven way to register a new MCP tool integration (drop in the new tool file, still following the read/write split by AccessMode per Decision K, plus a config entry) with NO further edits needed to `chatbot/core/pipeline.py`'s `build_pipeline()` or `chatbot/strategies/deep_agent/strategy.py`. Grouped with D13 (skill discovery `description` frontmatter, CLAUDE.md §7) — both land in Phase 5, both are the same underlying refinement (config-driven capability registration instead of hardcoded wiring). A separate idea discussed in the same session, a YAML-driven agent/specialist roster catalog (to remove `strategy.py`'s hardcoded `build_researcher`/`build_writer`/`build_reviewer` imports and `_specialist_for` if/elif), was explicitly DROPPED by the human — not part of Phase 5 scope, not tracked further. Phase 4 status/content unaffected. | Adding today's MCP integrations (GitHub read+write, Jira read) required touching pipeline.py and strategy.py each time — a maintenance cost the human wants designed away before Phase 5 adds more integrations. See Phase 5 section above and CLAUDE.md §7 D13. |
| 2026-07-06 | D14-b ACCEPTED DESIGN: `ChatService` (chatbot/web/chat.py) reads the plan store directly (`PlanStore.get`) to project a `StoredPlan` into the UI's `PlanView`/`PlanStepView` plan card. Checked against Decision "lead owns plan store" (CLAUDE.md §4 "lead owns plan store"): that invariant is a WRITE-ownership rule (only the lead reads/writes to decide/mutate plan state) — a read-only, frozen-dataclass projection with no `.save()` call is a different concern and does not violate it. The web layer never constructs a trace, never opens the write gate, and never calls `PlanStore.save`; approval stays implicit (any next message on a paused conversation resumes and IS the approval, per Decision K.1). ws1-invariants confirmed this reading during D14-b review. The alternative considered — parsing the plan back out of the response string returned by `pipeline.process` — was rejected as strictly worse (fragile string-parsing of prose meant for a human, vs. a typed read of the same structured record the lead already persisted). | Gives the plan card a structured, typed source of truth instead of scraping prose, without weakening the plan store's single-writer guarantee. Flag for re-review only if "lead owns plan store" is ever tightened to an exclusive-read invariant (no other component may even read it) — not the case today. CLAUDE.md §4. |
| 2026-07-06 | D14-c ACCEPTED RESIDUAL RISK, recorded by python-reviewer + security-reviewer, not fixed: `POST /api/chat/stream` (chatbot/web/chat.py's `ChatService.stream()`) runs the turn in a daemon worker thread and drains its progress queue into an SSE response. A client disconnect does NOT cancel the in-flight turn — `pipeline.process` has no cancellation hook, so an abandoned stream's turn (and its LLM calls, tool calls, and any sandbox run) keeps running to completion in the background. There is also no per-IP or global concurrency cap on `/api/chat/stream`, so a client that fires many streams (or repeatedly abandons and retries) can accumulate worker threads and API cost with nothing to stop it beyond the existing per-turn ReAct/fix-and-verify step caps. D7 (no max input-message length, CLAUDE.md §7) compounds this — an abandoned stream on an oversized message is not capped any harder than a normal one. Related pre-existing gap surfaced by the same review, not introduced by D14-c: `ConversationStore` has no file lock, so a client retry racing an orphaned same-`conversation_id` stream could clobber that conversation's on-disk state. | Accepted for the POC's local, single-demo-user deployment (both reviewers classed it not-a-blocker at this scale); the streaming feature is otherwise sound (correct SSE framing, boundary validation shared with the non-streaming route, fire-and-forget progress that can never break the turn). Before any external-facing use: add a concurrency limit + request-size cap + a cancellation token or in-flight-per-conversation guard, and consider a lock (or single-writer queue) on `ConversationStore` writes. Revisit alongside D7 and the D8 access-control deferral (CLAUDE.md §7). |
| 2026-07-07 | Real Jira RESOLVED: a direct REST client (`chatbot/tools/jira_real.py`'s `RealJiraSource`, over `httpx`) behind the existing `JiraSource` seam, chosen over standing up a local Jira MCP server (the shape used for GitHub, Decision K.1). | A direct client is far less build/ops overhead for the POC than another locally-run MCP subprocess (no server image to pin/spawn, no second stdio/JSON-RPC integration) and the "one source, two consumers" split (Decision D14) already gives both the board and the agent tool a real backend without one. A local Jira MCP server remains the natural Phase-5 shape if/when Jira write access or richer Jira operations (comments, transitions) are needed — the read-only REST client doesn't extend to those without becoming its own bespoke client library. |
| 2026-07-07 | Real Jira ACCEPTED RESIDUAL RISKS (security-reviewer + python-reviewer), POC-scoped, not fixed: (1) the board→chat "Discuss in chat" handoff (`frontend/src/App.tsx`) interpolates a real Jira issue's `title`/`url` directly into the deep agent's user-input channel — a live Jira project under this feature is an indirect prompt-injection surface (a maliciously-titled ticket could carry instructions the agent treats as user intent). Mitigated, not closed: the human reads/edits the prefill before sending, and Decision K's plan-approval gate still requires human sign-off before any write executes; no fencing/sanitization of interpolated Jira content exists yet. (2) the agent's `jira_search_issues` tool (both stub and real-source paths) is NOT project-scoped in code — `RealJiraSource` takes a `project_key` for the BOARD query, but `search_issues(jql)` accepts and runs the model's own JQL verbatim, bounded only by whatever the configured API token's own Atlassian permissions allow, not by `jira_project_key`. | Both are inherent to the current shape (thin reference handoff + REST client with model-supplied JQL) rather than implementation bugs — recorded here per the review policy of not silently absorbing accepted risk. Before any less-trusted deployment: fence/sanitize interpolated external content before it reaches the user-input channel (ticket also relevant to the pre-existing D14 handoff design), and either constrain `search_issues`'s JQL server-side or scope the configured Jira API token tightly in Atlassian (recommended now, doesn't require a code change). |
| 2026-07-07 | Real Jira DEFERRED fast-follow (both reviewers flagged, non-blocking): `RealJiraSource` (chatbot/tools/jira_real.py) is a nominal subclass of the canned `JiraSource` purely to share its dataclass/type identity, not because a REST client "is-a" canned data holder — an awkward inheritance shape. Extract a `JiraSourceProtocol` (structural typing) that both `JiraSource` and `RealJiraSource` satisfy, matching the codebase's existing convention of Protocol-based tool families (`chatbot/tools/interface.py`'s `Tool`/`ExternalDataTool`/`ExecutionTool`/`ActionTool`). | Not built now — non-blocking per both reviews, and `build_jira_source`'s callers only depend on the two methods (`search_issues`/`board_issues`) + `live`, so the nominal subclassing costs nothing functionally today. Revisit alongside any further JiraSource-shaped work (e.g. a future local Jira MCP, per the entry above) or the Phase 5 MCP-client-genericization scope item (CLAUDE.md §7 D13, PHASE_PLAN.md 2026-07-06 entry). |
| 2026-07-13 | Phase 5 scope item RAISED by the human and CONFIRMED BROKEN by testing: the deep-agent plan-approval moment needs a real multi-turn PLAN-REFINEMENT DIALOGUE — exactly like plan-mode conversation with Claude Code: the proposed plan persists across turns, user and agent go back and forth refining it over multiple turns, and only an explicit final go-ahead triggers execution — not today's one-shot "turn 1 proposes, turn 2 (any message) executes" shape. Verified current gap: `chatbot/strategies/deep_agent/strategy.py`'s `_resume()` (~line 240) treats ANY turn-2 continuation message as unconditional approval — the message TEXT is never read or parsed, whether it says "approve", "change step 3", or "do it in Rust instead"; `chatbot/web/chat.py`'s docstring (~line 12) states the contract explicitly ("approval is implicit... any next message on a paused conversation resumes and approves the plan"); `frontend/src/chat/PlanCard.tsx` (~line 4) is approval-only ("Modify/cancel is Phase 5"), its button sending the literal "Approve and proceed." (`frontend/src/chat/ChatTab.tsx:156`). FOOTGUN this produces: a user who types an EDIT request into the free-text chat box while a plan is pending, instead of clicking Approve, has that message silently treated as approval — the UNCHANGED plan executes, including any gated GitHub writes. Groundwork already in the schema/code that Phase 5 should reuse, not re-derive: `PlanRevision` and the plan record's `revisions`/`version`/`approved_version` fields already exist and are used by `strategy.py`, but nothing populates a USER-DRIVEN revision today (revisions are currently only an audit artifact of the approve action); the plan_hash re-hash, proposed→approved status transition, and AWAITING_INPUT pause machinery all already exist and are the natural mechanism to re-pause after a refinement. Phase 5 must (design left open, not prescribed here): parse turn-2 intent at the approval seam as approve / refine / cancel instead of "any message == approve"; on refine, feed the request back to the lead to produce a REVISED plan (new `plan_hash`, recorded as a new `PlanRevision`/version), persist it as a fresh `proposed` plan, and pause again at AWAITING_INPUT for re-approval — a real iterative loop (any number of refinement rounds), not a one-shot edit; on cancel, discard the pending plan and return to IDLE with no writes; `PlanCard` needs an edit/refine affordance, and the "any free-text message during a pause silently approves" behaviour must be closed — `chat.py`'s "approval is implicit" contract has to change accordingly. Decision K's integrity guarantee is preserved throughout: only a hash-verified, human-approved plan opens the write gate — every revised plan is re-approved, never auto-run. Elevates the "plan negotiation" bullet in the Phase 5 section above from background PRD scope to a required, human-confirmed item, and cross-references Decision K.1's "turn-2 continuation = treated as plan approval (modify/cancel deferred to Phase 5)" (CLAUDE.md §6 K.1), which gets a matching dated revision note. | The one-shot approval shape was a deliberate, explicit Phase-4 scope cut (Decision K.1), not an oversight — but human testing on 2026-07-13 confirmed the absence isn't just an unbuilt nicety, it's a live silent-execution safety gap (an edit typed at the wrong moment executes the wrong, unreviewed plan). Raises this from a passive "modify/cancel deferred to Phase 5" note to a scoped, required Phase 5 requirement with a concrete footgun to close and a named target UX (plan-mode-style iterative dialogue, not a single edit action). CLAUDE.md §6 K.1. |
| 2026-07-20 | D15 RESOLVED: the multi-turn plan-refinement dialogue was pulled forward from Phase 5 into Phase 4 (human request: "fix the plan-approval bug in this phase and remove it from phase 5") and built. `chatbot/strategies/base.py` gains `ApprovalIntent` (APPROVE/SUGGEST_CHANGES/ASK/CANCEL) threaded `pipeline.process(approval_intent=)` → `StrategyContext` → `DeepAgentStrategy._resume` — a structured signal from an explicit UI action, not an LLM classifier and not inferred from message text (human design decision). Only `APPROVE` reaches `open_write_gate()`; a missing/unknown intent defaults to `SUGGEST_CHANGES` (never `APPROVE`), via an exhaustive dispatch ending in `assert_never` — fail-safe, never fall-through. `_resume` branches into `_cancel`/`_discuss`/`_revise`/`_revision_failed`/`_approve_and_execute`; each re-pause or halt path records its trace `Plan` block and the cross-ref audit. LEAN MODEL (explicit decision, ACCEPTED RESIDUAL RISK): a proposed/refined plan stores NO content hash (`plan_hash==""` until approval) — the hash is computed ONCE, at approval, as the fingerprint of exactly what executes. Consequence: the old between-turns re-hash-and-compare tamper check described in the 2026-07-13 entry above is INTENTIONALLY DROPPED. Accepted for the POC because WS1 is its own local single-user writer between propose and approve (no other process can touch the plan file in between); a real deployment with any other writer to the plans directory would need the hash-per-revision check back. New `DeepAgentPhase.CANCELLED` (state.py, projects to IDLE) and a `"cancelled"` `PlanStatus` (plan_store.py) — both additive, no TRACE_SCHEMA.md shape change (the `"cancelled"` status/phase strings and a `"revised"` `PlanRevision.origin` already fit the frozen shape's open string fields). Web: `ChatRequest.intent: ApprovalIntent | None` (422 on a garbage value), `PlanView.version`; `PlanCard.tsx` gained four affordances (Approve & run / Suggest changes / Ask a question / Cancel); a free-text message during a pause now defaults to refine, closing the 2026-07-13 footgun at the UI too. Reviewed by python-reviewer (HIGH — fail-safe `assert_never` — fixed; MED/LOW fixed), ws1-invariants (7/7 PASS), trace-builder (gaps closed), security-reviewer (clean, new 422 test added). Live-verified against the real opus model: propose → suggest_changes → ask → no-intent (refused) → approve (only path that opened the gate). | Closes the live safety gap found by human testing 2026-07-13 (an edit typed at the wrong moment silently executing the unreviewed plan) inside the same phase it was found, rather than carrying it into Phase 5; the lean hash-at-approval model is a deliberate scope simplification traded against the now-closed footgun, not an oversight. CLAUDE.md §6 K.1. |
| 2026-07-20 | Phase-close reviews recorded two NEW accepted POC-scope LOW findings (security-reviewer), neither fixed: (1) MCP subprocess stderr is folded into the tool_call error/blob WITHOUT redaction — only the pipeline's top-level handler scrubs `sk-ant`-shaped keys, so a GitHub PAT echoed on MCP stderr could theoretically land in a trace (low likelihood, no code backstop); (2) `dict(os.environ)` is passed wholesale to the docker-run subprocess (informational; consistent with the already-waived secret-management residual, block 4b's decision log entry above). | Recorded per the review policy of not silently absorbing accepted risk (same pattern as the flagship-groundwork and D14-c residual risks above). Revisit alongside the existing secret-management waiver if WS1 ever runs against a real/sensitive GitHub org. |
| 2026-07-20 | TRACE_SCHEMA.md PROSE gap (4th, alongside the three flagged 2026-07-05): `DeepAgentPhase`'s `"cancelled"` value (added by D15) is a new phase string the frozen doc's phase→state worked example doesn't enumerate. Left UNFIXED pending human sign-off, per the same prose-only-frozen-file pattern as Decision H and the 2026-07-05 gaps — NOT a schema shape change (the phase field is already an open string, no new key/structure). | Flagged rather than silently left for a future session to rediscover, matching the existing three-gap pattern. |
| 2026-07-20 | Phase 4 CLOSED, human-confirmed. Final state: all blocks + flagship (groundwork, gating e2e D12, D14 web UI, showcase prep) + the showcase run itself + Decision D15 (plan-refinement dialogue, pulled forward from Phase 5) + full D4 invariant sweep + security-reviewer all done and reviewed. 513 unit + 5 integration + 4 e2e tests (522 total; 516 offline) + 8 frontend Vitest, ~95% coverage, ruff + mypy --strict clean. A new Phase 5 item surfaced during the showcase demo: the GitHub read tool returns file metadata, not file text content (Phase 5 section above). | Marks the transition point to Phase 5 — deep agent depth. CLAUDE.md §1/§2. |

---

## Session log

> One entry per session. Running history.

| Date | Phase | What was done | What's next |
|------|-------|---------------|-------------|
| 2026-06-22 | 0 | Froze TRACE_SCHEMA.md; built scaffold (Strategy/Tool protocols, empty registries, config, directory layout) | Phase 1: the spine |
| 2026-06-23 | 0→1 | Phase 0 committed (branch phase-0). Phase 0 confirmed complete; oriented for Phase 1 (read PRD §3,§6,§7,§8,§14,§15 + ARCHITECTURE). Created phase-1 branch. No spine code yet. | Build the spine on go-ahead |
| 2026-06-23 | 1 | Built the tracing layer (TDD): hashing, schema (mirrors frozen TRACE_SCHEMA), TraceBuilder, write-once TraceStore. 36 tests, 100% cov on tracing, mypy strict + ruff clean. Committed to phase-1; added docs/TRACING.md. | Build rest of spine |
| 2026-06-23 | 1 | Built the rest of the spine (TDD): state, conversation + store, conversation agent, router (stub → "fast"), dispatcher, pipeline (owns trace, written on every path), input validation, fast strategy (echo placeholder), build_pipeline factory. Decision: strategy named "fast" (not "echo"). 87 tests total, 100% cov on chatbot/, mypy strict + ruff clean. | Human verifies spine end to end → confirm Phase 1 complete → Phase 2 |
| 2026-06-23 | 1 | Added demos/run_spine.py + demos/README.md (renamed from scripts/) and docs/phase/{phase1,trace-explained}.md. Human verified the spine and CONFIRMED Phase 1 COMPLETE. Did not start Phase 2. | Phase 2 (fast path) on go-ahead |
| 2026-06-23 | 1 | Ran 3 parallel review subagents (ws1-invariants, python-reviewer, trace-builder) on the spine before Phase 2. All 9 invariants HOLD. Fixed: B1 path-traversal in stores (validate_identifier), B2 dead blobs_dir override removed, guarded trace finalise/write (no crash on IO failure), moved cost default so strategies can override, preserve user message on strategy error, blobs property returns a copy, register() rejects duplicate names, removed unused registry singletons. 92 tests, 100% cov, mypy strict + ruff clean. Deferred (noted): StrategyResult.next_state (Ph3/4), atomic write/TOCTOU (POC single-threaded), mutable-dict immutability, LLM-call convenience+ref auto-assign (early Ph2), access_mode/network/cross-ref enforcement (Ph3/4, some touch FROZEN schema → need decision). | Phase 2 (fast path) on go-ahead |
| 2026-06-23 | 1→2 | Resolved the Phase-2 gating decisions (did NOT start Phase 2). D1 implemented: `StrategyResult.next_state` (defaulted IDLE), pipeline honours it. D3 implemented via trace-builder subagent: `TraceBuilder.record_llm_call_with_blob(...)` with auto `llm-N` refs. D2 accepted as-is. D4 deferred to Phase 4. Added CLAUDE.md §6 "Resolved decisions" + §7 "Come back to" ledgers. 99 tests, 100% cov. | Phase 2 (fast path) on go-ahead |
| 2026-06-24 | 2 (2a) | Built milestone 2a: ModelResolver (3-level), Pricing (versioned config/pricing.yaml), AnthropicLLMClient (raw SDK, only touch point), real FastStrategy (one LLM call, records llm_call + cost, no skills yet), route validation (attachment+fast halts), shared summarise() helper, StrategyContext.trace (B1), pipeline wires fast-path deps + route checkpoint + _safe_error secret redaction, add_blob name guard. tests/helpers.py with FakeLLMClient (offline). Demos: chat.py (interactive REPL, multi-turn), show_traces.py (per-turn audit viewer). 4 subagent reviews (python-reviewer, trace-builder, security-reviewer, mle-reviewer); fixes applied: DRY summarise, `if system is not None`, YAML isinstance fail-fast guards, _safe_error redaction, client redacting __repr__, add_blob name guard, price-by-resolver-id fix. Decisions resolved: A (local skill store for POC), B1, C (thinking off), D (stub router for Ph2), cost-pricing-source. 118 tests, 98% cov, ruff + mypy --strict clean. | Milestone 2b: skills (3 tiers + composer + local store) |
| 2026-06-24 | 2 (2b plan) | Planning and doc-reconciliation session before coding 2b. Doc reconciliation applied: PRD §11.2/§11.3 + ARCHITECTURE §10 updated Bitbucket→LOCAL (decision A); TRACE_SCHEMA.md prose corrected "team"→"user" (prose-only, freeze intact, human-authorised — decision H). Planner-agent review of 2b plan: verdict "fits with adjustments", no structural issues. Confirmed trace layer is already built for skills (SkillRef, SkillsResolved, set_skills_resolved, finalise wiring) — 2b populates it, invents nothing (decision G). Resolved: user skills are user-scoped / cross-conversation, not session-scoped (decision E). 2b split into Stage 1 (dev-controlled strategy+org tiers, full three-tier composition from day one via LocalSkillStore empty-user-tuple) and Stage 2 (user-skill ingestion write-path helper, additive — decision F). Two skill fragments created: fast/skills/direct-answer.md (strategy tier, v1.0.0) and chatbot/skills/org/communication-standard.md (org tier, v1.0.0). | 2b Stage 1 build (fragment loader → composer → registry → store interface → wire FastStrategy → flip canaries) |
| 2026-06-24 | 2 (2b Stage 1) | Built milestone 2b Stage 1 (TDD, RED→GREEN throughout): fragment.py (SkillFragment frozen dataclass, .md frontmatter loader, load_fragments sorted + empty-on-absent), composer.py (fixed-order strategy→org→user compose, blank-line separator, name-collision conflict detection — higher tier wins — dropped fragment excluded from composed prompt and tier SkillRef list, recorded in conflicts_detected), store_interface.py (SkillStore Protocol + LocalSkillStore reading <root>/<user_id>/*.md, empty tuple for unknown user, user_id path-escape → no-skills), registry.py (three-tier assembly, with_defaults() package-relative paths). Wired into FastStrategy: SkillRegistry injected, system prompt composed from strategy+org tiers, system_prompt_hash assigned directly from resolved_system_prompt_hash (equal by construction). build_pipeline updated (injectable skill_registry, user_skills_dir in PipelineSettings). config/settings.py: user_skills_dir field added. tests/helpers.py: build_skill_registry() and updated build_fast_strategy(). Canary tests flipped (test_fast.py, e2e spine). Fixed pre-existing demos/chat.py encodings= → encoding= TypeError. Verification: 139 tests, 98% coverage, ruff clean, mypy strict clean. Reviews: ws1-invariants PASS on all invariants; python-reviewer "good for POC" — MEDIUM path-escape finding fixed + covered by new test. | 2b Stage 2 (user-skill ingestion write-path helper) — human-gated |
| 2026-06-24 | 2 (2b Stage 2) | Built milestone 2b Stage 2 (additive write path, zero read-path change): ingest.py (add_user_skill: validates source parses as a skill, guards user_id containment, writes <store_root>/<user_id>/<name>.md — re-adding updates in place); store_interface.py: extracted user_skill_dir() containment helper shared by read store (empty tuple) and ingest (raises); fixed empty-user_id bug (was resolving to store root, now raises). demos/add_user_skill.py CLI (offline, no API key). Verification: 148 tests, 98% coverage, ruff clean, mypy strict clean; offline end-to-end demonstrated. Reviews: ws1-invariants PASS (write path isolated from pipeline, no trace contact); python-reviewer — empty-user_id bug fixed and covered by new tests on both sides. Milestone 2b COMPLETE. Phase 2 awaits human confirmation. | Await human confirmation to close Phase 2 |
| 2026-06-25 | 2 (post-2b) | Small follow-on after milestone 2b: demos/chat.py gained /skills (view skills by tier — prompts strategy/org/user, lists name+version, allows viewing a skill body; empty tier prints "No skills.") and /add-skill (prompts for a .md path, ingests via add_user_skill; offline, no LLM). SkillRegistry refactored: added three public per-tier accessors — strategy_skills(strategy), org_skills(), user_skills(user_id) — and resolve() now composes from them (DRY; behaviour unchanged). Verification: 149 tests, 98% coverage, ruff clean, mypy strict clean. Phase 2 status and milestone 2b completeness unchanged. | Await human confirmation to close Phase 2 |
| 2026-06-25 | 2 (post-2b) | Additive follow-on: remove_user_skill(*, name, user_id, store_root) -> bool added to chatbot/skills/ingest.py — mirrors add_user_skill, uses the shared user_skill_dir() containment guard (raises ValueError on empty or escaping user_id), deletes <store_root>/<user_id>/<name>.md, returns True if removed / False if absent. Write-path only; zero read-path change (the read path simply stops seeing the deleted fragment on the next request). demos/chat.py gained /remove-skill (alias /removeskill): lists the current user's skills numbered, removes the chosen one; offline, no LLM. 5 new unit tests in tests/unit/skills/test_ingest.py (removes existing → True + file gone; absent → False + unrelated skill untouched; end-to-end read path stops composing it; rejects escaping user_id; rejects empty user_id); ingest.py is 100% covered. Verification: 154 tests (was 149), 98% coverage, ruff clean, mypy strict clean. Phase 2 status unchanged; milestone 2b completeness unchanged; still awaiting human confirmation to close Phase 2. | Await human confirmation to close Phase 2 |
| 2026-06-25 | 2 (2b rebuild + hardening) | Milestone 2b was rebuilt on this workstation to match the spec docs; ran python-reviewer + ws1-invariants; ws1-invariants all PASS; python-reviewer caught a CRITICAL path-traversal via skill `name` (frontmatter for add, caller arg for remove) — FIXED with is_valid_skill_name() validation at the parse boundary in fragment.py plus a remove-path guard in ingest.py, locked by 4 new tests (name-traversal on fragment + ingest add + ingest remove, and an intra-tier collision test on composer). Also fixed HIGHs: empty composition now sends system=None not ""; demo shares one SkillRegistry with the pipeline; frontmatter regex admits an empty block. Validated live with one real Anthropic call: a user skill composed into the system prompt, trace skills_resolved populated across all three tiers, system_prompt_hash == resolved_system_prompt_hash, actions_taken == []. 157 tests, 98% cov, ruff + mypy --strict clean. | Await human confirmation to close Phase 2 |
| 2026-06-28 | 3 (3a–3g complete) | Built all of Phase 3: 3a add_cost accumulator (D6, 9 tests); 3b complete_with_tools + LLMToolResult + ToolUseBlock SDK normalisation (6 tests); 3c JiraSearchIssuesStub + SkillTool + TraceBuilder write-guard access_mode=="write" raises (14 tests, D4 partial); 3d ReactStrategy + ReAct loop (reason→act→observe, hard step cap, multi-tool batching, error capture, skill tool on-demand D10, cost via add_cost D6, 14 tests); 3e RouteClassifier — cheap Haiku rubric, defensive JSON parsing, zero-confidence sentinel on malformed output, token cost threading for D6 (15 tests); 3f router rewrite + pipeline wiring — RouteDecision gains route_label + classifier fields, deterministic attachment pre-check, clarification path, deep recorded but not dispatched, classifier cost accumulated before early returns (9 router tests + 4 pipeline tests); 3g doc reconciliation (this entry). Reviews: python-reviewer APPROVE-WITH-FIXES (all applied), ws1-invariants invariant-clean 0 findings. 233 tests, 98% cov, ruff + mypy --strict clean. | Await human confirmation to close Phase 3 |
| 2026-06-29 | 3->4 | Human confirmed Phase 3 complete (router classifier + react, 3a–3g, 233 tests, H3/H4 frozen-doc reconciliation done). Phase 3 CLOSED. Beginning Phase 4 (deep agent core) planning. | Phase 4 planning |
| 2026-06-29 | 4 (design) | Locked all Phase 4 design decisions — no code written. MCP choices finalised (GitHub read+write + Jira read; Confluence dropped). Docker confirmed as sandbox runtime. Specialist shape: tool-capable mini-agents reusing react/loop.py (P4-A). AgentInvocation.llm_call_refs plural amendment (P4-B, frozen schema, human sign-off). Lead/specialist model split + opus-4-8 pricing placeholder (P4-C). Flagship journey updated: deep agent understands a repo + builds a UI, opening real GitHub PR/issue (P4-D + K). Gated external write path unlocked for deep agent under approved plan; read-only invariant retained for fast/react (Decision K). D12 deferred (write target for e2e). CLAUDE.md §4/§5/§6/§7 + PHASE_PLAN.md updated. | Start Phase 4 build at block 4a (schema amendment + ActionTaken record) |
| 2026-06-29 | 4 (4a) | Block 4a built under TDD (schema + trace foundations): llm_call_refs plural (P4-B), AccessMode.WRITE, write-gate flip forbid→gate, ActionTaken + record_action + tool_call_ref field added (per trace-builder pre-freeze recommendation), exec-event invariant-4 guards (access_mode=="execute", network=="none"), builder-owned next_tool_ref()/next_exec_ref() counters, non-raising validate_cross_refs(). 259 tests green, ruff + mypy strict clean. Reviewed by python-reviewer + ws1-invariants + trace-builder (all approve). TRACE_SCHEMA.md frozen amendment applied atomically. | Block 4-seam: deep dispatch + state skeleton + pending_plan_id channel + stub lead |
| 2026-06-30 | 4 (4-seam) | Block 4-seam built under TDD (deep dispatch + state skeleton): PlanStore + StoredPlan (flat-JSON per-plan files, validate_identifier guard, minimal status/identity fields — steps/revisions deferred to 4e); DeepAgentStrategy stub (turn 1 proposes fake plan, persists, pauses at AWAITING_INPUT + pending_plan_id; turn 2 treated as approval per Decision K.1, marks approved, IDLE, clears pending_plan_id; missing-plan-on-resume → graceful IDLE); StrategyContext.pending_plan_id + StrategyResult.pending_plan_id (both defaulted — fast/react unaffected); conversation_agent.record_response threads pending_plan_id (set on pause, cleared on IDLE); to_idle now also clears pending_plan_id (error-recovery symmetry — HIGH review finding fixed); router dispatches "deep" route to deep_agent strategy (old "recorded but not dispatched" behaviour removed); pipeline removes deep-stub, threads pending_plan_id in/out of record_response, wires PlanStore(settings.plans_dir); PipelineSettings Protocol gained plans_dir. Stub makes NO LLM calls and never opens the write gate: llm_calls==[] and actions_taken==[] for all deep requests at this block. All 6 ws1-invariants PASS. 274 tests green, ruff + mypy strict clean. Reviewed by python-reviewer + ws1-invariants (all approve). No TRACE_SCHEMA.md change. | Block 4-loop: React loop refactor for reuse (builder-owned tool refs, LoopResult, step_id, ExecutionTool branch) |
| 2026-06-30 | 4 (4-loop) | Block 4-loop built under TDD (React loop refactor for deep-agent specialist reuse): LoopResult frozen dataclass returned by run_react_loop (was str) — carries text, outcome Literal, llm_call_refs/tool_call_refs/execution_event_refs tuples; refs builder-owned via TraceBuilder.next_tool_ref()/next_exec_ref() (globally unique per request, fixes silent collision when specialists share one trace); step_id: int | None threaded into ToolCall + ExecutionEvent (None for react, authorising plan step for specialists); ExecutionTool Protocol branch in _dispatch_tool records ExecutionEvent (not ToolCall), gated by invariant-4 guard; describe_execution(call_raised: bool) encodes PRD §8 ran+failed≠step-failure at Protocol level; describe_execution/describe_access wrapped so a buggy tool never breaks the loop's never-raises contract. ReactStrategy adapted to LoopResult.text; logs warning on non-completed outcome. ExecutionTool Protocol added to chatbot/tools/interface.py. 15 new loop-level contract tests in test_react_loop.py; react's existing 14 tests regression-pass unchanged. 289 tests green, ruff + mypy --strict clean, loop.py 100% coverage. Reviewed by python-reviewer + ws1-invariants (all 6 PASS) + trace-builder (all approve). No TRACE_SCHEMA.md change. | Block 4c: Sandbox + code_generator (Docker, +security-reviewer) |
| 2026-06-30 | 4 (4c) | Block 4c built under TDD (Docker sandbox — sandbox only; code_generator deferred to 4d per Decision K.1): tools/sandbox.py — DockerSandbox implementing ExecutionTool; DockerRunner (docker-py, injectable via SandboxRunner protocol); SandboxResult frozen dataclass; _safe_target filename containment guard; _classify_outcome per PRD §8.2 (ran+failed = step success even on non-zero exit; could-not-run = step failure); _materialise_files + _capture_logs (256KB/2000-line caps); invariant-4 enforced three ways (construction rejects non-"none" network limit, DockerRunner hardcodes network_mode="none", describe_execution hardcodes access_mode="execute", TraceBuilder re-asserts on record); full hardening (--network none, cap_drop ALL, no-new-privileges, mem/cpu/pids limits, per-run timeout, non-root user, disposable TemporaryDirectory, container removed in finally). sandbox/Dockerfile: python:3.12-slim, non-root USER, /workspace; build once as ws1-sandbox:latest. pyproject.toml: integration marker + mypy docker.* override. 22 unit tests (fake runner, offline) + 4 live-Docker integration tests (run/exit-zero, file materialisation, network-none isolation, timeout). 311 tests green, ruff + mypy --strict clean (49 files). Reviewed by python-reviewer (1 HIGH + 4 MED + 2 LOW fixed), security-reviewer (1 HIGH + 1 MED fixed; disk-quota MED POC-scope documented; 2 LOW POC-acceptable), ws1-invariants (5/5 PASS), trace-builder (5/5 PASS). No TRACE_SCHEMA.md change. | Block 4b: GitHub MCP tools (mcp_client.py option-(b) + github_read_tool + github_write_tool recording ActionTaken; +security-reviewer) |
| 2026-07-03 | 4 (4b) | Block 4b built under TDD (GitHub MCP tools + the gated write seam): chatbot/tools/mcp_client.py — WS1's own synchronous stdio/JSON-RPC 2.0 MCP client (Decision K.1 option-b, local subprocess, preserves trace ownership); McpClient (handshake, id-matching, notification-skip cap 100, lazy init, context manager, close() resets handshake for reuse, McpError, server_version) over an injected McpTransport Protocol + StdioTransport (daemon reader thread + queue giving every read a 60s timeout and a 10MB line cap; stderr tailed into errors; teardown terminates then kills a stuck subprocess); extract_text_content() shared helper. chatbot/tools/github_read_tool.py — GitHubReadTool (READ ExternalDataTool, get_file_contents). chatbot/tools/github_write_tool.py — GitHubWriteTool (WRITE ActionTool, create_issue; describe_action builds the linked ActionTaken). chatbot/tools/github_mcp.py — build_github_mcp_client() factory (PAT from GITHUB_PERSONAL_ACCESS_TOKEN env, never argv/logged; spawns docker run of ghcr.io/github/github-mcp-server pinned by image digest). chatbot/tools/interface.py gains the ActionTool Protocol (describe_action), with a documented POC gap: a write tool whose call() raises after the external write already landed is under-reported (ToolCall error, no ActionTaken) — closing it needs idempotency/read-back, deferred. THE WRITE SEAM landed in chatbot/strategies/react/loop.py (shared by react and future deep-agent specialists): _run_tool refuses a WRITE tool when the plan's write gate is closed (no ToolCall, no side effect, no ref); a successful write ToolCall gets a linked ActionTaken via describe_action; a _fallback_action covers a describe_action that raises (stays loud). Two review-driven hardenings: _Dispatched.ref is now str | None (structural "nothing recorded" signal, replacing a bare flag); a new structural guard refuses any tool claiming to be both an ExecutionTool and WRITE-access (closes a gate-bypass shape Decision K didn't anticipate). chatbot/tracing/trace.py — validate_cross_refs() now also checks actions_taken[].tool_call_ref resolves to a recorded ToolCall. 349 unit tests (5 deselected without Docker/PAT) + 5 live integration tests (real read of octocat/Hello-World via the real github-mcp-server — PASSED live), 96% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer (2 HIGH fixed: kill-on-teardown-timeout, read timeout; MEDs/LOWs fixed), security-reviewer (gated-write sound, PAT never on argv/logged/traced, no injection; 2 MED fixed: DoS timeout/caps, image digest pin; 2 POC-scope deferrals recorded above), ws1-invariants (all 13 invariants PASS, Decision K gate PASS, no TRACE_SCHEMA shape change), trace-builder (approve). Block 4b COMPLETE. | Block 4d: tool-capable specialists (agents/base.py on the shared react/loop.py; researcher/writer/reviewer; claude-sonnet-4-6) |
| 2026-07-05 | 4 (4d) | Block 4d built under TDD (tool-capable specialists): chatbot/strategies/deep_agent/agents/base.py — Specialist + SpecialistResult frozen dataclasses; require_read_only() shared guard (rejects any non-READ tool at construction); run_specialist() resolves the model through the agent-override resolver level (P4-C: researcher/writer/reviewer all claude-sonnet-4-6), runs the shared react/loop.py with the specialist's own system prompt + fixed tool set, then records an AgentInvocation built straight from the LoopResult's returned ref tuples — correct-by-construction cross-refs, the lead never hand-assembles them. Outcome mapping: loop "completed" → invocation "success"; non-success outcomes recorded verbatim; a loop-raised failure is recorded as an outcome="error" invocation with empty ref tuples before re-raising. chatbot/strategies/deep_agent/agents/researcher.py — read-scoped, self-serves data via READ tools (P4-A). chatbot/strategies/deep_agent/agents/writer.py — toolless, step_limit=1 single-shot (Decision K.1: code_generator IS the writer's LLM output); extract_files() parses fenced `file=<relative-path>` blocks into {path: contents}, paths returned UNVALIDATED (consumers must reject traversal/absolute paths). chatbot/strategies/deep_agent/agents/reviewer.py — read-scoped, ends with a "VERDICT: approve|revise" line. 15 new unit tests in tests/unit/strategies/test_specialists.py. Also fixed 58 pre-existing mypy 2.1.0 strict errors in 5 untouched test files (typing-only, no behavior change). 364 unit + 5 integration tests green, ruff clean, mypy --strict clean (109 files). Reviewed by python-reviewer (APPROVE, 3 LOW addressed), ws1-invariants (ALL PASS, 7 requested + 6 additional invariants; write gate untouched), trace-builder (APPROVE). No TRACE_SCHEMA.md change. Block 4d COMPLETE. | Block 4e: real lead + validation/plan.py (replaces the stub, opens the write gate post-approval, assembles cross-ref-clean AgentInvocations via run_specialist, calls validate_cross_refs() before finalise, plan-hash/approved-version) |
| 2026-07-05 | 4 (4e) | Block 4e built under TDD (real lead planning + plan validation — replaces the block 4-seam stub): chatbot/strategies/deep_agent/strategy.py full rewrite — turn 1 free-plans with one opus LLM call, parses via the new chatbot/strategies/deep_agent/planning.py (strict untrusted-JSON boundary), validates structure via the new chatbot/validation/plan.py (non-empty, registered agents, unique ids, valid/acyclic deps), persists a StoredPlan with a content plan_hash, presents it, pauses at AWAITING_INPUT; turn 2's continuation IS the approval (Decision K.1) — hash-verified, then `open_write_gate()` is called (the one and only call site in the codebase), steps delegate to the block-4d specialists in topological dependency order via run_specialist with dependency-result threading, a failed required step stops execution honestly, then the lead synthesises the final answer. D10 compliance: a new deep-work.md strategy-tier skill fragment composes onto every lead+specialist prompt (python-reviewer HIGH, fixed). New non-halting cross_refs + action validation checkpoints run on every exit path. plan_store.py extended with steps/plan_hash/version (defaulted, pre-4e files still load); trace.py gains a read-only actions_taken property; pipeline.py wires the real lead; config/settings.py ignores unknown .env keys (a github_pat entry was crashing startup and leaking its value into the error). 396 unit+e2e (393 unit + 3 e2e) + 5 integration tests green — verified via `pytest --collect-only`, not a raw grep count — ruff clean, mypy --strict clean (114 files). LIVE-VALIDATED twice against the real Anthropic API (opus plan with a dependency + optional step; approval opened the gate; specialists ran on sonnet incl. an on-demand skill pull; synthesis on opus; actions_taken == [] throughout; ~$0.09-0.13/run). Reviewed by python-reviewer (1 HIGH fixed, 1 MED + 2 LOW fixed), ws1-invariants (ALL PASS, no findings), trace-builder (no HIGH/CRITICAL, 1 MED + 1 LOW fixed; 3 pre-existing frozen-doc prose gaps flagged for later human-authorised reconciliation — see decision log). No TRACE_SCHEMA.md change. D12 (flagship write target) RESOLVED — see decision log. Block 4e COMPLETE. | Block flagship: GitHub branch/push/PR write tools + sandbox wiring on a lead/specialist step + the gating e2e journey (read repo → generate → sandbox-check → open PR) + a showcase D14 UI-slice run + full D4 invariant sweep; human confirms before phase close |
| 2026-07-05 | 4 (flagship groundwork) | Built the flagship-groundwork sub-block — the two code guards + the three GitHub write tools + live pipeline wiring the flagship e2e will use (NOT the whole flagship block: the gating e2e, the D14 web UI, the showcase run, and the D4 invariant sweep all still remain, per the revised sequencing above). chatbot/validation/paths.py (new): check_relative_path — a strict textual repo-relative path guard (rejects empty/overlong/absolute/drive/UNC/home/backslash paths, "."/".."/empty segments, and the full Unicode Cc/Cf control+format character space) — the matching guard for the writer's extract_files() "paths returned UNVALIDATED" contract. chatbot/validation/plan.py: new lead_steps_review_gated structural check — any `lead` (action) step must depend, directly or transitively, on a REQUIRED `reviewer` step. chatbot/tools/github_write_tool.py: three new gated WRITE ActionTools completing the D12 journey — GitHubCreateBranchTool, GitHubPushFilesTool, GitHubCreatePullRequestTool; push_files routes paths through check_relative_path before any MCP call and refuses in code a push to a protected branch (main/master). chatbot/core/live_tools.py (new) + chatbot/core/pipeline.py: build_pipeline(live_external_tools=True) flagship switch — spawns the real GitHub MCP client, registers the read tool, hands the lead the sandbox + gated writes; off by default, units/CLI stay offline. 455 unit+e2e (452 unit + 3 e2e) + 5 integration tests green, 95% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer, ws1-invariants (19/19 PASS), trace-builder, security-reviewer — all HIGH/MED fixed except two accepted POC-scope residual risks (plan-hash/review-gate check shape not content; review-gate is ordering not a verdict gate — see decision log). No TRACE_SCHEMA.md change. | Block flagship (remaining): the gating CLI e2e (read repo → generate → sandbox-check → real PR on a new branch of this repo, D12); then the D14 web UI (chat tab + Jira board tab, built by the main session under normal TDD); then the showcase run (deep agent implements a small Jira-board ticket end to end); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-06 | 4 (flagship gating e2e) | Three live runs against the gating e2e surfaced a design revision, approved by the human as a structural fix (K.1 revision, decision log): the writer specialist becomes execute-scoped and self-verifying (`require_execute_only` + a real react loop holding the Docker sandbox, step_limit 10, was 1); the lead's `action_tools` narrow to the three gated GitHub write tools only — execute and write now live in different agents. Root causes fixed across the three runs: (1) the planner had assigned the sandbox-run step to the then-toolless writer, reviewer failed the unverified script → the structural fix above; (2) the reviewer invented an extra requirement not in the task → reviewer rubric pinned to stated criteria only; (3) the e2e request's premise was stale (target repo lacked the expected file on its default branch) → request corrected. All three were the honesty cascade working as designed (reviewer blocks → lead refuses → zero writes). tests/e2e/test_flagship_journey.py (new, live, pytest -m integration, auto-skipped without Docker + a GitHub PAT) PASSED twice — turn 1 plans + pauses, turn 2 approves + executes a full create_branch → push_files → create_pull_request chain against a NEW branch of this repo (D12); opened real PRs (#1, then #3 on branch flagship/e2e-5c45a82f) against talha-zshan/WS1_POC; a human merging that PR is D12's second gate. demos/run_flagship.py (new): interactive CLI driver, same journey with a human y/N approval prompt standing in for the future D14 plan card. 460 unit+e2e (offline) + 5 integration tests + the live flagship e2e green, 95% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer (APPROVE, its MEDIUM + LOW fixed), ws1-invariants (13/13 PASS), security-reviewer (clean); trace-builder skipped (no tracing-code changes). No TRACE_SCHEMA.md change. | Block flagship (remaining): the D14 web UI (chat tab + Jira board tab), built by the main session under normal TDD; then the showcase run (deep agent implements a small Jira-board ticket end to end); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-06 | 4 (D14-a) | Built block D14-a — the read-only Jira board tab, the first sub-block of the D14 web UI, by the MAIN SESSION under normal TDD (not the deep agent). chatbot/tools/jira_source.py (new): JiraSource + JiraIssue, the single canned Jira data source behind Decision D14's "one source, two consumers" (agent's JiraSearchIssuesStub read tool + the web board endpoint). chatbot/tools/jira_stub.py: now reads from an injected JiraSource (default DEFAULT_JIRA_SOURCE) instead of an inline tuple — public interface/behaviour unchanged. chatbot/web/ (new): app.py (create_app FastAPI factory, CORS for Vite dev, serves built frontend/dist at / when present) + jira_board.py (GET /api/jira/board, fixed-order status columns, plain adapter — no LLM/routing/trace). frontend/ (new): React + TypeScript + Vite + Tailwind app — tab shell (Chat placeholder | Jira Board), BoardTab/BoardColumn/IssueCard, Vitest tests. demos/serve.py (new): uvicorn launcher. fastapi + uvicorn[standard] added to pyproject.toml. The canned Jira set grew from 2 to 5 issues (board-first extraction, spans multiple columns) — an expected side effect on the react path's jira_search_issues records_accessed (2→5), recorded in the decision log. 477 unit+integration+e2e tests green (468 unit + 5 integration + 4 e2e), ruff + mypy --strict clean, endpoint verified live. Reviewed by python-reviewer (Approve, no CRITICAL/HIGH). No TRACE_SCHEMA.md change. | Block flagship (remaining): D14-b (chat tab + plan-card/approve), then D14-c (live progress SSE + ticket handoff); then the showcase run (deep agent implements a small Jira-board ticket end to end); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-06 | 4 (D14-b) | Built block D14-b — the chat tab + plan-card/approve, the second sub-block of the D14 web UI, by the MAIN SESSION under normal TDD (not the deep agent). chatbot/web/chat.py (new): ChatService.send() drives pipeline.process(...) then RELOADS the conversation from the store (PipelineResult carries only response + trace_id, not state/pending_plan_id); when the deep agent paused (AWAITING_INPUT + a pending plan) it loads the StoredPlan and projects it into a PlanView/PlanStepView DTO the UI renders with an Approve button — a pure READ of conversation + plan state (never calls `.save()` on either store, never opens the write gate); approval is implicit (any next message on a paused conversation resumes and IS the approval, per Decision K.1). `POST /api/chat` registered via build_router(service); pydantic ChatRequest/ChatResponse. chatbot/web/app.py: create_app gains an optional chat_service param and registers the chat router under /api; the module-level `app = create_app()` was REMOVED so create_app stays a pure, settings-free, offline factory. chatbot/web/server.py (new): the production uvicorn entrypoint (`chatbot.web.server:app`) — imports settings, builds the real pipeline via build_pipeline, constructs ChatService over the settings-configured stores with a fixed demo Principal. demos/serve.py retargeted to chatbot.web.server:app. frontend/src/chat/ (new): ChatTab, Message, PlanCard (renders StoredPlan steps + Approve button; modify/cancel deferred to Phase 5), Vitest-covered. Two review-driven hardenings (both python-reviewer MEDIUM, fixed): a 128-char cap on ChatRequest.conversation_id returning 422 (an unbounded id becomes a filename in both stores); `_safe_get_conversation`/`_safe_get_plan` degrade a corrupt post-turn store/plan read to a 200 with no plan card instead of a 500. tests/unit/web/test_chat.py (7, new, fully offline via FakeLLMClient) + 3 frontend Vitest chat tests. 484 unit+integration+e2e tests green (475 unit + 5 integration + 4 e2e; 478 offline), ruff + mypy --strict clean. Reviewed by python-reviewer (Warning-level approve, both MEDIUM + both LOW fixed) and ws1-invariants (all PASS — see the decision log entry above on the plan-store read-only-projection distinction). No TRACE_SCHEMA.md change. | Block flagship (remaining): D14-c (live progress SSE + the "discuss in chat" thin-reference ticket handoff), built by the main session under normal TDD; then the showcase run (deep agent implements a small Jira-board ticket end to end); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-06 | 4 (D14-c) | Built block D14-c — live progress via SSE + the "discuss in chat" thin-reference ticket handoff, the third and final sub-block of the D14 web UI, by the MAIN SESSION under normal TDD (not the deep agent). chatbot/strategies/base.py gains ProgressEvent + PROGRESS_* constants + ProgressSink + emit_progress (the single fire-and-forget choke point — a raising/slow callback never breaks or blocks the run); StrategyContext.on_progress defaulted None so CLI/tests/existing strategies stay unchanged. pipeline.process threads on_progress through. The deep agent (strategy.py) emits at its existing trace-record seams (plan_proposed, plan_approved, step_started/step_finished, synthesising, done) — the on_progress retrofit really was one line per record point, as anticipated when D14 was designed. EXTENDED beyond the original design (human-agreed this session): the react loop now also emits thinking (per iteration) + tool_call (per tool) events, and fast emits one thinking event, so no strategy path leaves the UI blank; deep specialists deliberately don't pass on_progress into their own sub-loops (no double-emission against the lead's own step events). chatbot/web/progress.py (new): event_to_dict + sse_frame. chatbot/web/chat.py: ChatService.stream() runs the turn in a daemon worker thread, drains its on_progress queue into SSE progress frames plus a final result frame; new route POST /api/chat/stream shares the existing conversation-id boundary validation. Frontend: api.ts streamChat, frontend/src/chat/ProgressStream.tsx (new, friendly milestone labels), ChatTab now streams; the board→chat "Discuss in chat" thin-reference handoff (issue key/title/url, not an attachment or the full ticket body, per Decision D14) also landed, with both tabs kept mounted. Tests: 3 new in test_deep_agent.py, 1 new in test_react.py, 3 new in test_chat.py (fast/deep stream + unsafe-id-on-stream), 8 frontend Vitest total; also backfilled tests_registry.md's pre-existing gap for test_writer_step_self_verifies_in_the_sandbox (K.1 revision, never catalogued until now). 491 unit+integration+e2e tests green (482 unit + 5 integration + 4 e2e; 486 unit+e2e, 485 offline) + 8 frontend Vitest, 95% coverage, ruff + mypy --strict clean. Reviewed by python-reviewer (Approve, no CRITICAL/HIGH), ws1-invariants (all PASS, no TRACE_SCHEMA change), security-reviewer (no CRITICAL/HIGH; one accepted POC-scope residual risk on the SSE worker-thread path — no cancellation on client disconnect, no concurrency cap — recorded in the decision log above). Live-verified: a fast turn streamed a thinking frame then a result frame with a real Anthropic API response. No TRACE_SCHEMA.md change. Block D14-c COMPLETE — the whole D14 web UI (D14-a/b/c) is now done. | Block flagship (remaining): the showcase run — the deep agent implements a small Jira-board ticket end to end (thin-reference handoff → plan → human approves on the plan card → execute → PR); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-07 | 4 (showcase prep) | Three small commits getting the showcase run itself ready, by the MAIN SESSION under normal TDD (not the deep agent). (1) a0f5279 — a `live_external_tools: bool = False` setting (config/settings.py) that `web/server.py`'s `build_web_app` passes through to `build_pipeline`, so a human can drive the flagship journey through the web UI (pick a Jira ticket → plan → approve on the plan card → execute → real PR), not just the CLI driver; off by default keeps the default server/units/CLI offline. `chatbot/tools/github_mcp.py` gains the shared `load_pat_from_dotenv` (PAT from `.env` into `os.environ`, never printed). Canned Jira tickets reframed to WS1's own backlog (FOO-101..105, FOO-101 the showcase target). Reviewed by python-reviewer (approve) and ws1-invariants (all PASS — offline-by-default airtight, single `open_write_gate()` call site unchanged, no TRACE_SCHEMA change). (2) 5f8254e — a real Jira source: `chatbot/tools/jira_real.py`'s `RealJiraSource` (Jira Cloud REST via httpx) + `build_jira_source`, selected from config; when `use_real_jira` + all four creds (https base URL, email, API token, project key) are present, both the board and the agent's `jira_search_issues` tool read a real site (one source, two consumers, Decision D14); otherwise the canned stub. Wired via `build_pipeline(jira_source=...)` + server.py. Reviewed by python-reviewer (approve) and security-reviewer (no CRITICAL/HIGH — token only in the auth header, never logged/traced; no SSRF; TLS on); fixes applied: every hostile/unexpected response normalises to `JiraError`, non-https falls back to the stub, the httpx client closes on app shutdown. (3) 15a9f0e — the board→chat "Discuss in chat" prefill (`frontend/src/App.tsx`) now frames a full piece of work requiring external action (read the repo, implement the ticket, sandbox-check it, open a PR on a new branch, never push to main) so the router classifies it to the deep agent — a bare "write a script" ask was routing to fast and being answered inline; also hardened the live-tools offline test to assert the PAT loader is never called when `live_external_tools` is False. 505 unit+e2e tests (501 unit + 4 e2e) + 5 integration tests + 8 frontend Vitest, 504 offline (verified via `pytest --collect-only`). No TRACE_SCHEMA.md change across all three. tests/tests_registry.md updated for the diff (new `test_jira_real.py` section; `test_jira_stub.py`, `test_jira_board.py`, and a new `test_server.py` section brought current); the pre-existing three-file gap (`test_trace.py`'s block-4a additions, `test_sandbox.py`, `test_flagship_journey.py`) is unchanged, untouched by this diff-scoped pass. | Block flagship (remaining, final): the showcase run itself — the deep agent implements FOO-101 (or another small board ticket) end to end via the UI (thin-reference handoff → plan → human approves on the plan card → execute → PR); then the full D4 invariant sweep + security-reviewer; human confirms before phase close |
| 2026-07-20 | 4 (close) | Closed Phase 4. (1) Decision D15 pulled forward from Phase 5 at the human's request and built: the multi-turn plan-refinement dialogue (`ApprovalIntent` APPROVE/SUGGEST_CHANGES/ASK/CANCEL) replaces the tested-broken one-shot "any message approves" (13ce642 feat(deep-agent), 9d9a83a feat(web)) — see the decision log entry above for full detail. (2) The showcase run: a human-driven run through the web UI plus a live 4-turn fast→react→deep demo implementing Jira ticket FOO-101 end to end, opening real PR #6 with actions_taken populated — validates the Jira-ticket-to-PR flow. (3) Phase-close reviews both PASS: ws1-invariants (all 13 invariants + all four D4 sub-items PASS) and security-reviewer (no CRITICAL/HIGH; two new accepted POC-scope LOWs recorded above). (4) 513 unit + 5 integration + 4 e2e tests (522 total; 516 offline) + 8 frontend Vitest, ~95% coverage, ruff + mypy --strict clean. (5) Artifacts: the WS1 handbook (`docs/handbook/`, daee03c) and three draw.io architecture diagrams (`docs/diagrams/`, 70588bc). (6) A new Phase 5 item surfaced: the GitHub read tool returns file metadata, not file text content. Human confirmed Phase 4 COMPLETE. | Phase 5 planning (failure recovery, capped fix-and-verify, codified workflow, MCP client genericization, GitHub read-tool file content) |

---

*Full record lives here. CLAUDE.md is a snapshot extracted from this file.*
