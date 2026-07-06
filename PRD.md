# WS1 — Foundation Chatbot · Product Requirements Document

> **This document is the single source of truth for building WS1.**
> It is self-contained: everything needed to build the system — architecture,
> decisions, the reasoning behind them, scope boundaries, and build order — is
> here. You should not need any other context to build WS1 correctly.
>
> **Read this in full before writing any code.** At the end of each build
> session, update the relevant sections to reflect what was built and any
> decisions that changed.
>
> **Companion document:** `TRACE_SCHEMA.md` defines the trace structure every
> component emits into. It is authoritative for that structure and must be
> frozen before strategy code is written.
>
> **Status:** Design complete, pre-build.
> **Conventions:** Items marked `[OPEN]` are unresolved decisions — do not
> invent values; flag and proceed with what is known. Reasoning is given in
> `WHY:` notes — preserve the reasoning, not just the rule.

---

## 0. How to read this document

The sections build on each other. §1–3 establish what WS1 is and its core
shape. §4–9 define the runtime behaviour (strategies, agents, state, failure).
§10–14 define capabilities, models, skills, tools, and validation. §15 is the
trace. §16 is the directory layout. §17 is the build order. §18 is scope
boundaries. §19 records open decisions. §20 is the glossary.

If you only read three things: §3 (architecture), §6 (state model), and the
build order (§17).

---

## 1. What WS1 is

A Python chatbot that is the central artifact of an internal AI trial in a
regulated (bank) environment. It is **not a production system.** Its job is to
be real enough that every other workstream has something concrete to use:

- WS2 (developer efficiency) builds its tooling on this codebase.
- WS3 (blueprint) documents these patterns.
- WS4 (model-risk validation) builds its MRV framework around these traces.
- WS5 (modernisation) uses this as the migration target.

Three constraints shaped every decision. The system must be **understandable in
30 minutes**, **traceable enough for a bank's model-risk reviewer**, and
**self-contained enough to extend and migrate cleanly.** Wherever there was a
choice, these pulled toward the simpler, more auditable, more modular option.

**The core idea:** a chatbot that does the right amount of work for each
request, can safely run code to check its own suggestions, and proves on every
run that it never changed anything it shouldn't have.

---

## 2. What WS1 is NOT (anti-scope — prevents creep)

- Not a production deployment. No multi-tenancy, no load balancing, no SLAs.
- Not authenticated. No login or access-control layer (a `principal` is assumed/provided).
- Not multi-user concurrent. One conversation at a time, sequential. (See §18.)
- Not writing to any real system. Read + execute only. Writing is WS2. (See §9.)
- Not running on real/sensitive data. Non-sensitive test data only. (See §18.)
- Not a UI project. A minimal interface or API is enough; the front-end is swappable. (See §3.4.)
- Not an autonomous-debugging system. Code iteration is hard-capped. (See §9.3.)

---

## 3. Core architecture

### 3.1 The request pipeline

The system is organised around **conversations** (independent chat threads,
like any chat app). Every request follows one path:

```
user message
  → conversation agent      (owns state + history; talks to the user)
  → router                  (reads state; if free, classifies to a strategy)
  → strategy.execute()      (fast | react | deep_agent — the work happens here)
  → trace written           (one complete audit record)
  → response to user
```

### 3.2 Plug-and-play strategy registry

The system is a **registry of self-contained strategies**, not branching logic.
The router resolves a strategy from the registry; the pipeline calls
`strategy.execute(context)` and nothing else. Each strategy is a closed unit
that owns its own skills, hooks, agents, and model config.

**WHY:** This is the property that serves the whole trial. New strategies,
tools, and agents drop in through registries without touching what already
works. WS3 documents each strategy as a bounded pattern; WS5 migrates one at a
time; capabilities grow by addition, never rewrite.

### 3.3 The three extension seams

Every future addition goes through one of these:

1. **Strategy registry** — add/modify a whole strategy.
2. **Tool registry** — add a capability (file type, MCP, external API, sandbox).
3. **Agent roster** (within a strategy) — add a specialist; the lead delegates by *capability, not name*, so new specialists need no change to the lead.

**The one non-seam:** crossing from read-only into **writing to real systems**
is a foundational change requiring deliberate redesign — not a drop-in. That is
correct, and it is WS2's domain.

### 3.4 The interface is swappable

The conversation agent has two roles that must be kept separate:
- **Interface** (the chat front-end / channel the user types into) — *swappable*. Can later be the bank's existing chatbot via a channel adapter that delivers `message + conversation_id`.
- **State owner** (owns conversation state, history, routing handoff) — *stays in WS1*. This is the orchestration brain; an external chatbot does not have it.

