# WS1 -- Foundation Chatbot (POC)

An auditable chatbot that routes each request to a strategy (fast, reactive,
or deep-agent) and writes a complete trace of every run. It observes and
proposes but never acts. See the [overview](docs/ws1-overview.html) for the
full picture.

## Documentation

- [Overview](docs/ws1-overview.html) -- best starting point (open in a browser)
- [PRD](PRD.md) -- full product/design spec
- [Architecture](docs/ARCHITECTURE.md) -- components
- [Trace schema](docs/TRACE_SCHEMA.md) -- frozen schema
- [Tracing](docs/TRACING.md) -- how tracing works
- [Phase plan](docs/PHASE_PLAN.md) -- build phases and current status
- [Demos](demos/README.md) -- full demo reference
- [CLAUDE.md](CLAUDE.md) -- session/build context

## Status

Phase 4 (deep agent core) -- in progress; blocks 4a-4e built (plan → confirm →
delegate → synthesise, with a gated external-write path). Flagship groundwork
(code guards + the three GitHub write tools + live pipeline wiring) is also
built, and the gating e2e has passed live against a real repo. The whole D14
web UI is now built too -- a read-only Jira board tab, a chat tab with the
plan-card/approve moment, and live progress streamed over SSE (plus the
"discuss in chat" ticket handoff) -- in `chatbot/web/` + `frontend/`. Showcase
preparation is also done: a server-side toggle to drive the flagship journey
through the web UI, and an optional real Jira source behind the same
`JiraSource` seam the board and agent both read from. The showcase run itself
and the full D4 invariant sweep remain. See [Phase plan](docs/PHASE_PLAN.md).

## Setup

**Prerequisites:** Python >= 3.12, [uv](https://docs.astral.sh/uv/), and an
Anthropic API key (needed for any demo/test that makes a real Claude call --
the CLI spine demo and the offline test suite do not).

```bash
git clone https://github.com/talha-zshan/WS1_POC.git
cd WS1_POC
uv sync                       # creates venv, installs deps from pyproject.toml
cp .env.example .env          # then set ANTHROPIC_API_KEY in .env
```

Two more prerequisites are only needed for specific paths, not for the core
chatbot or the web UI:

- **Docker**, for the deep agent's sandbox (`chatbot/tools/sandbox.py`) and
  the writer specialist's self-verification step. Build the sandbox image
  once:
  ```bash
  docker build -t ws1-sandbox:latest sandbox/
  ```
- A **GitHub personal access token**, for the live flagship journey and the
  GitHub MCP integration tests (real repo reads/writes). Set
  `GITHUB_PERSONAL_ACCESS_TOKEN` in `.env`; unit tests and the CLI/web UI
  never need it (`build_pipeline`'s `live_external_tools` switch defaults to
  off).

### Frontend setup

The web UI's frontend (`frontend/`) is a separate Node project. Install
Node >= 20 (v24 recommended) via [nvm](https://github.com/nvm-sh/nvm), then:

```bash
cd frontend && npm install
```

## Run the web UI

Build the frontend once, then serve everything from the FastAPI backend:

```bash
cd frontend && npm run build     # produces frontend/dist
cd ..
uv run python demos/serve.py     # serves the API + the built SPA at http://127.0.0.1:8000
```

For live frontend development (hot reload), run the backend and the Vite
dev server in two terminals instead:

```bash
# terminal 1 -- backend only
uv run python demos/serve.py     # (or: uv run uvicorn chatbot.web.server:app --reload)

# terminal 2 -- frontend with hot reload, proxies /api to the backend
cd frontend && npm run dev
```

No API key is required to browse the Jira board tab (canned data); the chat
tab needs `ANTHROPIC_API_KEY` set for the pipeline to answer.

### Enable real Jira (optional)

By default the Jira board tab and the agent's Jira tool both read a small
canned issue set -- no Jira account needed. To point both at a real Jira
Cloud site instead:

1. Create an API token at
   [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens).
2. Set these in `.env`:
   ```
   USE_REAL_JIRA=true
   JIRA_BASE_URL=https://yoursite.atlassian.net   # must be https
   JIRA_EMAIL=you@example.com                     # your Atlassian account email
   JIRA_API_TOKEN=...                             # the token from step 1
   JIRA_PROJECT_KEY=FOO                           # the project whose issues fill the board
   ```

When all four fields are set (and the URL is `https`), both the board tab
and the agent's `jira_search_issues` tool read the real site -- one source,
two consumers. If `USE_REAL_JIRA` is unset, any field is missing, or the URL
isn't `https`, WS1 safely falls back to the canned offline stub instead of
failing to start.

### Run the deep-agent showcase

The showcase drives the full flagship journey (plan -> approve -> execute ->
real PR) from a Jira board ticket, through the web UI:

```bash
LIVE_EXTERNAL_TOOLS=true uv run python demos/serve.py
```

Then, in the browser: open the Jira Board tab, pick a ticket, click
"Discuss in chat" -- the prefilled request routes to the deep agent -- and
approve the plan card when it appears. On approval the agent executes and
opens a real pull request. `LIVE_EXTERNAL_TOOLS=true` also needs Docker (the
sandbox) and a `GITHUB_PERSONAL_ACCESS_TOKEN` in `.env` (see Setup above);
leaving it unset keeps the server fully offline.

## Run the CLI demos

```bash
# Phase 1 spine -- no API key needed
uv run python demos/run_spine.py "how many cm in 5 meters"

# Phase 2 fast path -- needs the key
uv run python demos/run_fast.py "explain the CAP theorem in two sentences"

# Interactive multi-turn chat -- needs the key
uv run python demos/chat.py

# View audit traces -- no key needed (reads data/)
uv run python demos/show_traces.py <conversation-id>
```

**Notes:**
- The `data/` directory (conversations, plans, traces) is created automatically
  on first run and is gitignored.
- `run_spine.py` and `show_traces.py` need no API key; `run_fast.py` and
  `chat.py` do; `run_flagship.py` needs both the API key and Docker + a GitHub
  PAT (it opens a real PR).
- See [demos/README.md](demos/README.md) for the full demo list and options.

## Tests

```bash
uv run pytest                           # full suite, fully offline (no API key needed)
uv run pytest tests/unit                # just unit tests
uv run pytest tests/unit/strategies/test_fast.py   # single file
```

The suite is fully offline -- the LLM client is faked via `tests/helpers.py`,
and the handful of tests marked `integration` (real Docker / a real GitHub
MCP server) auto-skip when Docker or a GitHub PAT isn't available, so a plain
`pytest` run needs neither. Coverage prints automatically (configured in
`pyproject.toml`).

Test layout: `tests/unit/`, `tests/integration/`, `tests/e2e/`.
See [tests/tests_registry.md](tests/tests_registry.md) for the full per-test list.

Frontend tests (Vitest):

```bash
cd frontend && npm run test
```

## Lint & type-check

```bash
uv run ruff check .        # Python lint
uv run mypy chatbot        # Python type-check (strict; `mypy .` errors on the
                           # config/ + demos/ top-level module-name collision)
cd frontend && npm run typecheck && npm run lint   # frontend
```
