# 14 — The trace

> Part IV · Supporting subsystems. The audit record — the whole reason WS1 is shaped
> the way it is. Every request writes exactly one, even on failure. The authoritative
> definition is [`TRACE_SCHEMA.md`](../TRACE_SCHEMA.md); this chapter is how it is built.

## What a trace is

One request → one `Trace` (`chatbot/tracing/schema.py:320`), a frozen dataclass with a
fixed set of blocks:

```
schema_version, trace_id, parent_trace_id, conversation_id, turn_number
timing, principal, request, routing, skills_resolved
validation[]        ← the checkpoints (input, route, plan, action, cross_refs)
plan                ← the deep-agent plan projection (null for fast/react)
execution
llm_calls[]         ← every model call
tool_calls[]        ← every non-execution tool call
execution_events[]  ← every sandbox run (separate from tool_calls)
external_data_access[]
actions_taken[]     ← every real external write (empty unless approved)
outcome, cost, environment, integrity
```

Two rules govern the shape (TRACE_SCHEMA §1): **hashes throughout** for tamper-evidence,
and **bulk content in blobs**, not inline — a full prompt/output/tool result is stored
under `blobs/<trace_id>/<name>.json` and the trace holds only a ref plus a hash.

## The builder is the recording seam

`TraceBuilder` (`chatbot/tracing/trace.py`) is the mutable accumulator the pipeline owns
and hands to the strategy via `StrategyContext.trace`
([05 — Contracts](05-contracts-and-protocols.md)). The strategy records what only it
knows; the pipeline finalises. Its surface:

| Kind | Methods |
|------|---------|
| set-once blocks | `set_routing`, `set_skills_resolved`, `set_plan`, `set_outcome`, `set_environment` |
| cost | `set_cost` (baseline), `add_cost` (accumulate, D6) |
| append records | `record_llm_call(_with_blob)`, `record_tool_call`, `record_execution_event`, `record_external_data_access`, `record_action`, `record_agent_invocation`, `add_validation` |
| refs + blobs | `next_tool_ref`, `next_exec_ref`, `add_blob` |
| gate | `open_write_gate`, `write_gate_open` |
| finalise | `validate_cross_refs`, `finalise` |

**Refs are allocated by the builder, never a loop-local counter** (`next_tool_ref`
`trace.py:414`, `next_exec_ref` `trace.py:426`). This is what lets two specialists share
one trace without colliding on `tool-1` ([08 — Fast & ReAct](08-fast-and-react.md)), and
it is the foundation of correct-by-construction cross-refs.

The write-mode guards (`record_tool_call`, `record_external_data_access`,
`record_action`) live here — the central enforcement of the read-only invariant
([10 — The gated write path](10-gated-write-path.md)).

## Correct-by-construction cross-references

An `AgentInvocation` groups the `llm_call_refs` / `tool_call_refs` /
`execution_event_refs` that back one specialist run
([05](05-contracts-and-protocols.md)). Those refs come straight from the `LoopResult` the
ReAct loop returned ([09 — The deep agent](09-deep-agent.md)) — the lead never
hand-assembles them, so an invocation cannot claim records that don't exist.

`validate_cross_refs` (`trace.py:431`) is the belt-and-braces check: for every
`AgentInvocation`, every ref must resolve to a recorded `llm_call` / `tool_call` /
`execution_event`; and every `ActionTaken`'s link to the `ToolCall` that performed it
(Decision K) must resolve too. It is **non-raising by design** — invariant 1 says a trace
is always produced, so the lead calls it just before finalise (inside the pipeline's
try/except) and records any findings as a `cross_refs` checkpoint rather than crashing
the request.

## Blobs

`add_blob(name, content)` (`trace.py:481`) stores bulk content and returns its
`blobs/<trace_id>/<name>.json` ref; the name is guarded against `/`, `\`, and `..` so it
can't escape the trace's blob directory. Blobs are written by the `TraceStore` under
`traces_dir/blobs/…` so a reader resolves a ref against `traces_dir` with no extra
config ([06 — Stores](06-stores-and-persistence.md)).

## The hash chain

`chatbot/tracing/hashing.py`. Every hash is rendered `sha256:<hex>` so the algorithm is
self-describing in the record. `hash_text` / `hash_bytes` / `hash_json` (canonical,
sorted-keys JSON) produce them. Hashes appear throughout — the input text, the composed
system prompt (`resolved_system_prompt_hash`, equal by construction to what was sent —
[11 — Skills](11-skills.md)), the plan content (`plan_hash` —
[10](10-gated-write-path.md)), each output, and finally the whole-trace
`integrity.trace_hash`, computed **last, over all other fields** (invariant 6). That
final hash is what makes the record tamper-evident: change any field and it no longer
matches.

## Finalise and write

`finalise` (`trace.py:491`) assembles the `Trace` (stamping `timing`), and the pipeline
hands it to `TraceStore.write` — **write-once**, on every path
([03](03-request-lifecycle.md), [06](06-stores-and-persistence.md)). `to_dict`
(`schema.py:344`) round-trips through JSON so the on-disk object holds only plain JSON
types (tuples become arrays) — identical to what is persisted.

## The invariants this enforces

The trace is where the system's guarantees become *testable* (TRACE_SCHEMA §6, and
[17 — Invariants & safety](17-invariants-and-safety.md)):

1. Exactly one trace per request, even on failure.
2. `actions_taken` is `[]` for fast/react and any unapproved deep path (the write gate
   is the enforcement point).
3. `access_mode` in `tool_calls` / `external_data_access` is never `write` except the
   deep agent under an approved plan.
4. Every `execution_event` is `access_mode="execute"` with `network="none"`.
5. If `plan` is present, `current_plan_hash` equals the approved revision's hash.
6. `integrity.trace_hash` is computed last, over all other fields.
7. No field is omitted to mean "didn't happen" — explicit `null` / `[]` /
   `not_applicable`.

The `environment` block (codebase SHA, tool/config/skill versions) is the lineage seam
WS2 extends.

---

*Next: [15 — The web UI](15-web-ui.md) · then Part V —
[16 — Composition & wiring](16-composition-and-wiring.md).*
