# demos/

Runnable, end-to-end **demonstrations** of WS1 — scripts that drive a complete
request through the real pipeline so anyone can reproduce a full run locally and
inspect what came out.

These are for demonstration and reproduction, **not** part of the build or the
automated test suite (that lives in `tests/`). They write real output under
`data/` (which is gitignored) so you can open and read it.

> Note: this directory is intentionally *not* called `scripts/`. A `scripts/`
> directory is reserved for actual build/ops tooling in later phases. Demos that
> show how a run works belong here.

## Available demos

| Demo | What it shows |
|------|---------------|
| `run_spine.py` | Sends one message through the full spine and prints the response + the path to the trace it wrote. Phase 1. |

## Running a demo

From the repo root, using the project's virtualenv:

```bash
.venv/bin/python demos/run_spine.py "how many cm in 5 meters"
```

It prints the message, the response, the trace id, and the on-disk paths to the
trace and its blobs:

```
message : how many cm in 5 meters
response: echo: how many cm in 5 meters
trace id: <uuid>
trace   : .../data/traces/<uuid>.json
blobs   : .../data/traces/blobs/<uuid>/
```

Open the trace file to see the complete audit record for that run. For a plain
walkthrough of what a trace contains and how to read it,
see [`../docs/phase/trace-explained.md`](../docs/phase/trace-explained.md).

## Notes

- The spine makes no LLM call yet, so `run_spine.py` sets a placeholder
  `ANTHROPIC_API_KEY` if one isn't already in the environment — harmless for now.
  A real key only matters from Phase 2 onward.
- Output under `data/` is runtime state and is gitignored; delete it freely.
