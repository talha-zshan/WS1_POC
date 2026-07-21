# WS1 — Architecture

> **Purpose of this document.** Get a developer who has never seen this codebase
> to understand it in under 30 minutes (a WS1 acceptance criterion). It explains
> how the system is organised and how a request flows through it.
>
> **Relationship to other docs.** The `PRD.md` says *what* to build and *why*
> (decisions + reasoning). `TRACE_SCHEMA.md` defines the audit record. This
> document explains the *built system* and is kept current as code lands.
>
> **Status:** Current through the close of Phase 4 (2026-07-20, human-
> confirmed). Built: the gating e2e (a live two-turn journey — plan, approve,
> create_branch → push_files → create_pull_request — passed against a real
> GitHub repo, D12), the whole D14 web UI (D14-a read-only Jira board, D14-b
> chat tab + plan-card/approve, D14-c SSE progress + ticket handoff), a
> server-side `live_external_tools` toggle so a human can drive the showcase
> through the web UI, a real Jira source option behind the `JiraSource` seam,
> the showcase run itself (a live fast→react→deep demo that implemented Jira
> ticket FOO-101 end to end and opened a real PR), and Decision D15's
> multi-turn plan-refinement dialogue (explicit `ApprovalIntent` — approve /
> suggest changes / ask / cancel — replacing the earlier one-shot "any
> message approves" design; §6.1 below). Phase 5 (deep agent depth) is now
> IN_PROGRESS: its first item is done in two parts — (a) the MCP client
> (§10 below) was rewritten from a hand-rolled stdio/JSON-RPC speaker to a
> synchronous facade over the official `mcp` Python SDK (a like-for-like
> transport swap; trace ownership preserved), and (b) live MCP tool
> registration is now config-driven at the SERVER level: `config/mcp.yaml`
> holds each stdio server's connection spec (command/args/required_env, no
> tool schemas), loaded by `tools/mcp_config.py`'s `McpConfig`, and
> `core/live_tools.py`'s `build_live_tools` assembles read/action tools by
> iterating configured servers against a `_SERVER_TOOLSETS` registry — adding
> a server is a config entry plus one registry line, no `pipeline.py` edit.
> The tool wrappers themselves stay hand-written (deliberately not
> genericized — YAGNI with only one server). Still not built: failure
> recovery, capped fix-and-verify, and one codified workflow. Update when a
> component differs from what is described, or when a pending section can be
> filled in.

---

## 1. What this system is, in one paragraph

A Python chatbot that routes each request to one of three execution strategies —
a fast single-call answer, a tool-using ReAct loop, or a multi-step deep agent
that plans, confirms with the user, and executes through specialist sub-agents.
It reads from external systems and runs code in a sealed sandbox, but never
changes anything real — it produces suggestions a human applies. Every request
emits one tamper-evident trace. It is a proof-of-concept foundation, not a
production system.

---

## 2. How a request flows (read this first)

```
user message
   │
   ▼
conversation agent ──── owns conversation state + history; the single writer
   │                    of state; the user-facing surface. NOT an LLM.
   ▼
router ───────────────  reads conversation state FIRST.
   │                      • state == BUSY           → reject immediately
   │                      • state == AWAITING_INPUT → route reply back to the
   │                                                  waiting strategy (no classify)
   │                      • state == IDLE           → classify (two-layer rubric):
   │                            deterministic pre-check first:
   │                              attachment present → react (no LLM needed)
   │                            then cheap Haiku classifier:
   │                              Q1: needs external data? no → fast
   │                              Q2: plan-worthy? no → react, yes → deep
   │                              low confidence → ask for clarification
   ▼
pipeline ─────────────  handles clarification before dispatch
   │                    (clarification → short reply, no strategy runs;
   │                     adds classifier's Haiku cost to the trace;
   │                     threads pending_plan_id in/out of record_response)
   ▼
dispatcher ───────────  resolves the strategy from the strategy registry
   │
   ▼
strategy.execute() ───  fast | react | deep_agent — the work happens here
   │                    (each strategy owns its skills, hooks, agents, model)
   ▼
trace written ────────  one complete record to data/traces/<id>.json (+ blobs)
   │
   ▼
response to user ─────  conversation agent applies the returned state change
                        and renders the response
```

