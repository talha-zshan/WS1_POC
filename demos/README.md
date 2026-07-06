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

| Demo | What it shows | Phase | Real API key? |
|------|---------------|-------|---------------|
| `run_spine.py` | Sends one message through the full spine and prints the response + the path to the trace it wrote. | 1 | No (placeholder) |
| `run_fast.py` | Sends one message through the real fast path (one LLM call) and prints the response, trace id, and on-disk paths. | 2 | Yes |
| `chat.py` | Interactive terminal chatbot REPL over the real pipeline. Multi-turn with multiple independent conversations: switch between them via slash commands (`/new`, `/switch <number|id>`, `/list`). `/list` shows a numbered list with turn count and a preview (`*` marks the active one); `/switch` accepts the number from that list or a conversation id. Each conversation's history is persisted and threaded into each LLM call. Prints a per-turn audit footer (trace id, route, model, tokens, cost). | 2 | Yes |
| `show_traces.py` | Scans `data/traces/` for a conversation and prints a per-turn audit summary (routing, validation, llm_call with model+source+tokens+latency, cost+pricing version, skills, outcome, the WS1 invariant `actions_taken==[]`, integrity hash) plus total cost. `--full N` dumps the complete JSON trace for turn N. | 2 | No (reads traces) |
| `serve.py` | Runs the WS1 web UI (FastAPI): the read-only Jira board tab (`GET /api/jira/board`), the chat tab (`POST /api/chat`) with the plan-card/approve moment, and live progress streamed over SSE (`POST /api/chat/stream`). Serves the built `frontend/` single-page app at `/` if present, otherwise just the API (pair with `npm run dev` in `frontend/` for live frontend development). | 4 (D14-a/b/c) | Only for the chat tab (Jira board is canned data) |

## Utilities

Not demos — maintenance helpers that live here because they operate on the same
`data/` directory the demos produce.

| Script | What it does |
|--------|--------------|
| `reset_data.py` | Wipes the gitignored runtime data (conversation, plan, and trace stores — including trace blobs) so you get a clean `data/` directory. Reads paths from `config/settings`, nothing hardcoded. Refuses to touch anything outside the project's `data/` dir. Stores recreate their directories on the next write. |

```bash
# Preview what would be deleted (no changes):
.venv/bin/python demos/reset_data.py --dry-run

# Interactive — lists targets, then asks y/N:
.venv/bin/python demos/reset_data.py

# Wipe without prompting:
.venv/bin/python demos/reset_data.py --force
```

## Running a demo

### Phase 1 — spine (no real API key needed)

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

### Phase 2 — fast path + chat + trace viewer (real API key needed)

The Phase 2 demos make real Claude API calls and require a valid
`ANTHROPIC_API_KEY` in the environment (unlike `run_spine.py` which uses a
placeholder).

```bash
# One-shot fast-path call:
.venv/bin/python demos/run_fast.py "explain the CAP theorem in two sentences"

# Interactive multi-turn chat (starts with default conversation):
.venv/bin/python demos/chat.py
# Or start with a named conversation:
.venv/bin/python demos/chat.py --conversation-id my-session
# Inside the REPL, switch between independent conversations:
#   /list            numbered list of conversations (turn count, preview, * = active)
#   /new [id]        start a fresh conversation (auto-id if omitted)
#   /switch <number|id>  pick by the number shown in /list, or by conversation id
#   /switch          (no argument) prints the numbered list so you can choose
#   /help            show all commands
#   /exit, /quit     leave

# View traces for a conversation (no key needed — reads from disk):
.venv/bin/python demos/show_traces.py my-session
# Dump the full JSON trace for turn 2:
.venv/bin/python demos/show_traces.py my-session --full 2
```

### Phase 4 (D14-a/b/c) — web UI: Jira board, chat tab, live progress

```bash
.venv/bin/python demos/serve.py
# serves on http://127.0.0.1:8000 — GET /api/jira/board returns the canned
# board data (no key needed); POST /api/chat and POST /api/chat/stream drive
# the real pipeline (needs ANTHROPIC_API_KEY). Visit the built frontend/dist
# SPA at "/" if you've run `cd frontend && npm run build` first.
```

For live frontend development instead, run `serve.py` in one terminal and
`cd frontend && npm run dev` in another — Vite proxies `/api` to `serve.py`.

## Notes

- `run_spine.py` sets a placeholder `ANTHROPIC_API_KEY` if one isn't already in
  the environment — harmless because Phase 1 makes no LLM call.
- Phase 2 demos (`run_fast.py`, `chat.py`) require a real key. Set it in your
  environment or `.env` before running.
- `show_traces.py` only reads trace files from `data/traces/`; no API key needed.
- `serve.py`'s Jira board is canned sample data (`chatbot/tools/jira_source.py`)
  — no API key or network access needed; the chat tab drives the real
  pipeline and needs `ANTHROPIC_API_KEY`.
- Output under `data/` is runtime state and is gitignored; delete it freely.
