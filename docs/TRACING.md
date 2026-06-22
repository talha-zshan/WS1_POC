# WS1 — Tracing layer (implementation notes)

> Build notes for `chatbot/tracing/`. The trace *structure* is defined
> authoritatively in [`TRACE_SCHEMA.md`](./TRACE_SCHEMA.md) (frozen 2026-06-22);
> the trace's role in the system is in [`ARCHITECTURE.md`](./ARCHITECTURE.md) §11.
> This file records *what was built and why* — the decisions a reader of the code
> would otherwise have to reverse-engineer. Built in Phase 1 (the spine).

## What it is

Four small modules, no application-config dependency:

| Module | Responsibility |
|--------|----------------|
| `hashing.py` | `hash_bytes` / `hash_text` / `hash_json` → `sha256:<hex>`. JSON is hashed canonically (sorted keys, compact separators) so logically-equal content always hashes equally. |
| `schema.py` | Frozen dataclasses mirroring every block of `TRACE_SCHEMA.md`, in order. `Trace.to_dict()` renders the exact JSON written to disk. |
| `trace.py` | `TraceBuilder` — accumulates one request's record and `finalise()`s it into an immutable `Trace`. |
| `store.py` | `TraceStore` — write-once persistence of the trace JSON + its blob files. |

## Decisions and why

- **Builder accumulates, output is immutable.** A request's trace is built up
  incrementally (`start` → `set_*` / `record_*` / `add_blob` → `finalise`), but
  the finalised `Trace` and every nested dataclass are `frozen=True` with tuple
  sequences. The audit record cannot be mutated after the fact.

- **No `add_action()` exists.** `actions_taken` is empty *by construction*, not
  by convention — there is no code path that appends to it. This is the
  machine-checkable proof that WS1 changes nothing real (TRACE_SCHEMA invariant
  2). WS2 will add the write path and populate this block.

- **Integrity hash excludes the `integrity` block and is computed last.** Over
  canonical JSON of all other fields (invariant 6). Consequence: two traces with
  identical content but different `written_at` share the same `trace_hash`;
  changing any content changes it. That is the tamper-evidence guarantee.

- **`finalise()` never raises.** Unparseable timestamps yield `duration_ms: null`
  rather than throwing, so a trace is always produced — including for a failed
  request (invariants 1 and 4). The pipeline finalises and stores the trace on
  every path, success or failure.

- **No config dependency — paths are injected.** `TraceStore(traces_dir=...)`
  takes its directories as arguments and imports no `settings`. This keeps the
  layer a pure, independently testable seam (and avoids coupling unit tests to
  environment variables like `anthropic_api_key`). The pipeline injects
  `settings.traces_dir` at wiring time.

- **Index vs. bulk.** The trace is a readable audit *index*; full prompt /
  response / tool-output content goes to blob files referenced as
  `blobs/<trace_id>/<name>.json`. `add_blob(name, content)` returns the ref;
  `TraceStore` writes both the trace and the blobs.

- **Write-once.** `TraceStore.write` refuses to overwrite an existing trace file
  (`FileExistsError`). Trace ids are UUIDv4, so collisions are not expected; the
  guard enforces "written once, never mutated."

## Tests

`tests/unit/tracing/` — covers hashing determinism/order-independence, schema
ordering and explicit-null rendering, builder lifecycle, integrity exclusion and
tamper-detection, the always-empty `actions_taken` boundary, the duration
fallback, and write-once + blob persistence. 100% line coverage on the four
modules; mypy strict and ruff clean.