The single most important thing to understand: **the router reads state before
it does anything else.** Classification only happens when the conversation is
IDLE. This is what lets a paused multi-turn task (deep agent confirmation)
resume correctly instead of being treated as a new request.

The router uses a **two-layer classification rubric** (Decision J): deterministic
pre-checks first (so obvious cases never pay for an LLM call), then a single
cheap Haiku call that answers two yes/no questions. Low confidence on either
question produces a clarification request rather than a misroute. The classifier
is **skill-blind** (Decision D10) — it sees only the work-shape of the request.
Its token cost is accumulated into the same trace as the strategy's cost (D6).

---

## 3. The big idea — strategies are plug-and-play

The system is a **registry of self-contained strategies**, not a tree of
if/else branches. The dispatcher looks up a strategy by name and calls
`strategy.execute(context)`. It knows nothing about what happens inside.

Each strategy is a closed unit that owns everything it needs:

```
a strategy owns:
  its skills    (the prompt fragments that define how it operates)
  its hooks     (side-effect functions around tool/step execution)
  its agents    (deep agent only — a lead + specialists)
  its model     (which model tier it uses, from config)
```

**Why this matters for working in the codebase:** changes are contained. Adding
a tool doesn't touch strategies. Adding a strategy doesn't touch the router.
Adding a specialist doesn't touch the lead (it delegates by capability, not
name). The three extension seams are the **strategy registry**, the **tool
registry**, and the **agent roster** inside a strategy.

The one boundary that is NOT a cheap change: read-only → writing to real
systems. That is a foundational redesign and belongs to WS2.

---

## 4. The components and where they live

```
chatbot/core/        the pipeline, conversation agent, router, dispatcher,
                     registries, and the state definitions + phase→state map
chatbot/strategies/  fast/, react/, deep_agent/ — each self-contained
chatbot/skills/      the loader + composer (mechanism only; content is external)
chatbot/tools/       tool interface + registry + file_reader, sandbox, etc.
chatbot/mcp/         MCP adapter + per-integration modules (read-only)
chatbot/validation/  input, route, tool-schema, plan, paths, action checkpoints
chatbot/models/      the three-level model resolver
chatbot/tracing/     trace dataclasses, builder, store (+ blobs)
chatbot/web/         FastAPI app (D14) — read-only Jira board, chat tab, and
                     SSE live-progress streaming (§10)
frontend/            React + TypeScript + Vite UI over chatbot/web/ (D14)
data/                conversations/, plans/, traces/ — runtime state
config/              settings + models.yaml
docs/                PRD, TRACE_SCHEMA, this file
```

### The four runtime roles

| Role | Where | LLM? | Responsibility |
|------|-------|------|----------------|
| Conversation agent | `core/conversation_agent.py` | No | Owns state + history; single writer of state. |
| Router | `core/router.py` | Yes (cheap) | Reads state; classifies when IDLE. |
| Lead | `strategies/deep_agent/strategy.py` (`DeepAgentStrategy`) | Yes | Plans, delegates, synthesises. |
| Specialists | `strategies/deep_agent/agents/` | Yes (each) | Tool-capable mini-agents: each runs a scoped ReAct loop (reusing `react/loop.py`); task in, LoopResult out; self-serves data via read tools. |

The conversation agent and registries are plumbing — no reasoning. The
intelligence is distributed across the router and the strategies/specialists.
The "chatbot" is the orchestrator, not a single LLM.

**Two implementation facts to know up front:**
- **Raw Anthropic SDK, no agent framework.** Every LLM call is a direct SDK call; the orchestration (loops, plan execution, delegation, tracing) is plain Python we own. No LangChain. (PRD §3.6.)
- **The API is stateless.** It has no memory between calls. "Conversation" is created by storing history and replaying the relevant parts into each call's messages. This is *why* the stores exist. (PRD §3.7.)

---

## 5. The three strategies

```
fast    one LLM call, no tools, pure reasoning. Single turn.
        Use when answering needs no fetching. (e.g. "explain this error")

react   one agent looping reason→act→observe with tools, until it can answer
        or hits a step limit. Single run; the loop is internal (router never
        sees individual tool calls). Use when answering needs fetching and the
        path is discovered as it goes. (e.g. "status of ticket FOO-123")

deep    a lead + specialists; plans, confirms with the user, executes. Spans
        turns. Use for multi-step tasks with dependent steps whose structure
        is known up front. (e.g. "research X across sources and write a report")
```

