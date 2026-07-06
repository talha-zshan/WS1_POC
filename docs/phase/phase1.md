# Phase 1 — The Spine

> **Status:** BUILT — done end to end and green; awaiting human verification.
> **Goal of the phase:** prove the architecture works. A message flows through
> the entire pipeline and one complete, tamper-evident trace comes out — using a
> trivial strategy, before any real intelligence is added. This is the
> confidence-building phase: the skeleton everything else hangs off of.

This document describes what was implemented in Phase 1 so a reader can
understand the spine without reading every file. For the authoritative trace
structure see [`../TRACE_SCHEMA.md`](../TRACE_SCHEMA.md); for the system-level
picture see [`../ARCHITECTURE.md`](../ARCHITECTURE.md); for tracing implementation
notes see [`../TRACING.md`](../TRACING.md).

---

## 1. What a request does (the spine, end to end)

```
process(message, conversation_id, principal, attachments?, channel?)
   │
   ▼
conversation agent ── loads the conversation; SINGLE WRITER of state. Not an LLM.
   │
   ▼
[trace started] ───── pipeline opens one TraceBuilder for the whole request
   │
   ▼
input validation ──── well-formed? attachments within 10 MB? (no type gating)
   │                    fail → halt, write a failure trace, return
   ▼
router ────────────── reads conversation state FIRST:
   │                    • IDLE           → stub classify → "fast"
   │                    • AWAITING_INPUT → route back to the waiting strategy
   │                    • BUSY           → reject (no new work accepted)
   ▼
dispatcher ────────── resolves the strategy by name from the registry
   │
   ▼
strategy.execute() ── fast strategy (Phase 1: echoes the input)
   │
   ▼
[trace finalised] ─── outcome recorded, integrity hash stamped, written once to
   │                    data/traces/<id>.json (+ blobs). Written on EVERY path.
   ▼
response to user ──── conversation agent records the reply, returns to IDLE
```

The single most important property: **the router reads state before it does
anything else**, and **the pipeline writes exactly one trace per request — even
on failure** (it owns the trace via a top-level handler, so a strategy that
raises still produces a complete trace).

---

## 2. What was implemented

### Tracing layer (`chatbot/tracing/`)
The audit foundation everything emits into. Built first because the trace schema
was frozen in Phase 0 and every later component must populate it.

| Module | What it does |
|--------|--------------|
| `hashing.py` | `hash_bytes` / `hash_text` / `hash_json` → `sha256:<hex>`. JSON hashed canonically (sorted keys) so logically-equal content hashes equally. |
| `schema.py` | Frozen dataclasses mirroring **every** block of `TRACE_SCHEMA.md`, in order. `Trace.to_dict()` renders the exact JSON written to disk. |
| `trace.py` | `TraceBuilder`: `start()` → `set_*` / `record_*` / `add_blob` → `finalise()` → an immutable `Trace` with a tamper-evident integrity hash. |
| `store.py` | `TraceStore`: write-once persistence of the trace JSON + its blob files. |

### Core pipeline (`chatbot/core/`)

| Module | What it does |
|--------|--------------|
| `state.py` | `ConversationState` (IDLE / AWAITING_INPUT / BUSY), `DeepAgentPhase`, and the fixed phase→state projection table (the deep-agent bridge, in place from the spine even though the deep agent arrives in Phase 4). |
| `conversation.py` | Immutable `Conversation` (id, state, history, pending_plan_id, active_strategy) + `Message`. Every change returns a new record. |
| `conversation_store.py` | Flat-JSON persistence, one file per conversation. Paths injected; no config import. |
| `conversation_agent.py` | The **single writer** of conversation state. Loads, appends messages, transitions state, saves. Pure plumbing — not an LLM. |
| `router.py` | Reads state first; classifies only when IDLE. The IDLE classifier is a **stub returning `"fast"`** (Phase 2 swaps in a real cheap-model classifier; nothing else changes). |
| `dispatcher.py` | Resolves a strategy from the registry by name and calls `execute`. The plug-and-play seam. |
| `pipeline.py` | The request entry point. Owns the trace; orchestrates load → validate → route → dispatch → respond; writes one trace on every path. Includes `build_pipeline(settings)` for production wiring. |

### Validation (`chatbot/validation/`)
- `input.py` — checks `well_formed` (non-empty text or an attachment) and
  `attachment_size_ok` (≤ 10 MB each). **No attachment type gating** — WS1
  prefers honest failure downstream over pre-rejection (PRD §12.1). Returns a
  tracing `ValidationCheckpoint` the pipeline records and acts on.

### Strategy interface + fast strategy (`chatbot/strategies/`)
- `base.py` — `Strategy` protocol, `StrategyContext`, `StrategyResult`. Because
  the pipeline owns the trace, `StrategyResult` is just the response.
- `fast/strategy.py` — Phase 1 placeholder named **`fast`**: it echoes the input
  (`"echo: <message>"`) so the pipeline and trace can be proven without any model
  call. Phase 2 replaces the body with the real fast path (composed skills + one
  LLM call); the name and interface stay the same.

---

## 3. Invariants proven in this phase

- **One trace per request, even on failure** — the pipeline finalises and stores
  the trace on the success, validation-fail, busy-reject, and unhandled-error
  paths (tested on all four).
- **`actions_taken` is always `[]`** — empty by construction (the builder exposes
  no `add_action`); the e2e test asserts it on every run. This is the
  machine-checkable proof that WS1 changes nothing real.
- **Tamper-evidence** — every finalised trace carries an integrity hash computed
  last over all other fields; changing content changes the hash.
- **Single writer of state** — only the conversation agent transitions
  conversation state.

---

## 4. Key decisions

- **Strategy named `fast`, not a separate `echo` strategy.** The router stub
  returns the real strategy name; "echo" was only shorthand for "the spine e2e
  is trivial". The placeholder is replaced in Phase 2 with no rename or churn.
- **The pipeline owns the per-request trace** (not the strategy), so one complete
  trace is guaranteed even when a strategy raises (PRD §15).
- **Tracing and the stores take paths by injection and import no config**, which
  keeps them pure, independently testable seams and avoids coupling unit tests to
  environment variables.

---

## 5. Tests

```
tests/unit/tracing/      hashing, schema, builder, write-once store
tests/unit/core/         state, conversation, store, agent, router,
                         dispatcher, registries, pipeline (integration)
tests/unit/validation/   input checks (incl. "no type gating")
tests/unit/strategies/   fast strategy
tests/e2e/test_spine.py  acceptance: a simple message → echo response +
                         a complete trace; actions_taken == []
```

**87 tests, 100% line coverage on `chatbot/`, mypy strict clean, ruff clean.**

Run the suite:

```bash
.venv/bin/python -m pytest -q
```

---

## 6. What Phase 1 deliberately does NOT do

- No real intelligence — the fast strategy echoes; no LLM call yet (Phase 2).
- No skills, model resolver, tools, MCP, or deep agent (later phases).
- The router classifier is a stub; AWAITING_INPUT/BUSY paths exist but are not
  exercised by a real multi-turn strategy until the deep agent (Phase 4).

These are conscious boundaries for the spine, not gaps.
