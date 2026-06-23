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
| 2 — Fast path | IN_PROGRESS | Milestone 2a done (model resolver, pricing, LLM client, fast strategy, route validation, demos); 2b (skills) next |
| 3 — ReAct path | NOT_STARTED | |
| 4 — Deep agent core | NOT_STARTED | |
| 5 — Deep agent depth | NOT_STARTED | |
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

**Status:** IN_PROGRESS (milestone 2a complete; milestone 2b next)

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
**Next (milestone 2b — skills):** build skills/registry.py (three tiers),
skills/composer.py (fixed-order composition, returns hash),
skills/store_interface.py (source-agnostic interface; POC store = LOCAL, not
Bitbucket — decision A), at least one org skill and one strategy skill fragment.
Fast strategy composes the system prompt. Trace gains skills_resolved +
system_prompt_hash.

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

**Goal:** a tool-using question works end to end. Tools, MCP, hooks proven.

**Status:** NOT_STARTED

**PRD build-order steps:** 13 (tools), 14 (tool validation), 15 (hooks),
16 (react strategy), 17 (MCP integrations)

**PHASE-START READ (first session of this phase):**
```
PRD §4.1, §4.3      routing distinctions + react strategy
PRD §12, §12.1      tools layer + attachment handling (10MB, no type gate)
PRD §9.4            MCP + per-user capability
PRD §3.6            raw SDK reminder — tool loop is plain Python
ARCHITECTURE.md     full — understand the fast path you're building on top of
```

**What needs to happen:**
```
- tools/interface.py: name, input_schema, call(params), access_mode
- tools/registry.py: register/resolve tools
- tools/file_reader.py: accepts attachment ≤10MB, passes to model,
  honest failure if unreadable (no type gating)
- tools/external_api.py: raw HTTP for non-MCP systems, read-only
- validation/tools.py: check every tool call against its schema before call()
- strategies/react/hooks/: pre_tool + post_tool hooks
- strategies/react/loop.py: reason→act→observe loop; step limit [OPEN: 10];
  single-run (never pauses mid-loop); fails honestly on limit hit → IDLE
- strategies/react/strategy.py: wraps the loop, wires hooks, writes trace
- mcp/adapter.py: self-registers MCP tools into the tool registry, namespaced
- mcp/jira.py + mcp/confluence.py: [OPEN: confirm which two] read-only
- run it: "what's the status of ticket FOO-123?" → loop fetches → answer
  with tool_calls + external_data_access recorded in trace
- commit: "Phase 3 complete — react path end to end"
```

**Done:** —
**Working:** —
**Broken / in progress:** —
**Next step:** blocked on Phase 2

---

## Phase 4 — Deep agent core

**Goal:** a multi-step request plans, confirms, executes, synthesises —
free-planned, happy path only. This is the hardest phase.

**Status:** NOT_STARTED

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

**What needs to happen:**
```
- tools/sandbox.py: isolated container from premade Dockerfile; resource
  limits; captures stdout/stderr/exit; records execution_event in trace;
  access_mode: execute
- tools/code_generator.py: produces code as output, never runs it
- strategies/deep_agent/plan_store.py: read/write/update plans (lead-only);
  stores phase, revisions, per-step status + result refs; bridges turns
- strategies/deep_agent/agents/base.py: stateless specialist interface
- strategies/deep_agent/agents/researcher.py + writer.py + reviewer.py
- strategies/deep_agent/lead.py: free-plans (no workflow matching yet);
  stores plan; presents for confirmation; loads plan by id on turn 2 (NOT
  from conversation context); delegates to specialists by capability;
  synthesises; updates phase field (explicit, not inferred)
- validation/plan.py: all steps reference registered agents + tools; no
  cycles; non-empty
- state: phase→state mapping table used for deep agent; AWAITING_INPUT on
  plan presentation; BUSY on execution; IDLE on completion
- happy path only: plan → confirm → execute → synthesise → done
- run it: multi-step research request → plan shown → confirm → executes
  → result; trace has plan, plan_hash, agent_invocations, per-step results
- commit: "Phase 4 complete — deep agent core happy path"
```

**Done:** —
**Working:** —
**Broken / in progress:** —
**Next step:** blocked on Phase 3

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
- plan negotiation (§5.3): modify→revise (not regenerate)→re-present loop;
  AWAITING_INPUT self-loop; each revision bumps plan_version + hash;
  revision trail in trace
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
- run it: (a) plan negotiation — modify, re-present, approve;
  (b) failure mid-execution — skip one step, continue;
  (c) codified workflow runs to completion
- commit: "Phase 5 complete — deep agent full behaviour"
```

**Done:** —
**Working:** —
**Broken / in progress:** —
**Next step:** blocked on Phase 4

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

---

*Full record lives here. CLAUDE.md is a snapshot extracted from this file.*