Two distinctions decide the route:
- **fast vs react** — does it need to fetch something? (no → fast, yes → react)
- **react vs deep** — decide-as-you-go (react) vs decide-the-whole-plan-up-front (deep)

ReAct deliberately has **no plan and no plan store** — it reacts step by step, so
there is nothing to persist.

### 5.1 The ReAct loop in detail

The react strategy runs a reason→act→observe loop entirely inside one
`strategy.execute()` call. The router never sees individual tool calls — from
the outside the strategy is one atomic step.

```
1. Compose system prompt (strategy + org skill tiers; user tier is on-demand only)
2. Call the LLM with the conversation history + available tool schemas
3. If the response has no tool_uses → return the answer; loop done.
4. If stop_reason == max_tokens → return an honest capacity error; loop done.
5. For each tool_use block:
     - look up the tool in the registry
     - if the tool is an ExecutionTool: call it as an execution tool; record an
       ExecutionEvent (not a ToolCall) — gated by invariant-4 guard (access_mode=
       "execute", network="none"). The tool's describe_execution(call_raised: bool)
       encodes PRD §8's classification: a sandbox that raised → outcome="could_not_run"
       (step failure); one that returned normally → step success, even if tests failed.
     - otherwise: call tool.call(input); capture errors without raising; record a
       ToolCall (access_mode enforced by the write-guard); if the tool is an external
       data source, record an ExternalDataAccess entry
6. Append all tool results to the message history as the observation
7. If steps used == step_limit → return partial answer; loop done.  ← HARD CAP in code
8. Go to step 2.
```

The step cap is a **real counter in code** (not a prompt instruction) — a model
that requests tools forever will be stopped at `step_limit` LLM calls regardless
of what it says. On cap, the partial result gathered so far is returned and the
conversation returns to IDLE (not paused).

The loop returns a `LoopResult` (text, outcome Literal, accumulated ref tuples
for llm_calls/tool_calls/execution_events). Deep agent specialists run the same
loop with a `step_id` identifying the authorising plan step, enabling the lead to
assemble cross-ref-clean `AgentInvocation` records correct-by-construction.

**User skills in react** are on-demand only (Decision D10): the model may call the
`user_skills` tool at any step to list or read the user's personal skill
fragments. They are NOT composed into the system prompt the way they are for fast.
Strategy and org skills are always-on and composed into the system prompt at step 1.

---

## 6. The deep agent in detail

This is the only strategy with real internal machinery, so it's worth a closer
look.

### 6.1 Plan-then-confirm across turns

```
TURN 1   lead builds a plan → writes it to the plan store → presents it
NEGOTIATION (loops)   user's turn carries an explicit ApprovalIntent:
           APPROVE | SUGGEST_CHANGES | ASK | CANCEL (Decision D15)
           SUGGEST_CHANGES → lead REVISES the stored plan (not regenerate)
                              in place → re-presents, stays AWAITING_INPUT
           ASK             → lead answers a question → plan unchanged,
                              stays AWAITING_INPUT
           CANCEL          → plan discarded, no LLM call → IDLE
TURN N   on APPROVE → lead loads the plan from the store (by id, not memory)
           → hashes it (the ONE point a hash is computed pre-execution)
           → opens the write gate → executes each step via the right specialist
           → updates step status in the store
           → synthesises the final result
```

The plan store (`strategies/deep_agent/plan_store.py`) is the **ground truth**.
Execution loads the stored plan rather than re-deriving it from conversation
context — this is the anti-hallucination guarantee. **Only the lead touches the
plan store.** Specialists are stateless and receive their context from the lead.

**The user's action is a structured signal, not inferred text (Decision D15).**
The turn-2+ action is an explicit `ApprovalIntent` enum
(`chatbot/strategies/base.py`) threaded from the UI through
`pipeline.process(approval_intent=...)` into `DeepAgentStrategy._resume` — there
is no LLM classifier and no reading of the free-text message to guess intent.
Only `ApprovalIntent.APPROVE` reaches `open_write_gate()`; a missing or unknown
intent defaults to `SUGGEST_CHANGES` (never `APPROVE`), matched by an exhaustive
dispatch that ends in `assert_never` — a fail-safe with no fall-through path to
execution. This replaced an earlier "any turn-2 message is the approval" design
that a 2026-07-13 human test confirmed was a live safety gap (a plan-edit
request typed into the chat box silently executed the unreviewed plan,
including any gated GitHub writes).