**WHY:** The interface is dumb plumbing; the reasoning lives in the router and
strategies. Keeping them separate means the front-end can be replaced (e.g. with
the bank's RAG chatbot as a channel) without touching the brains. For the POC,
build a minimal interface or API endpoint; design the entry point as a channel
adapter taking `message + conversation_id`.

### 3.5 Where the intelligence lives

The "chatbot" is a Python **orchestrator** — it is not itself "an LLM."
LLM calls happen at specific points: the router (classify), each strategy
(reason/answer), and each specialist (focused task). The conversation agent,
registries, stores, and validation are plumbing — no reasoning. Intelligence is
deliberately *distributed and orchestrated*, not concentrated in one monolith.

**WHY:** Distribution is what makes routing independently testable, models
sized per task, components individually auditable, and pieces swappable.

### 3.6 Implementation: raw Anthropic SDK, NOT an agent framework

**WS1 calls the Anthropic API directly via the SDK and writes its own
orchestration in plain Python. It does NOT use LangChain or any agent
framework.** The SDK provides the model calls and the tool-use protocol; WS1
owns the loops, plan execution, delegation, state handling, and trace emission.

**WHY (this is a deliberate decision, not a default):**
- WS1's whole value is *explicit, auditable, owned* orchestration. A framework hides orchestration inside its abstractions — the opposite of what the MRV story needs ("we call the model here, with this exact prompt, and handle the response like this" beats "the framework does something internally").
- We have already designed the orchestration (plan store, lead→specialist delegation, state machine, plan-then-confirm, failure recovery, trace at every step). A framework provides its *own* version of all of that, which we'd have to fight or abandon our design to fit.
- The trace requirement needs us to own every call: capturing each LLM call, model, prompt hash, exact composed prompt. With raw calls that data is right there; with a framework we'd be extracting it from internals (fragile, often incomplete).
- WS5 migrates this codebase to another language. Explicit calls + plain-Python orchestration migrate far more cleanly than framework-entangled code.
- It is not meaningfully more code: the SDK handles the tool-use protocol; what's left (loop control, plan execution, delegation) is the orchestration we *want* to own.

### 3.7 The API is stateless — WS1 holds all conversational state

The Anthropic API has **no memory between calls**; each call is independent.
"Conversation" is created by WS1 *storing* the history and *replaying the
relevant parts* into each call's `messages`. This is the underlying reason the
stores (§14) exist:

```
the API forgets everything between calls.
  → WS1 stores conversation history    → the conversation store
  → WS1 stores the plan across turns    → the plan store
  → on each call, WS1 replays the relevant context into messages
```

This is the standard chatbot pattern (every chat app does it). It is why the deep
agent loads the plan from the plan store rather than re-deriving it from replayed
context — structured ground truth beats the model re-reading prose. Record this
as the rationale for the entire storage design.

---

## 4. The three strategies

| Strategy | What it is | When | Turns |
|----------|-----------|------|-------|
| **Fast** | One LLM call, no tools. Pure reasoning. | Answerable without fetching anything. | 1 |
| **ReAct** | One agent in a reason-act tool loop. | Needs to fetch/read to answer; path discovered as it goes. | 1 |
| **Deep agent** | A lead + specialist sub-agents; plan-then-confirm. | Multi-step task with dependent steps, structure known up front. | 2+ |

### 4.1 The two distinctions (this is the router's whole logic)

- **Fast vs ReAct — capability.** Does answering require fetching something? No → fast. Yes → react.
- **ReAct vs deep agent — timing.** ReAct decides each step *as it goes*, reacting to results. Deep agent decides the *whole plan up front* because the structure is known before starting.

**WHY ReAct has no plan:** it reasons-and-acts in a loop — it doesn't know it'll
need a second tool call until it sees the first result. No plan is made, so
there is nothing to store. This keeps ReAct simple. (Decide-as-you-go vs
decide-ahead is the cleanest line in the whole design.)

### 4.2 Fast

- One LLM call with the composed system prompt. No tools. Returns immediately.
- Never receives attachments: any request with an attachment routes to react (§12.1), not fast.

### 4.3 ReAct (single-run, Option A)

- One worker agent loops: reason → call a tool → observe → repeat, until it can answer or hits a step limit `[OPEN: step limit, suggest 10]`.
- The loop is internal machinery inside one BUSY period — the router never sees individual tool calls.
- **Single-run:** never pauses mid-loop to ask the user. If it needs more, it finishes; the user's next message is a fresh run (conversation history carries context).
- Pre/post hooks fire around each tool execution.

**WHY single-run:** confines all multi-turn pause/resume complexity to the one
strategy that genuinely needs it (deep agent). Reversible later as a pure
addition if needed.

### 4.4 Deep agent

- A **lead** (the strategy's internal foreman — *not* the router/conversation agent) plus stateless **specialists** (researcher, writer, reviewer, …).
- Uses **plan-then-confirm** (§5). The lead delegates to specialists **by capability, not by hardcoded name** (so new specialists are drop-ins).
- Flagship POC journey is **research-and-report** (Option 3), not codebase modification. (A code-analysis specialist can be added later as a pure addition.)

---

## 5. Plan-then-confirm (deep agent)

### 5.1 The flow

```
TURN 1 — planning
  lead builds a structured plan → saved to plan store (with id + hash)
  → presented to the user for confirmation. Execution does NOT begin.

PLAN NEGOTIATION (may span several turns, loops on AWAITING_INPUT)
  user can: approve | modify | cancel
    modify → lead REVISES the existing plan (does not regenerate) → re-presents
    (each revision bumps version + hash; full trail recorded)

TURN N — execution (after approval)
  load the approved plan from store by id (NOT from conversation memory)
  → execute each step via the right specialist
  → update step status as it goes
  → lead synthesises the final result
```

### 5.2 Why the plan is stored, not remembered

Re-deriving the plan from conversation context risks misremembering, skipping,
or hallucinating completed steps. The stored plan is ground truth. The trace
records a hash per revision and the approved version, so a reviewer can confirm
the executed plan is byte-identical to the one confirmed. **This is the core
anti-hallucination / anti-drift guarantee.**

### 5.3 Why revise (not regenerate) on modify

Regenerating risks unrequested changes (non-determinism). Revising scopes the
change to exactly what the user asked. The plan only moves in the direction the
human pushed it. Cleaner behaviour, cleaner audit trail.

### 5.4 Two planning modes

- **Free-planned** — the lead invents the plan for a novel request. `plan_origin: free_planned`.
- **Codified workflow** — for known tasks, the lead loads a pre-defined workflow (a stored plan in a workflow folder) instead of inventing one. `plan_origin: codified`, `workflow_id` set.

A codified workflow is just a pre-written plan; it runs through the identical
machinery (same store, confirmation, execution, trace). The only change is one
branch in the lead's planning step: *matching workflow? load it : free-plan.*

**WHY codified workflows:** deterministic and pre-reviewable — a stronger MRV
story for repeated tasks. Also the clean WS1/WS2 seam: WS1 proves the
*mechanism* with one simple read-only workflow; WS2 later writes the real
ticket-to-PR workflow into the same slot, no rework. For the POC, the codified
demo workflow is **simple and read-only** (e.g. "summarise open tickets, draft a
Confluence update") — not ticket-to-PR.

---

## 6. The state model (two layers)

### 6.1 Conversation state — what the router reads

Lives on the conversation record. **Written only by the conversation agent**
(single writer). Read by the router. Three values, strategy-agnostic:

| State | Meaning | Router behaviour |
|-------|---------|------------------|
| `IDLE` | Free. | Classify the message fresh — any strategy. |
| `AWAITING_INPUT` | A task is paused, needs the user. | Route the reply back to the waiting strategy — do NOT reclassify. |
| `BUSY` | A task is running. | Hold — no new input accepted. |

**The router reads state FIRST, before classifying.** Classification happens
only in `IDLE`. This is what makes a paused task resume correctly instead of
being mistaken for a new request (e.g. "yes, go ahead" is not reclassified).

### 6.2 Deep agent phase — internal, private

An explicit field on the **plan** (not the conversation), written only by the
lead:

```
planning → awaiting_confirmation → executing → synthesising → complete | failed
```

### 6.3 The bridge: explicit mapping, not inference

Conversation state is computed from the deep agent phase via a **fixed,
written-down mapping table** — the single source of truth is the phase; the
conversation state is its projection. Nothing is inferred or guessed.

```
planning             → BUSY
awaiting_confirmation → AWAITING_INPUT
executing            → BUSY
synthesising         → BUSY
complete             → IDLE
failed (recoverable) → AWAITING_INPUT
failed (terminal)    → IDLE
```

**WHY explicit:** "the system inferred its phase" is a weak MRV statement; "the
lead wrote phase=executing, the table maps that to BUSY" is strong. One source
of truth (phase), deterministically projected — no drift, no two fields to keep
in sync.

**WHY phase lives on the plan, not the conversation:** phase is a deep-agent-only
concept. The conversation holds only the universal three-value state. Fast and
react never have a phase.

### 6.4 Per-message strategy switching

Strategy is a property of the *message*, not the conversation. Every message
arriving in `IDLE` is classified fresh, so one conversation can move fast →
react → deep across turns. Switching is free at `IDLE`; locked during
`AWAITING_INPUT` and `BUSY`. **Cancel always returns to `IDLE`** — the user is
never trapped in a strategy they didn't know existed.

### 6.5 Plan negotiation is a loop on AWAITING_INPUT

While `AWAITING_INPUT` for plan confirmation: `approve` → BUSY (execute);
`modify` → revise → re-present → stay `AWAITING_INPUT`; `cancel` → IDLE. This is
a self-loop — no new state. May span many turns (present on turn 2, approved by
turn 7, etc.).

---

## 7. Agents — four roles, two levels

| Role | Level | Job | Is it an LLM? |
|------|-------|-----|---------------|
| Conversation agent | top | Owns state + history; talks to user; hands to router. | No — plumbing |
| Router | top | Reads state; if IDLE, classifies to a strategy. | Yes — small/cheap model |
| Lead | inside deep agent | Plans, delegates to specialists, synthesises. | Yes |
| Specialists | inside deep agent | Stateless workers: task in, result out. | Yes (one each) |

(Fast has no internal agent — one call. ReAct has one worker agent — the loop.)

**WHY separate conversation from router:** routing becomes testable in isolation
(hand it a fake conversation, assert the route — ten-line tests), and the router
stays deliberately dumb (classify only, never execute).

**WHY "lead" not "coordinator":** avoids colliding with the top-level
routing/conversation roles. The lead is the deep agent's internal foreman, not a
system-wide director.

**Specialists are stateless and never talk to each other.** The lead is the
context broker: it holds the plan and accumulated step results, hands each
specialist exactly the slice it needs (its task + results of steps it depends
on), takes the result back. All plain function calls within one process — no
protocol, no A2A. **Only the lead touches the plan store.**

---

## 8. The failure model

**Shared across all strategies:** no auto-retry anywhere; report failures
honestly (never hallucinate over them); return partial results where they exist;
always produce a complete trace.

| Strategy | On failure |
|----------|-----------|
| Fast | Report, return to `IDLE`. |
| ReAct | Stop, return partial results, report, return to `IDLE`. No auto-retry. |
| Deep agent — plan phase | Report, return to `IDLE` (no plan exists to recover). |
| Deep agent — execution | Preserve plan + context, pause at `AWAITING_INPUT`, offer retry/skip/cancel. |

### 8.1 Deep agent execution recovery (user-driven, unbounded)

When a step fails mid-execution, pause and offer:
- **Retry** — re-run the failed step (e.g. transient issue cleared); plan preserved, resume from that step.
- **Skip** — abandon that step, continue the rest without it; the final output honestly notes what's missing.
- **Cancel** — synthesise from what completed, return to `IDLE`.

Every failure pauses and asks — **no limit, cancel always available.** If
skipping a step causes downstream steps to fail (via `depends_on`), each gets
its own pause, and the message surfaces the cause ("failed because step 2 was
skipped"). The user is the rate limiter; the system only ever reports and waits;
every failure and decision is logged.

**WHY user-driven, not automatic:** the system can't know whether a failed step
is critical or optional, or whether a glitch is worth retrying — the person can.
Auto-retry / auto-replan would mean unbounded, unpredictable behaviour. Every
consequential decision tracing to a human is exactly what MRV wants.

### 8.2 The critical classification rule (for code execution)

A step that **runs and reports failures** (e.g. tests failed) has **SUCCEEDED** —
it did its job and produced a result. Only a step that **could not run** (sandbox
died, malformed command) is a FAILURE. A non-zero exit code is NOT a step
failure. Getting this right is what lets the existing states handle real
software work. (Trace: `completed_with_failures` vs `could_not_run`.)

---

## 9. Capabilities and the scope boundary

### 9.1 Read + execute + generate — never write

WS1 **reads** (Jira, Confluence, repos, files, external APIs), **executes** code
in a sealed sandbox (information-only), and **generates** (code, docs, fixes,
reports). It **never writes** to a real system and **never executes
state-changing code.** Code is produced as a proposal a human applies; tests are
run in a cage to gather information.

(Access modes `read`, `execute`, `write` are defined in `TRACE_SCHEMA.md` §2.
WS1 uses `read` and `execute`; `write` is a WS2 seam, never exercised.)

### 9.2 The sandbox (for `execute`)

- A **real isolated container** (not a subprocess), with resource limits and restricted network.
- **Information-only:** runs tests/lint, reads output, changes nothing real. The repo inside it is a disposable copy.
- **For the POC:** a **single premade Dockerfile** with fixed, known contents — it has exactly the one known test repo's dependencies baked in. WS1 runs the test repo's code in a container from this image and returns the output. **No dynamic dependency resolution, no per-repo images** (that's later/WS2).

**WHY a premade Dockerfile for the POC:** the test repo is known in advance, so
its dependencies are known in advance. A fixed image proves the
execution-and-trace *pattern* (the agent runs code in a container, reads results,
traces it) without the production complexity of arbitrary repos needing arbitrary
libraries. That complexity is deferred with everything else WS2-ish.

**WHY a real container at all (two layers of protection):** the bank's network
perimeter (firewall + internal Artifactory routing) already blocks the open
internet — that handles the *external* threat independent of the sandbox. The
sandbox handles a *different* threat: execution containment (host filesystem,
credentials, resource limits, reach into other internal systems, disposability).
Perimeter = network control; sandbox = execution-containment control; they guard
different things, so both matter. For the POC this is simply: a fixed container,
run the known code, capture output, discard. `[OPEN: container runtime — confirm
with platform team; some banks restrict Docker / require gVisor/Podman.]`

**Note on naming:** the tool generates code and (separately) runs code in the
sandbox. A tool literally named `code_executor` that doesn't execute would be a
confusing audit signal — name the generation and execution capabilities clearly
distinct.

### 9.3 Capped fix-and-verify loop (deep agent, Option 2 default)

A specialist may iterate on a fix internally: change → run tests in sandbox →
check → repeat, up to a **HARD, code-enforced, low cap** `[OPEN: cap, suggest 5]`.
Each iteration is a separate `execution_event` in the trace. On hitting the cap
with tests still failing, it pauses at `AWAITING_INPUT` offering keep-trying /
accept-partial / stop.

- The loop lives **inside one step**, so the state model is unchanged.
- The hard cap is **sacred** — it must be a real counter in code, not a prompt instruction. It is what keeps this from becoming unbounded autonomous debugging (which is WS2).
- It never writes; the human applies any actual change.

### 9.4 MCP and per-user capability

MCP integrations (Jira, Confluence for the POC `[OPEN: confirm which two]`)
self-register into the tool registry, namespaced (`jira.search_issues`).
Read-only in WS1. **Which MCPs a given user/org may use is configuration**, not
code — the same source-agnostic principle as skills (§11.2). The tool registry
holds the available MCP tools; per-user/org config selects which a given request
may use. Adding an MCP is registering it + enabling it in config; no code change.

For the POC, the enabled MCPs are configured directly (Jira + Confluence,
read-only). Per-user MCP scoping rides the same external-store interface as user
skills if/when needed; it is not a separate mechanism.

---

## 10. Model selection

Static, config-driven, **three-level resolution: agent override → strategy
default → system default.** Populated now at the strategy level only; structured
so per-agent is a later config edit, not a code change.

```yaml
# config/models.yaml
default: <model>
strategies:
  fast:  <cheap tier>
  react: <mid tier>
  deep_agent: <top tier>     # later: { default: <model>, agents: { researcher: <model>, ... } }
```

- **No dynamic (runtime) selection.** Model is fixed by config, never chosen at runtime.
- Every LLM call records `model` and `model_source` in the trace.
- The resolution function **must walk all three levels from day one** even though only the strategy level is populated — so per-agent later is a config edit, never a rewrite.

**WHY static:** the router is already one source of non-determinism; a second
(model chosen by judgment) would weaken the audit story. Fixed config means every
model decision is inspectable: this strategy uses this model, here's the config.

**WHY a hierarchy now:** WS1's explicit goal includes demonstrating
cost-appropriate routing — cheap model for simple work, top model for complex.
Per-agent later extends that to "even within a hard task, each sub-step is
right-sized."

---

## 11. Skills

Three tiers, composed into the system prompt in fixed order. Skills are plain
`.md` fragments, version-controlled.

```
1. strategy skills   (baked into each strategy — how it operates)
2. org skills        (organization-wide conventions)
3. user skills       (scoped to an individual user)

composed = strategy + org + user   (later appended after earlier)
conflict rule: if a user skill conflicts with a strategy skill, strategy wins
               (it is structurally required).
```

The requirement is "user-level and org-level skill injection" — both are
satisfied: the registry composes org skills + this user's skills + the
strategy's own skills.

- The trace records which skills from which tier were active + a hash of the resolved system prompt.

**WHY tiers:** satisfies the original user/org-level requirement and makes the
per-user story real — individuals layer their own conventions on top of org
standards and the strategy's behaviour. Static, version-controlled skills are a
stronger MRV story than dynamically assembled ones.

### 11.1 Who controls each tier, and where it lives (dev-controlled vs externally-sourced)

The real axis is not "in source vs out of source" — it is **who owns the content**
and therefore **whether it changes on your release cycle or independently.**

```
DEV-CONTROLLED (you/your team author it; lives WITH the code; version-controlled
by you; changes when you deploy):

  strategy skills   ← in strategies/<name>/skills/. they DEFINE the strategy's
                      behaviour. without them the strategy doesn't work.
  org skills        ← you own org conventions for the POC (confirmed: the team
                      designing WS1 owns them). so they are dev-controlled too,
                      like strategy skills. they live with the code.

EXTERNALLY-SOURCED (changes independently of your release cycle; read at request
time from an external store):

  user skills       ← the only genuinely external content. read from the
                      external store, keyed by user_id.
```

**WHY org skills are dev-controlled here:** org conventions are owned by the team
building WS1 (for the POC). They are not content an outside party adds, so they
behave exactly like strategy skills — authored by you, shipped with the code. (If
ownership of org conventions later moves to an external party such as compliance,
org skills would move to the external store — and because the registry reads
through a store interface (below), that is a config change, not a rewrite.)

### 11.2 The external store and the source-agnostic interface (critical for cheap change)

User skills (and, in production, possibly more) are read from an **external
store**. The single most important build rule here:

> **The registry reads from the store through a clean interface — e.g.
> `store.get_user_skills(user_id)` — NOT by hardcoding a specific source
> (no "clone this exact bitbucket repo and read these files").**

```
the registry asks:   store.get_user_skills(user_id) → list of skill fragments
  it does NOT know or care whether the store is a bitbucket repo, a database,
  or a directory. it just reads through the interface.
```

**WHY this rule is non-negotiable:** it is what makes future change cheap. WS1
only ever lives on the *read* path (it reads skills from the store and composes
them). How skills get *into* the store (the *write* path) is entirely separate
and WS1 never touches it. So changing the contribution method later —
central-authority commits, a self-authoring UI, a reviewed sync — is additive
*write-path* work in front of the store; WS1's read path is unchanged. This only
holds if the read path is source-agnostic from day one. Same principle as the
storage interface (flat files → SQLite) and the channel adapter (§3.4).

**For the POC:** the external store is a **local store** (on-disk, behind the
source-agnostic interface — Decision A, resolved 2026-06-24), pre-populated
manually with test user skills. No Bitbucket dependency. The POC proves the
chatbot correctly *loads and composes* org + user skills and *applies the right
user's content*. An external store (e.g. a repo) remains swappable later via the
same interface (settings already reserve `skills_store_url` /
`skills_store_token`), and leaves self-authoring as a pure addition.

### 11.3 Open policy question (does NOT block the POC build) — `[OPEN: Q1]`

**Can users self-author their skills, or are user-level skills authored centrally
and merely scoped to a user?** This is a model-risk / policy decision, not yet
made.

- If *self-authored*: a future authoring surface (UI/API) plus a **validation
  gate** on what users may write is required (a bank will not let users inject
  arbitrary model instructions unreviewed). That gate is real work + a policy
  call — but it is additive *write-path* code in front of the store; WS1's read
  path is unchanged.
- If *centrally authored, user-scoped*: an admin/central process populates user
  skills in the store; "user-level" means scoped-to-the-user, not written-by-them.

**Why it doesn't block the POC:** either way, WS1 *loads and composes* user-scoped
skills the same way. The POC proves injection works; the contribution flow
(deferred) is where Q1's answer lands. Build the source-agnostic read path now
(§11.2); Q1's answer is additive write-path work later.

---

## 12. Tools

Every tool implements one interface: `name`, `input_schema`, `call(params)`,
`access_mode`. The validation layer checks every call against its schema before
`call()`.

| Tool | What it does | Access mode |
|------|-------------|-------------|
| `file_reader` | Accepts an attachment (≤10 MB, any type), passes it to the model; honest failure if unreadable (§12.1). | read |
| code generator | Produces code as output (never runs it). | (generate) |
| sandbox executor | Runs code in an isolated container (§9.2). | execute |
| `external_api` | Raw HTTP to non-MCP systems (endpoint/method/schema), via credential layer. | read (WS1) |
| MCP tools | Self-register, namespaced; e.g. Jira, Confluence. | read (WS1) |

`external_api` is a distinct tool type from MCP — for systems that have no MCP
server. Keep it as its own type even if the POC demo only exercises MCP; it
satisfies the requirement's "external APIs" literally.

### 12.1 File attachments

**Settled decisions for the POC:**

- **Any request with an attachment routes to ReAct** (never fast). Clean rule: any file involvement → react. (A single-call read of a small file would technically be fast-like, but the crisp "file → react" line is worth more than the marginal efficiency; react with one file-read call is barely more than fast anyway.)
- **Size limit: 10 MB**, enforced at input validation. Files over 10 MB are rejected.
- **No file-type gating.** Accept any type under 10 MB and pass it to the model. The model reads natively what it can (PDF, images, text); formats it can't read are handled by honest failure (below), not by a pre-rejection type list.
- **Unreadable files fail honestly.** If the model genuinely can't use a file (some binary, archive, proprietary format), the strategy reports "I couldn't read this file" — this is *not* a validation rejection, it's the same honest-failure rule as everywhere else (§8). It never pretends a file was read.

So input validation for attachments is just the **10 MB size check** — no type table to maintain. WS1 leans on the model's native file handling and is honest when the model can't cope.

Trace: each attachment recorded by name, size, and hash (content in a blob).

**WHY no type gating:** for the POC the model reads common formats natively, so a
per-format processor table and a supported-types list are unnecessary complexity.
The size cap handles the only real input-validation concern (don't accept a giant
file); honest failure handles the rest. (A production system might add extraction
processors for formats the model can't read natively — that's an additive change,
deferred.)

---

## 13. Validation layer

Checkpoints run in order, all producing **structured results (not exceptions)**,
all logged in the trace, with an explicit `halted` flag distinguishing
"stop execution" from "log and continue."

1. **Input** — well-formed; attachment size ≤ 10 MB (no type gating — §12.1).
2. **Route** — routing decision internally consistent (e.g. an attachment is present → must be react, not fast).
3. **Tool schema** — every tool call checked against its schema before `call()`.
4. **Plan** (deep agent) — every step references a registered agent + available tool; no cycles; non-empty.
5. **Action** — `not_applicable` in WS1 (no writes); the seam exists for WS2.

---

## 14. Storage (three stores, three lifetimes)

```
data/conversations/<conversation_id>.json
  state, history, pending_plan_id, active_strategy. Persists indefinitely.
  New conversation = clean slate. Switching conversations = switching context.

data/plans/<plan_id>.json
  deep agent plans: phase, revisions, per-step status + result refs.
  Bridges deep agent's turns. Only the lead reads/writes this.

data/traces/<trace_id>.json   (+ data/traces/blobs/<trace_id>/...)
  the MRV audit record (per TRACE_SCHEMA.md). Write-once per run.
  Full content (prompts, outputs, tool results) in the blobs/ subfolder.
```

Flat JSON files for the POC. The store modules expose a single
read/write/update interface, so swapping to SQLite later (for concurrency) is a
change behind the interface, not a restructure.

**Separately, the external skills store** (§11.2) holds **user skills** as data
outside the source, read at request time through a **source-agnostic interface**
(`store.get_user_skills(user_id)`). For the POC the store is a **local store**
(Decision A), pre-populated with test user skills. It is read-only from the chatbot's
perspective (the chatbot consumes it; how content gets in is the deferred
contribution flow, gated by Q1 §11.3). Note: strategy and org skills are
dev-controlled and ship with the code (§11.1) — they are *not* in this external
store for the POC.

---

## 15. Tracing

Every request writes exactly one trace, at the end, even on failure. The full
structure, field reference, and invariants are in **`TRACE_SCHEMA.md`** — that
document is authoritative and **must be frozen before strategy code is written.**

Key points the build must honour: hashes throughout (input, prompt, plan,
output, whole-trace); full content in referenced blobs, not inline;
`actions_taken` always empty `[]` in WS1 (machine-checkable proof of
no-writes — there is an acceptance test for this); `execution_events` separate
from `actions_taken`; the `environment` lineage block populated so WS2 extends
without restructuring.

---

## 16. Directory structure

```
ws1/
├── PRD.md                          ← this document
├── docs/
│   ├── TRACE_SCHEMA.md             ← authoritative trace structure (freeze first)
│   └── ARCHITECTURE.md             ← kept current as you build
├── config/
│   ├── settings.py                 ← env, limits, paths (incl. user-skill store config §11.2)
│   └── models.yaml                 ← model selection hierarchy (§10)
├── chatbot/
│   ├── core/
│   │   ├── pipeline.py             ← entry point; orchestrates the flow
│   │   ├── conversation_agent.py   ← owns conversation state + history (single writer)
│   │   ├── router.py               ← reads state; classifies when IDLE
│   │   ├── dispatcher.py           ← resolves strategy from registry
│   │   ├── registries.py           ← strategy + tool registries
│   │   └── state.py                ← conversation states + phase→state mapping table
│   ├── strategies/
│   │   ├── base.py                 ← Strategy interface
│   │   ├── fast/
│   │   │   ├── strategy.py
│   │   │   └── skills/             ← strategy-level skills (.md)
│   │   ├── react/
│   │   │   ├── strategy.py
│   │   │   ├── loop.py
│   │   │   ├── skills/
│   │   │   └── hooks/              ← pre_tool, post_tool
│   │   └── deep_agent/
│   │       ├── strategy.py
│   │       ├── lead.py             ← plans, delegates, synthesises
│   │       ├── plan_store.py       ← read/write/update plans (lead-only)
│   │       ├── workflows/          ← codified workflows (each a folder; §5.4)
│   │       │   └── <workflow_name>/workflow.yaml
│   │       ├── skills/
│   │       ├── hooks/              ← pre_plan, post_step
│   │       └── agents/
│   │           ├── base.py         ← stateless specialist interface
│   │           ├── researcher.py
│   │           ├── writer.py
│   │           └── reviewer.py
│   ├── skills/
│   │   ├── registry.py             ← resolves strategy + org + user skills
│   │   ├── composer.py             ← composes system prompt in fixed order
│   │   ├── store_interface.py      ← source-agnostic store access (§11.2):
│   │   │                              store.get_user_skills(user_id) etc.
│   │   │                              POC impl reads the local store (Decision A)
│   │   └── org/                    ← org skills (DEV-CONTROLLED — you own them,
│   │                                 §11.1 — ship with the code, like strategy
│   │                                 skills. NOT in the external store for the POC.)
│   │       (strategy skills live in strategies/<name>/skills/; user skills live
│   │        in the EXTERNAL store, read via store_interface.py — not committed here.)
│   ├── tools/
│   │   ├── registry.py
│   │   ├── interface.py            ← name, input_schema, call, access_mode
│   │   ├── file_reader.py          ← accepts attachment, passes to model (§12.1)
│   │   ├── code_generator.py       ← produces code (never runs it)
│   │   ├── sandbox.py              ← isolated container executor (§9.2)
│   │   └── external_api.py         ← raw HTTP, non-MCP systems
│   ├── mcp/
│   │   ├── adapter.py              ← self-registers MCP tools into the registry
│   │   ├── jira.py                 ← [OPEN: confirm]
│   │   └── confluence.py           ← [OPEN: confirm]
│   ├── validation/
│   │   ├── input.py
│   │   ├── route.py
│   │   ├── tools.py
│   │   ├── plan.py
│   │   └── action.py               ← not_applicable in WS1 (WS2 seam)
│   ├── models/
│   │   └── resolver.py             ← three-level resolution (§10)
│   └── tracing/
│       ├── schema.py               ← trace dataclasses (mirror TRACE_SCHEMA.md)
│       ├── trace.py                ← build/record/finalise a trace
│       └── store.py                ← write trace + blobs
├── tests/
│   ├── unit/
│   ├── integration/                ← one per routing path
│   └── e2e/                        ← the four journeys (§17.1)
└── data/
    ├── conversations/
    ├── plans/
    └── traces/
        └── blobs/
```

---

## 17. Build order

Strict. Each layer depends on the one before. Write tests alongside each layer,
not at the end (the 85% coverage target is painful to retrofit).

```
 1. docs/TRACE_SCHEMA.md            FREEZE before any strategy code
 2. config/settings.py, models.yaml
 3. tracing/                        schema (mirror the doc), trace object, store + blobs
 4. core/state.py                   the three states + phase→state mapping table
 5. core/registries.py              strategy + tool registries (empty at start)
 6. core/conversation_agent.py      state owner + history (single writer)
 7. core/router.py                  reads state; classifies when IDLE
 8. validation/input.py
 9. skills/                         registry (3 tiers, reads external store §11.1) + composer + first skills
10. models/resolver.py              three-level resolution (only strategy level populated)
11. strategies/fast/                FIRST end-to-end working path
12. validation/route.py
13. tools/                          interface, registry, file_reader, external_api
14. validation/tools.py
15. strategies/react/hooks/         pre_tool, post_tool
16. strategies/react/               loop + tool use + hooks wired in
17. mcp/                            adapter + the two integrations [OPEN]
18. tools/sandbox.py                isolated container executor
19. tools/code_generator.py
20. strategies/deep_agent/plan_store.py
21. strategies/deep_agent/agents/   base + specialists (stateless)
22. strategies/deep_agent/lead.py   plan (free) → confirm → execute → synthesise
23. validation/plan.py
24. deep_agent: plan negotiation    modify→revise→re-present loop (§5.3)
25. deep_agent: failure recovery    retry/skip/cancel at AWAITING_INPUT (§8.1)
26. deep_agent: capped fix-verify   hard-capped loop (§9.3)
27. strategies/deep_agent/workflows/ one simple read-only codified workflow (§5.4)
28. tests/integration/              one per routing path
29. tests/e2e/                      the four journeys (§17.1)
30. docs/ARCHITECTURE.md            final pass; verify 30-min comprehension
```

### 17.1 The four E2E journeys

```
1. FAST            "Why am I getting this error?" (inline trace, reason + advise, no tools)
2. REACT           "What's the status of ticket FOO-123?" (loop: fetch ticket → follow links → answer)
3. DEEP (free)     "Research how our services handle retries, write a comparison"
4. DEEP (codified) "Summarise open FOO tickets, draft a Confluence update" (predefined workflow)
(optional 5)       test-repo: "read repo, run tests, report" — focused sandbox-execution demo
```

---

## 18. Scope boundaries — deferred deliberately (decisions, not gaps)

| Item | Decision |
|------|----------|
| Concurrency | Single conversation at a time, sequential. SQLite is the later path behind the store interface. |
| PII / retention / encryption | Out of scope. **POC uses non-sensitive test data only** (test repo, test tickets, test files). Redaction/encryption/access-control/retention required before any real-data deployment; the trace *schema* is unaffected. |
| Deployment topology | Out of scope. Central vs per-environment is a post-POC infrastructure decision; the architecture is deployment-agnostic. |
| Writing to real systems | WS2's domain. WS1 has the seams (`actions_taken`, `access_mode: write`) but never uses them. |
| Autonomous debugging | WS2's domain. WS1 caps iteration hard (§9.3) and always hands back to a human. |
| User-skill contribution flow | How user skills get *into* the external store (central authority / self-authoring UI + review gate) is operational and gated by Q1 (§11.3). The POC pre-populates the local store manually (Decision A) and proves the chatbot loads/composes correctly. WS1's read path is source-agnostic, so the contribution method is additive write-path work later. |

---

## 19. Open decisions

### 19.1 Resolved (settled in design; reflected throughout this PRD)

| Decision | Resolution |
|----------|-----------|
| Agent framework | **Raw Anthropic SDK, no agent framework (no LangChain)** (§3.6). |
| Org-convention ownership | **The team building WS1 owns it** → org skills are dev-controlled, ship with the code (§11.1). |
| Skill store access | **Source-agnostic interface** (`store.get_user_skills`); POC store is a **local store** (Decision A, §11.2). |
| Sandbox (POC) | **Single premade Dockerfile**, fixed contents, one known test repo (§9.2). |
| Attachments | **Route to react**, **10 MB** size cap, **no type gating**, honest failure if unreadable (§12.1). |
| Conversation state | API is stateless; all state held by WS1 and replayed per call (§3.7). |

### 19.2 Still open (`[OPEN]` — resolve before the affected component; do not invent values)

| # | Decision | Affects | Suggested default | Blocks build? |
|---|----------|---------|-------------------|---------------|
| 1 | Which two MCP integrations | `mcp/`, e2e | Jira, Confluence | no (assumed) |
| 2 | ReAct step limit (max tool-loop iterations) | `strategies/react/loop.py` | 10 | no |
| 3 | Fix-and-verify hard cap | `strategies/deep_agent` (§9.3) | 5 | no |
| 4 | Routing low-confidence action | `router.py` (§6 / §13) | below threshold → ask for clarification | no |
| 5 | Cost pricing-table source/version | `tracing`, `cost` | versioned `models.yaml` companion | no |
| 6 | Container runtime permitted | `tools/sandbox.py` | confirm with platform team (Docker/gVisor/Podman) | no (premade Dockerfile works locally) |
| Q1 | Can users **self-author** skills, or are user skills authored centrally and merely scoped? | contribution flow (§11.3) — write path only | central, user-scoped (with review gate if self-authoring) | **no** — POC proves loading either way |

None of the open items block starting the build. Items 2–5 have safe defaults;
Q1 and item 6 affect production/operational concerns, not the POC's core
patterns.

---

## 20. Glossary

- **Conversation agent** — owns conversation state + history; the user-facing surface; single writer of state; not an LLM.
- **Router** — classifies a message to a strategy when the conversation is IDLE; an LLM call; does not execute.
- **Strategy** — a self-contained execution unit (fast / react / deep_agent) owning its skills, hooks, agents, model config.
- **Lead** — the deep agent's internal foreman: plans, delegates to specialists, synthesises. (Renamed from "coordinator" to avoid confusion with the router.)
- **Specialist** — a stateless sub-agent inside the deep agent; task in, result out.
- **Plan store** — durable store of deep agent plans; bridges turns; only the lead touches it.
- **Conversation state** — IDLE / AWAITING_INPUT / BUSY; on the conversation; read by the router.
- **Phase** — the deep agent's internal stage; on the plan; projected to conversation state via the mapping table.
- **Codified workflow** — a pre-defined, pre-reviewed plan the lead loads instead of inventing.
- **Access mode** — read / execute / write; classifies what an action does to the world (see TRACE_SCHEMA.md §2).
- **Channel adapter** — the swappable entry point delivering `message + conversation_id`; lets an external chatbot be the interface.
- **MRV** — Model Risk Validation; the bank function that reviews/approves the system; the trace is built for it.
- **External skills store** — a location outside the source holding **user skills** as data, read at request time through a **source-agnostic interface** (`store.get_user_skills(user_id)`); POC store is a local store (Decision A, §11.2). Strategy and org skills are NOT here — they are dev-controlled and ship with the code (§11.1).
- **Skill tiers** — strategy (per-strategy, dev-controlled) + org (org-wide, dev-controlled for the POC) + user (per-user, from the external store); composed in that fixed order.
- **Raw SDK** — WS1 calls the Anthropic API directly and writes its own orchestration in plain Python; no agent framework (§3.6).
- **Stateless API** — the API has no memory between calls; WS1 stores conversation/plan state and replays the relevant context into each call (§3.7).

---

*Living document. Update at the end of every build session. If something here is
wrong, fix it here first, then in the code. Models, integrations, and the
specific journeys named are illustrative and subject to change.*
