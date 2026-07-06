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
built, and the gating e2e has passed live against a real repo. The D14 web UI
is underway: D14-a (a read-only Jira board tab, `chatbot/web/` + `frontend/`)
is built; the chat tab, the showcase run, and the full D4 invariant sweep
remain. See [Phase plan](docs/PHASE_PLAN.md).

## Run the demos locally

**Prerequisites:** Python >= 3.12, [uv](https://docs.astral.sh/uv/), and
(for Phase 2 demos that make real Claude calls) an Anthropic API key.

```bash
git clone https://github.com/talha-zshan/WS1_POC.git
cd WS1_POC
uv sync                       # creates venv, installs deps from pyproject.toml
cp .env.example .env          # then set ANTHROPIC_API_KEY in .env
```

Run a demo with `uv run`:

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
  `chat.py` do.
- See [demos/README.md](demos/README.md) for the full demo list and options.

## Tests

```bash
uv run pytest                           # full suite, fully offline (no API key needed)
uv run pytest tests/unit                # just unit tests
uv run pytest tests/unit/strategies/test_fast.py   # single file
```

The suite is fully offline -- the LLM client is faked via `tests/helpers.py`.
Coverage prints automatically (configured in `pyproject.toml`).

Test layout: `tests/unit/`, `tests/integration/`, `tests/e2e/`.
See [tests/tests_registry.md](tests/tests_registry.md) for the full per-test list.