**The plan a human approves is provably the plan that executes — but only from
the moment of approval onward.** Every stored plan carries a content hash
(`plan_hash`, over its summary + steps). Under the current LEAN MODEL (Decision
D15), a proposed or revised plan stores **no** hash at all (`plan_hash == ""`);
the hash is computed exactly once, on the approving turn, as the fingerprint of
whatever is on disk at that instant, and is what a reviewer can use to confirm
the executed plan matches what was shown for approval. The same approval check
rejects re-running a plan whose status is already `"approved"` (e.g. a crash
right after approval), so a write can never happen twice. What this model does
**not** do — an accepted POC-scope residual risk — is compare the
about-to-execute plan's hash against a hash recorded at proposal time; WS1 is
its own single local writer to the plans directory between propose and
approve, so nothing else can alter a plan in that window. A deployment with any
other writer to that directory would need the earlier hash-per-revision
tamper check reinstated.

### 6.2 Two planning modes

- **Free-planned** — the lead invents the plan.
- **Codified workflow** — the lead loads a pre-defined plan from `strategies/deep_agent/workflows/<name>/`. Same execution machinery; only the plan's *origin* differs. The trace records `plan_origin` and `workflow_id`.

### 6.3 The lead is the context broker

Specialists never talk to each other. The lead holds the plan and the
accumulated step results, and hands each specialist exactly the slice it needs
(its task + the results of steps it depends on). Specialists are tool-capable
mini-agents — each runs a scoped ReAct loop (reusing `react/loop.py`) to
self-serve data from external systems. Their results come back as `LoopResult`
objects; the lead assembles the accumulated refs into `AgentInvocation` records
for the trace. All plain function calls in one process — no inter-agent protocol.

---

## 7. State — two layers, explicitly bridged

### 7.1 Conversation state (what the router reads)

On the conversation record; written only by the conversation agent.

```
IDLE             free — classify the next message fresh
AWAITING_INPUT   a strategy is paused, needs the user
BUSY             a strategy is running, no input accepted
```

### 7.2 Deep agent phase (internal, on the plan)

Written only by the lead:

```
planning → awaiting_confirmation → executing → synthesising → complete | failed
```

### 7.3 The bridge (`core/state.py`)

Conversation state is **computed from the phase via a fixed mapping table** — the
phase is the single source of truth; conversation state is its projection.
Nothing is inferred.

```
planning / executing / synthesising → BUSY
awaiting_confirmation               → AWAITING_INPUT
complete                            → IDLE
failed (recoverable)                → AWAITING_INPUT
failed (terminal)                   → IDLE
```

Fast and react have no phase — they map directly (running → BUSY, done → IDLE).

### 7.4 Why this design

Single writer of conversation state (the conversation agent) + single source of
truth for phase (the plan, written by the lead) + a deterministic mapping
between them = no state drift, every transition explicit and auditable. The
router stays dumb (reads three values), and the deep agent's detailed phase stays
private to it.

---

## 8. Failure handling

No auto-retry anywhere. Failures are reported honestly, partial results
returned, and a complete trace is always written.

```
fast / react        failure → report → IDLE  (react returns partial first)
deep, plan phase    failure → report → IDLE  (nothing to recover)
deep, execution     failure → preserve plan, pause at AWAITING_INPUT,
                              offer retry / skip / cancel (user-driven, no limit)
```

**The classification rule that makes code execution work:** a step that *runs and
reports failures* (e.g. tests failed) **succeeded** — it produced a result. Only
a step that *could not run* (sandbox died) **failed**. A non-zero exit code is
not a step failure.

---

## 9. Capabilities and the safety boundary

```
read     observe external systems (Jira, GitHub, repo, files, APIs)
execute  run code in a SEALED sandbox (isolated container, no network) to
         gather information — changes nothing real
generate produce code / docs / fixes as proposals a human applies
write    GATED — changing a real external system (e.g. opening a GitHub
         issue), only for the deep agent, only under a plan the human has
         already approved (Decision K)
```

