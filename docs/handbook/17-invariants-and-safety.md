# 17 — Invariants & safety guarantees

> Part V · How it all holds together. The load-bearing rules — the ones that, if
> broken, break the audit story. This chapter collects them in one place with a pointer
> to where each is enforced. It is the reviewer's checklist.

Two kinds of rule: **trace invariants** (testable properties of the audit record,
[`TRACE_SCHEMA.md`](../TRACE_SCHEMA.md) §6) and **architectural invariants** (structural
rules the code holds). Both are enforced in code, not just documented.

## The seven trace invariants

| # | Invariant | Enforced where |
|---|-----------|----------------|
| 1 | Exactly one trace per request, even on failure | Pipeline's single top-level handler (`pipeline.py:127`, [03](03-request-lifecycle.md)) |
| 2 | `actions_taken == []` for fast/react and any unapproved deep path | The TraceBuilder **write gate** (`trace.py:393`); tier acceptance tests ([10](10-gated-write-path.md)) |
| 3 | `access_mode` never `write` in `tool_calls`/`external_data_access` except gated | `record_tool_call` / `record_external_data_access` guards (`trace.py:355`,`385`) |
| 4 | Every `execution_event` is `execute` + `network:none` | `record_execution_event` re-asserts it (`trace.py:363`); sandbox always `--network none` ([12](12-tools-mcp-sandbox.md)) |
| 5 | `plan.current_plan_hash` == the approved revision's hash | The deep agent's plan projection + hash check ([09](09-deep-agent.md),[10](10-gated-write-path.md)) |
| 6 | `integrity.trace_hash` computed last, over all fields | `finalise` ([14](14-trace.md)) |
| 7 | No field omitted to mean "didn't happen" — explicit `null`/`[]`/`not_applicable` | e.g. `_audit_actions` records `not_applicable` when nothing was written ([09](09-deep-agent.md)) |

## The architectural invariants

**Single writer of conversation state.** Only the `ConversationAgent` transitions
IDLE/AWAITING_INPUT/BUSY ([04](04-state-model.md)). The router only reads. No other
component may write conversation state — the web layer explicitly reloads and reads, it
never writes ([15](15-web-ui.md)).

**Single source of truth for phase.** The deep-agent phase lives on the plan, written
only by the lead; conversation state is *computed* from it by a fixed table, never
inferred ([04](04-state-model.md)).

**The lead owns the plan store.** Only the lead reads or writes plans; specialists are
stateless and receive context from the lead ([06](06-stores-and-persistence.md),
[09](09-deep-agent.md)).

**One write-gate call site.** `open_write_gate()` is called in exactly one place, only
after a hash-verified plan approval ([10](10-gated-write-path.md)). This is the whole
of Decision K's guarantee.

**Hard caps are real counters, not prompts.** The ReAct step limit is `range(step_limit)`
in code; a model that asks for tools forever is stopped regardless of what it says
([08](08-fast-and-react.md)). The fix-and-verify cap (Phase 5) is the same posture — a
code counter is what keeps WS1 advisory, not an autonomous debugger.

**Structural tool scoping.** Specialists' tools are fixed at construction, and
`require_read_only` / `require_execute_only` refuse an out-of-scope tool at build time —
a researcher physically cannot write or execute, whatever its model asks
([09](09-deep-agent.md)).

**Path guards at every model-to-external boundary.** Model-supplied paths are validated
before they touch anything: `check_relative_path` for the GitHub writes
([10](10-gated-write-path.md)), `_safe_target` for sandbox files
([12](12-tools-mcp-sandbox.md)), `user_skill_dir` for the skill store
([06](06-stores-and-persistence.md)), and `validate_identifier` for every store filename.

**Trace ownership stays with WS1.** WS1 runs its own MCP client rather than the SDK's
connector, precisely so every external call lands in WS1's own trace (Decision K.1,
[12](12-tools-mcp-sandbox.md)). Raw SDK, no framework, for the same reason
([02](02-big-ideas-and-safety-boundary.md)).

## The single concurrency exception

WS1 is single-threaded and single-conversation by design (which is *why* Decision D2's
mutable-dict posture is safe — [05](05-contracts-and-protocols.md)). The **one**
deliberate exception is the web SSE bridge: `ChatService.stream` runs the pipeline in a
daemon worker thread so the HTTP handler can stream progress while it runs
([15](15-web-ui.md)). It is scoped to that one bridge and does not make the pipeline
itself concurrent.

## How these are proven, not just claimed

The invariants are testable because the trace makes behaviour observable:

- `actions_taken == []` has a tier-by-tier acceptance test; the write gate is the single
  enforcement point, so the proof is centralised.
- Cross-refs are checked by `validate_cross_refs` and recorded as a `cross_refs`
  checkpoint on every deep exit path ([14](14-trace.md)).
- The whole system has an offline composition (`FakeLLMClient` + `make_pipeline`,
  [16](16-composition-and-wiring.md)), so every path — including the gated write path —
  is exercised deterministically in tests.

## What is deliberately NOT guaranteed (POC scope)

Recorded honestly so they read as decisions, not gaps
([20 — Decision log](20-decision-log.md)):

- The plan-hash/review-gate guarantee is **shape, not content** — an approved,
  review-gated plan runs, but the approved step *text* is not reconciled against the
  concrete write parameters, and the reviewer's *verdict* is not checked
  ([10](10-gated-write-path.md)).
- No auth, multi-tenancy, concurrency, PII handling, or secret management — the last
  waived for the POC (local PAT, [19](19-configuration-and-secrets.md)).
- The SSE stream has no cancellation on disconnect and no concurrency cap
  ([15](15-web-ui.md)).

---

*Next: Part VI — [18 — Running WS1](18-running-ws1.md).*
