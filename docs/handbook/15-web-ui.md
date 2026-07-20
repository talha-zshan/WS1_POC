# 15 — The web UI

> Part IV · Supporting subsystems. A thin FastAPI + React surface over the pipeline
> (D14). It adds a real face to the deep agent's plan-then-approve moment and a
> read-only Jira board — while touching nothing it shouldn't.

The web layer (`chatbot/web/`, `frontend/`) is a **thin adapter**: it never constructs
a trace, never writes conversation or plan state (single-writer rule), and never opens
the write gate. All of that stays inside `pipeline.process`. Two independent tabs sit
over two independent data paths.

## The Jira board tab — no pipeline at all

`GET /api/jira/board` (`chatbot/web/jira_board.py`) is a plain read adapter over a
`JiraSource` ([12 — Tools, MCP & sandbox](12-tools-mcp-sandbox.md)). It groups issues
into fixed status columns and **never touches the pipeline, an LLM, the router, or the
trace**. This is the D14 "one source, two consumers" split: the agent's Jira read tool
and this board endpoint read the same source (canned stub, or the real Jira site when
configured). A `JiraError` from a real source surfaces as a 502.

## The chat tab — over the pipeline

`POST /api/chat` (`chatbot/web/chat.py`). `ChatService.send` (`chat.py:108`) runs one
turn and then does the thing that matters: because `PipelineResult` carries only
`response` + `trace_id` ([05 — Contracts](05-contracts-and-protocols.md)), it **reloads
the conversation from the store** (`chat.py:130`) to learn the state the strategy
transitioned to and any `pending_plan_id`:

```
result = pipeline.process(conversation_id, message, principal, on_progress)
conversation = conversation_store.get(conversation_id)   ← reload; the pipeline doesn't return state
state, pending_plan_id = conversation.state, conversation.pending_plan_id
if AWAITING_INPUT and a plan loads → render a plan card (Approve button)
```

When the deep agent paused (`AWAITING_INPUT` + a loadable plan), it loads the
`StoredPlan` and projects it — frozen dataclass in, DTO out, **no `.save()` either way**
— into a `PlanView` (`chat.py:74`) the frontend renders as a plan card. The
**"approval" is just the next chat message** on that conversation, which the pipeline's
continuation handling resumes and treats as approval (Decision K.1,
[09 — The deep agent](09-deep-agent.md)).

Note the deliberate error boundary: the reload reads run *outside* the pipeline's
trace-on-failure handler, so a corrupt store file degrades here (returns IDLE / no plan
card) rather than 500-ing an already-run turn (`chat.py:149`, `_safe_get_conversation`).
And `awaiting_approval` is only true when the plan actually loaded — the UI never claims
to await approval for a plan it couldn't render (`chat.py:136`).

## Live progress — the one concurrency exception

`POST /api/chat/stream` (`chat.py:219`). `pipeline.process` is synchronous and blocking,
so `ChatService.stream` (`chat.py:163`) runs the turn in a **daemon worker thread** whose
`on_progress` sink pushes `ProgressEvent`s onto a `queue.Queue`; the generator drains
the queue and yields SSE `data:` frames — a `progress` frame per milestone, then one
final `result` frame (the same `ChatResponse` shape `POST /api/chat` returns).

This worker thread is WS1's **one deliberate departure from single-threaded** ([17 —
Invariants & safety](17-invariants-and-safety.md)): the rest of the system is one
conversation at a time, but the SSE bridge needs the pipeline to run while the HTTP
handler streams. `web/progress.py` keeps the mapping tiny and pure — `event_to_dict`
(omit empty fields) + `sse_frame` (`data: {json}\n\n`) — so both are unit-testable
without a server. The `ProgressEvent` vocabulary *mirrors* the trace's milestones
([05](05-contracts-and-protocols.md)); it is a live projection, not a second schema.
Fast/react emit a `thinking`/`tool_call` event or two so no path leaves the UI blank;
deep-agent specialists do **not** pass `on_progress` into their own sub-loops, so a
sub-loop never double-emits against the lead's step milestones.

Accepted POC-scope residual risk on the stream: no cancellation on client disconnect
and no concurrency cap (recorded in [20 — Decision log](20-decision-log.md)).

## Input validation at the boundary

The `conversation_id` becomes a filename in the stores, so it is validated at the HTTP
boundary (`chat.py:234`, `_validate` → `validate_identifier`) — a traversal value
returns **422**, not a 500 from deep in the pipeline. The Pydantic `ChatRequest` also
caps the id length (`chat.py:44`).

## App wiring — two entrypoints

- `web/app.py` `create_app` is a pure, settings-free factory (wires CORS for local
  Vite dev, mounts the board + chat routers, serves the built `frontend/` SPA at `/`
  when present) so unit tests can build an app without touching config or the
  filesystem.
- `web/server.py` (`chatbot.web.server:app`) is the production entrypoint: it imports
  real settings, calls `build_pipeline` (honouring `LIVE_EXTERNAL_TOOLS` so a human can
  drive the flagship journey through the UI), and constructs the real `ChatService` for
  `uvicorn`. See [16 — Composition & wiring](16-composition-and-wiring.md) and
  [18 — Running WS1](18-running-ws1.md).

## The board → chat handoff

The board's "Discuss in chat" composes a **thin reference** (issue key/title/URL — not
an attachment, not the full ticket body) into the chat composer and switches tabs, with
both tabs kept mounted so chat state survives. A thin reference avoids tripping the
attachment→react pre-check ([07 — Routing](07-routing.md)); "implement FOO-123 …" then
classifies naturally to deep (Decision D14).

---

*Next: Part V — [16 — Composition & wiring](16-composition-and-wiring.md), where every
piece so far is assembled into one running system.*
