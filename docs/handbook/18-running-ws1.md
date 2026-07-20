# 18 — Running WS1

> Part VI · Operations. How to install, test, and run the built system. Everything here
> runs **offline by default** — no PAT, no Docker, no network — except the deliberate
> flagship path.

## Prerequisites

- **Python 3.12+** (`pyproject.toml:5`).
- **[uv](https://docs.astral.sh/uv/)** — the project uses `uv` for dependencies and to
  run commands.
- **Docker** — only for the sandbox (deep-agent code execution) and the flagship run.
  Not needed for units, the CLI fast/react demos, or the offline web UI.
- **Node/npm** — only to build or dev-serve the React frontend.

Runtime dependencies (`pyproject.toml:6`): `anthropic` (the raw SDK — no framework),
`pydantic` + `pydantic-settings`, `pyyaml`, `httpx`, `docker`, `python-dotenv`,
`fastapi`, `uvicorn`.

## Install

```bash
uv sync            # install runtime + dev dependencies into a managed venv
```

## Test, lint, type-check

```bash
uv run pytest                      # coverage is ON by default (--cov=chatbot, pyproject.toml:31)
uv run pytest -m "not integration" # skip tests that need a real Docker daemon
uv run ruff check .                # lint (E,F,I,UP,B,SIM)
uv run mypy chatbot                # type-check (strict, pyproject.toml:44)
```

The `integration` marker (`pyproject.toml:32`) gates the tests that touch a real
external service (the Docker daemon, the live MCP server). The default suite is fully
offline via `FakeLLMClient` ([16 — Composition & wiring](16-composition-and-wiring.md)).

## Run it — the CLI demos

`demos/` holds runnable entry points:

| Demo | What it does |
|------|--------------|
| `run_fast.py` | one fast-path request end to end |
| `run_spine.py` | the pipeline spine |
| `chat.py` | interactive terminal chat over `pipeline.process` (the CLI equivalent of the web chat tab) |
| `serve.py` | run the web UI (uvicorn) |
| `run_flagship.py` | the live deep-agent journey (needs the PAT + Docker; see below) |
| `show_traces.py` | inspect written traces |
| `reset_data.py` | clear `data/` (conversations, plans, traces) |
| `add_user_skill.py` | ingest a user skill into the local store (out-of-band write path) |

Run any with `uv run python demos/<name>.py`. A fast/react session needs only
`ANTHROPIC_API_KEY` ([19 — Configuration & secrets](19-configuration-and-secrets.md)).

## Run the web UI

The FastAPI app is `chatbot.web.server:app`:

```bash
uv run uvicorn chatbot.web.server:app --reload      # API + serves frontend/dist at / when built
```

Frontend (`frontend/`, React + TypeScript + Vite):

```bash
cd frontend
npm install
npm run dev      # Vite dev server with HMR, proxying /api → uvicorn
npm run build    # produces frontend/dist, which the server mounts at /
npm run test     # Vitest
```

For a demo, build the frontend and run uvicorn — the server serves the built SPA and the
`/api/*` endpoints together. Offline by default: the board shows the canned Jira columns,
chat runs fast/react/deep with no external writes.

## The sandbox image

The deep agent's sandbox uses a premade image with fixed contents (PRD §9.2). Build it
once before running a deep path that executes code:

```bash
docker build -t ws1-sandbox:latest sandbox/
```

The image name is configurable (`sandbox_image`, default `ws1-sandbox:latest`).

## The flagship (live) run

This is the one path that writes to a real system, and it is a deliberate opt-in
([16](16-composition-and-wiring.md), [10 — The gated write path](10-gated-write-path.md)).
It needs all three:

1. `LIVE_EXTERNAL_TOOLS=true` in the environment/`.env`.
2. `GITHUB_PERSONAL_ACCESS_TOKEN` set (WS1 spawns its own GitHub MCP server; it fails
   fast without it).
3. The `ws1-sandbox:latest` image built.

Then drive it through `demos/run_flagship.py` or the web UI (pick a Jira ticket → plan →
approve on the plan card → execute → the agent opens a **real PR on a new branch**). A
human merging that PR is the second gate. With the switch off (the default), everything
stays offline and `actions_taken` is always `[]`.

---

*Next: [19 — Configuration & secrets](19-configuration-and-secrets.md).*