- The sandbox (`tools/sandbox.py`) is a real isolated container, not a subprocess. Information-only. For the POC: one known test repo, mounted in, non-sensitive.
- A deep agent specialist may run a **capped fix-and-verify loop** (change → run tests → check → repeat) up to a hard, code-enforced limit; on hitting the cap it pauses for the user. The cap is what keeps WS1 advisory, not an autonomous debugger.
- **Write is gated, not open.** `AccessMode.WRITE` exists, but nothing can act on it without two things both being true: the trace builder's `write_gate_open` flag, and the tool itself declaring `access_mode="write"` and implementing `ActionTool`. Fast and react never see the gate open — it is only the deep agent, and only after the human has approved a plan that named the write, that a `WRITE` tool call is allowed through. Everywhere else, `record_tool_call` and `record_external_data_access` still raise on `access_mode=="write"` — the read-only invariant is not removed, only conditionally lifted for the one approved path.
- The gate itself lives in the shared `react/loop.py` (`_run_tool`), not in any one tool — a WRITE tool call with the gate closed produces no `ToolCall`, no `ActionTaken`, and no external side effect. A successful write is linked to its audit record: the `ToolCall` it produced and the `ActionTaken` describing what changed are cross-referenced, and `validate_cross_refs()` checks that link resolves.
- The trace proves the boundary either way: `execution_events` record every sandboxed run; `actions_taken` is empty for every fast/react request and for any deep-agent request whose plan was never approved — it is populated only when a real, approved write happened.
- Two code-level guards narrow the write path further (flagship groundwork, PRD §13). First, `validation/plan.py`'s `validate_plan` rejects — before storage or execution — any plan where a `lead` (action) step does not depend, directly or transitively, on a REQUIRED `reviewer` step; an optional reviewer is no gate. Second, `tools/github_write_tool.py`'s `GitHubPushFilesTool` refuses in code to push directly to a protected branch (`main`/`master`) — the agent can only push to a new branch and open a PR, so a human merge stays the second gate on top of the plan-approval gate (Decision D12). Neither guard reconciles the plan text's *content* against the concrete write parameters chosen at execution time, or checks that a reviewer step's verdict was actually "approve" rather than merely having run — both are accepted POC-scope residual risks (see `PHASE_PLAN.md`'s decision log).

---

## 10. Skills, models, tools (the supporting layers)

**Skills** (`skills/`) — three tiers composed into the system prompt in fixed
order: strategy → org → user. **Strategy and org skills are dev-controlled** —
authored by the WS1 team and shipped with the code (org conventions are owned by
the team for the POC). **User skills are externally sourced** — read at request
time from an external store through a **source-agnostic interface**
(`store.get_user_skills(user_id)`), so the contribution method can change later
without touching WS1's read path. POC store = a local store behind the same
interface, with no Bitbucket dependency (Decision A). (See PRD §11.1–§11.3.)

**Models** (`models/resolver.py`) — static, config-driven, three-level
resolution: agent → strategy → system default. Only the strategy level is
populated now; the resolver walks all three so per-agent is a later config edit.
No runtime model selection.

**Tools** (`tools/`) — one base interface (`name`, `input_schema`, `call`,
`access_mode`). Every tool declares its access mode; the trace builder enforces
the write-guard (record_tool_call and record_external_data_access raise if
access_mode=="write" *unless* the builder's write gate is open — see §9).
Three specialised subtypes: `ExternalDataTool` adds `describe_access()` for the
ExternalDataAccess trace record; `ExecutionTool` (added in block 4-loop) adds
`describe_execution(call_raised: bool)` for the ExecutionEvent trace record —
the boolean encodes whether the sandbox raised (could not run) vs returned
normally (ran, results available); `ActionTool` (block 4b) adds
`describe_action(...)` for the linked ActionTaken record, and is the only
subtype `access_mode="write"` is legal on. POC tools: `JiraSearchIssuesStub`
(read, returns canned issues), `SkillTool` (read, the on-demand user-skill
accessor for react/deep), `DockerSandbox` (block 4c — implements
`ExecutionTool`; Docker `--network none`, resource caps, PRD §8.2 outcome
classification, `sandbox/Dockerfile` premade image), and the GitHub MCP tools
— `GitHubReadTool` (`ExternalDataTool`, reads file contents; block 4b) and four
`ActionTool`s gated per §9: `GitHubWriteTool` (opens an issue; block 4b), and
the flagship-groundwork trio `GitHubCreateBranchTool`, `GitHubPushFilesTool`,
and `GitHubCreatePullRequestTool` — the writes the D12 gating journey needs.
`GitHubPushFilesTool` carries model-generated file paths (the writer
specialist's `extract_files()` output, documented as UNVALIDATED), so it routes
every path through `validation/paths.py`'s `check_relative_path` — a strict
textual repo-relative-path guard (rejects absolute/traversal/backslash paths
and the full Unicode control+format character space, which could otherwise
hide an invisible character in a PR diff) — before any MCP call, and refuses a
push straight to a protected branch (see §9).

`core/live_tools.py` builds the toolsets the flagship run wires onto a live
pipeline, config-driven at the server level (Phase 5): `build_live_tools()`
reads `config/mcp.yaml`, and for each declared server looks up a builder in
the `_SERVER_TOOLSETS` registry (`{"github": github_toolset}`) that turns one
`McpToolClient` into that server's `(read_tools, action_tools)` — for GitHub,
the read tool plus the three gated writes. It raises `ValueError` up front
(before spawning anything) if a configured server has no registered toolset,
so a config/code mismatch fails loudly rather than silently registering
nothing. The Docker sandbox is separate — `build_live_execution_tools`,
unchanged — since it is not an MCP server and is not part of this
registration. `core/pipeline.py`'s `build_pipeline` gains a
`live_external_tools: bool = False` switch — off by default, so units and the
plain CLI stay fully offline; `True` is the flagship's deliberate opt-in,
spawning the real GitHub MCP server and failing fast without the PAT. Adding
a second MCP server is now a `config/mcp.yaml` entry plus one
`_SERVER_TOOLSETS` line and that server's hand-written wrapper classes — no
`pipeline.py` edit.

`config/settings.py` exposes that same switch to the web server as
`live_external_tools: bool = False` (env `LIVE_EXTERNAL_TOOLS`). `web/server.py`'s
`build_web_app` reads it and passes it straight through to `build_pipeline`,
so a human can drive the whole flagship journey (pick a Jira ticket → plan →
approve on the plan card → execute → real PR) through the web UI instead of
only the CLI driver. `tools/github_mcp.py`'s `load_pat_from_dotenv` is the
shared helper that lifts the PAT from `.env` into `os.environ` (never
printed) so the MCP subprocess receives it; it only runs when the live-tools
path is actually taken — the offline default never touches `.env` for it.

**MCP** (`tools/mcp_client.py`) — WS1 talks to MCP servers through its own
in-process client, not the Anthropic SDK's MCP connector (Decision K.1,
option b): the SDK connector would execute tool calls inside the API and WS1
would lose ownership of what goes in the trace. Since the Phase 5 MCP-SDK
swap, `McpClient` is a **synchronous facade over the official `mcp` Python
SDK** (`mcp.ClientSession` running `mcp.client.stdio.stdio_client`), not a
hand-rolled JSON-RPC speaker — the SDK owns the protocol framing/handshake;
WS1 owns the process boundary the calls run in, which is what preserves trace
ownership. The SDK is async (anyio) and WS1 is sync, so `McpClient` bridges
the two: the `ClientSession` lives inside one long-running worker coroutine on
a background event-loop thread, and synchronous `call_tool` calls are
marshalled to it over a queue with per-call futures for the result — one
request in flight at a time, matching WS1's single-conversation design. The
public surface is unchanged for callers: `call_tool(name, args) -> dict`,
`initialize()`, `server_version`, `close()`, context-manager use, `McpError`,
`extract_text_content`. A new `McpToolClient` Protocol (`call_tool` +
`server_version` only) is the narrow seam the GitHub read/write tools now
depend on — mirroring the `JiraSource` Protocol seam below.

Each stdio server's *connection* spec — command, args (including the
digest-pinned `github-mcp-server` image), `required_env` — is now data, not
code: `config/mcp.yaml`, one entry per server, loaded by `tools/mcp_config.py`'s
`McpConfig` (mirrors the `models.yaml` resolver pattern — static YAML, loaded
once, no runtime discovery). `McpConfig.build_server_params(name)` returns an
`mcp.StdioServerParameters` with `env=dict(os.environ)` (the full process env
is forwarded so a `docker run -e VAR` picks the secret up from the daemon env
without it ever landing on argv); `McpConfig.require_env(name)` fails fast,
by variable name only, if a server's required env var is unset. Only the
*connection* is config — tool schemas and the read/write wrapper classes stay
hand-written in code (see `core/live_tools.py` above); a universal,
config-driven tool wrapper was deliberately not built (it can't be designed
well from a single example server — YAGNI, revisit once a second server
exists). `tools/github_mcp.py`'s `build_github_mcp_client` now sources its
spec from `McpConfig` instead of hardcoded constants, calling
`require_env("github")` in place of the old inline PAT check; the digest-pin
and never-on-argv/never-in-trace properties are unchanged, just relocated
into `config/mcp.yaml`. Secret management is otherwise waived for the POC
(Decision K) — the PAT is visible via `docker inspect` while the server
container runs, and the full host environment is forwarded to the `docker
run` subprocess (now every configured server would receive it, not just
GitHub — worth reconsidering once a second server lands); both are recorded
as accepted POC-scope gaps, not fixed.

**Web UI** (`web/`, `frontend/`, D14) — a thin FastAPI app over the existing
pipeline, built by the main session under normal TDD (not the deep agent).
`web/jira_board.py`'s `GET /api/jira/board` is a plain read adapter over
`tools/jira_source.py`'s `JiraSource` — it groups issues into fixed status
columns and never touches the pipeline, an LLM, the router, or the trace.
`JiraSource` is the D14 "one source, two consumers" split: the agent's
`JiraSearchIssuesStub` read tool and the board endpoint both read the same
canned issue set. That seam now has a real implementation:
`tools/jira_real.py`'s `RealJiraSource` (Jira Cloud REST via `httpx`) is
selected by `build_jira_source` from config — when `use_real_jira` is set
and all four of `jira_base_url` (must be `https`), `jira_email`,
`jira_api_token`, and `jira_project_key` are present, both consumers read
the real site; otherwise (default, or any field missing, or a non-`https`
URL) both fall back to the canned stub. `core/pipeline.py`'s
`build_pipeline(jira_source=...)` and `web/server.py` wire whichever source
`build_jira_source` returns to both the board and the agent tool. The board
surfaces a `JiraError` from a real source as a 502; the agent's
`jira_search_issues` tool turns the same error into a correctable
observation instead of raising. `web/chat.py`'s `POST /api/chat` is the chat surface: `ChatService.send()`
drives `pipeline.process(...)` and then **reloads** the conversation from the
store, because `PipelineResult` only carries the response text and trace id,
not the resulting state or `pending_plan_id` — the reload is how the web layer
learns the turn paused at `AWAITING_INPUT`. When it did, `ChatService` also
loads the `StoredPlan` from the plan store and projects it (frozen dataclass
in, DTO out — no `.save()` call either way) into a plan card the frontend
renders with four explicit affordances (Decision D15): Approve & run, Suggest
changes, Ask a question, Cancel. `ChatRequest.intent` carries a typed
`ApprovalIntent` (a garbage value is a 422, never coerced toward approval);
Approve/Cancel act immediately, while Suggest changes/Ask focus the composer
so the next free-text message carries that intent — and a free-text message
typed during a pause with **no** explicit intent set defaults to a refinement,
never a silent approval (closing the 2026-07-13 "any message approves"
footgun at the UI). Like the board endpoint, the chat endpoint is a pure reader of
state — it never constructs a trace or opens the write gate itself; all of
that still happens inside `pipeline.process`. `web/app.py`'s `create_app` is a
pure, settings-free factory (wires CORS for local Vite development, mounts the
board + chat routers, serves the built `frontend/` single-page app at `/` when
present) so unit tests can build an app without touching config or the
filesystem; `web/server.py` is the separate production entrypoint
(`chatbot.web.server:app`) that imports real settings, calls `build_pipeline`,
and constructs the real `ChatService` for `uvicorn` to serve.

**Live progress (D14-c)** — `strategies/base.py`'s `ProgressEvent` +
`ProgressSink` + `emit_progress` are a strategy-agnostic, fire-and-forget
callback seam: `StrategyContext.on_progress` defaults to `None` so every
existing caller (CLI, tests) is unaffected, and `emit_progress` swallows any
callback error so a misbehaving sink can never break or block a turn. The deep
agent emits at the same milestones it already records into the trace (plan
proposed/approved, step started/finished, synthesising, done) — the event
vocabulary mirrors the trace's, it is not a second schema. The react loop and
the fast strategy also emit (`thinking` per reasoning step, `tool_call` per
tool for react; one `thinking` for fast) so no strategy path leaves the UI
blank; deep-agent specialists do not pass `on_progress` into their own
react-loop runs, so a specialist's sub-loop never double-emits against the
lead's own step-level milestones. `web/progress.py`'s `event_to_dict` +
`sse_frame` turn one event into a JSON SSE `data:` frame. `web/chat.py`'s
`ChatService.stream()` bridges the two worlds: `pipeline.process` is
synchronous and blocking, so the turn runs in a daemon worker thread whose
`on_progress` sink pushes events onto a queue; the generator drains that queue
and yields SSE progress frames followed by one final `result` frame (the same
shape `POST /api/chat` returns). `POST /api/chat/stream` shares the chat
route's conversation-id boundary validation. The board's "discuss in chat"
handoff composes a thin reference (issue key/title/url — not an attachment,
not the full ticket body, per Decision D14) into the chat composer and
switches tabs, with both tabs kept mounted so the handoff doesn't lose chat
state. See PHASE_PLAN.md's decision log for an accepted POC-scope residual
risk on the streaming path (no cancellation on client disconnect, no
concurrency cap).

---

## 11. The trace (audit record)

Every request writes exactly one trace (`tracing/`), even on failure, to
`data/traces/<id>.json` with full content in `blobs/`. The structure is defined
authoritatively in `TRACE_SCHEMA.md`. What to know while working in the code:

- Hashes throughout (input, prompt, plan, output, whole-trace) — tamper-evidence.
- Full prompt/output/tool content goes in referenced **blobs**, not inline.
- `actions_taken` is **empty for fast and react, always** — there's an
  acceptance test for it. For the deep agent it is empty too, *unless* a plan
  the human approved authorised a real write (Decision K, §9) — in that case
  it holds one linked `ActionTaken` per write, cross-referenced to the
  `ToolCall` that performed it.
- `execution_events` records every sandboxed run; separate from `actions_taken`.
- The `environment` block (codebase SHA, tool/config/skill versions) is the lineage seam WS2 extends.

---

## 12. Storage and lifetimes

```
data/conversations/<id>.json   state + history + pending_plan_id. Persists.
data/plans/<plan_id>.json      deep agent plans; bridges turns; lead-only.
data/traces/<id>.json (+blobs) write-once audit record per request.
external skills store          USER skills (read-only to the chatbot; outside the
                               source; via source-agnostic interface; see §10).
                               (strategy + org skills are dev-controlled, with the code)
```

Flat JSON for the POC, behind a single store interface, so SQLite can replace it
later (for concurrency) without restructuring.

---

## 13. What this system deliberately does NOT do

- No *unauthorised* writing to real systems — the only write path is the deep
  agent, gated behind a plan the human has already approved (Decision K, §9);
  everything else (fast, react, an unapproved deep-agent plan) stays read-only.
- No autonomous debugging — code iteration is hard-capped (WS2 owns the unbounded version).
- No concurrency — one conversation at a time.
- No real/sensitive data — non-sensitive test data only.
- No authentication, multi-tenancy, or production deployment.
- The interface is swappable (a channel adapter); the front-end is not the point.

These are conscious boundaries, recorded so they read as decisions, not gaps.

---

## 14. Where to start reading the code

For a new developer, in order:
1. `core/pipeline.py` — the whole request flow in one place.
2. `core/router.py` + `core/classifier.py` + `core/state.py` — how routing and classification work.
3. `strategies/base.py` then `strategies/fast/strategy.py` — the simplest strategy end to end.
4. `strategies/react/strategy.py` + `strategies/react/loop.py` — the ReAct loop (adds tools and the step cap).
5. `tracing/schema.py` alongside `TRACE_SCHEMA.md` — what gets recorded.
6. `strategies/deep_agent/` — the most complex part, once the rest makes sense (Phase 4+).

---

*Keep this current. When a component is built or changes shape, update the
relevant section. If this document and the code disagree, that is a bug in one
of them — reconcile before moving on.*
