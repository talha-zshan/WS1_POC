# 02 — The big ideas & the safety boundary

> Part I · Orientation. Six design decisions carry most of the system. If you
> understand these, the rest of the handbook is detail hanging off them.

Everything WS1 does is shaped by the three constraints from [01](01-what-is-ws1.md):
understandable fast, auditable for a model-risk reviewer, and cheap to extend and
migrate. These six ideas are how those constraints became architecture.

## 1. A narrow waist: one way in, one way out

The entire system funnels through **two seams**, and almost everything else is an
adapter on one of them:

- **One way in — `pipeline.process(...)`** (`chatbot/core/pipeline.py`). Every
  request, from any surface, enters here. The CLI demos call it; the web `/api/chat`
  endpoint calls it. Nothing above the pipeline knows how the request arrived.
- **One way out — the `LLMClient` Protocol** (`chatbot/models/client.py`). Every LLM
  call in the system goes through this small interface. Only one class,
  `AnthropicLLMClient`, actually touches the Anthropic SDK; strategies depend on the
  Protocol, never the SDK.

**Why this matters:** a narrow waist means new capability is an *adapter at a seam*,
not surgery in the middle. A new front-end is an adapter over `pipeline.process`. A
different model provider is a new `LLMClient` implementation. The reasoning core —
router, strategies, plan store, trace — is untouched by either. This is the single
property that makes WS1 "flexible": it isn't magic, it's that the edges are
quarantined from the core by two contracts. (The web UI in Part IV is the living
proof — a whole second surface that touches nothing it shouldn't.)

## 2. Strategies are plug-and-play, not branching logic

WS1 is a **registry of self-contained strategies**, not a tree of `if/else`. The
dispatcher looks a strategy up by name and calls `strategy.execute(context)`, knowing
nothing about what happens inside. Each strategy is a closed unit that owns its own
**skills, hooks, agents, and model**.

There are exactly **three extension seams**, and every future addition goes through
one of them:

1. **Strategy registry** — add or change a whole strategy.
2. **Tool registry** — add a capability (a file type, an MCP integration, a sandbox).
3. **Agent roster** inside a strategy — add a specialist; the lead delegates by
   *capability, not name*, so a new specialist needs no change to the lead.

Adding a tool doesn't touch strategies; adding a strategy doesn't touch the router;
adding a specialist doesn't touch the lead. Contained change is what lets the trial's
other workstreams grow the system by addition.

## 3. Raw SDK, no framework — because the trace demands owned orchestration

WS1 calls the Anthropic API directly and writes its own orchestration (loops, plan
execution, delegation, state, tracing) in plain Python. **No LangChain, no agent
framework.** This is a deliberate decision (PRD §3.6), and the reason is the audit
story: a model-risk reviewer needs "we call *this* model, with *this* exact prompt,
and handle the response *like this*" — not "the framework does something internally."
A framework hides orchestration inside its abstractions and makes the trace something
you *extract* rather than something you *own*. Owning every call is the whole point.

The cost of this choice is that WS1 builds its own loop and delegation machinery. The
return is that every LLM call, prompt hash, model id, and cost is right there to
record, and that plain-Python orchestration migrates cleanly (WS5's concern).

## 4. Intelligence is distributed and orchestrated, not one monolith

The "chatbot" is an **orchestrator**, not "an LLM." LLM calls happen at specific,
named points — the router classifies, each strategy reasons, each specialist does a
focused task — and everything between (conversation agent, registries, stores,
validation) is plumbing with no reasoning. Distribution is what makes routing
independently testable, models sized per task, and each component auditable on its
own. It is also why the system runs fully offline in tests: swap the one `LLMClient`
for a fake and the entire orchestration exercises without a network call.

## 5. State is explicit, single-writer, and computed — never inferred

The API is stateless; it forgets everything between calls. "Conversation" exists only
because WS1 *stores* history and the plan, and *replays* the relevant parts into each
call. That storage design has two hard rules that prevent state drift:

- **Conversation state** (IDLE / AWAITING_INPUT / BUSY) is written by **only** the
  conversation agent. The router *reads* it before doing anything else — which is
  what lets a paused multi-turn task (a deep-agent plan awaiting approval) resume
  correctly instead of being misread as a fresh request.
- The deep agent's detailed **phase** lives on the plan, written by **only** the
  lead, and conversation state is *computed from it* by a fixed mapping table — the
  phase is the single source of truth, conversation state is its projection.

Single writer + single source of truth + deterministic mapping = every transition is
explicit and auditable. See [04 — The state model](04-state-model.md).

## 6. The safety boundary: read/execute/generate freely, write only under approval

This is the decision a reviewer cares about most. WS1 has four capability levels:

```
read      observe external systems — no changes
execute   run code in a sealed, network-less sandbox to gather info — no changes
generate  produce code/docs/fixes as proposals a human applies — no changes
write     GATED — change a real external system, only the deep agent, only under an
          approved plan (Decision K)
```

The write path is **gated, not open**. Nothing acts on a write unless *two* things
are both true: the trace builder's write gate is open, **and** the tool itself
declares `access_mode="write"` and implements the `ActionTool` contract. Fast and
ReAct never see the gate open. Only the deep agent, and only after a human approved a
plan that named the write, can a write tool fire. Everywhere else, the trace builder
still refuses a write-mode access outright — the read-only invariant is not removed,
only conditionally lifted for the one approved path.

And the approval is bound to *content*, not just a flag: the plan the human saw
carries a content hash, and the lead re-computes and re-checks that hash on the
approving turn before the gate can open. **The plan a human approved is provably the
plan that executes.** See [10 — The gated write path](10-gated-write-path.md).

The trace proves the boundary held either way: `actions_taken` is empty for every
fast/react request and for any deep-agent plan that was never approved; it is
populated *only* when a real, approved write happened, each entry cross-referenced to
the tool call that performed it.

---

## The one boundary that is NOT a cheap change

Everything above makes WS1 easy to extend — new surfaces, new tools, new strategies,
new specialists, a different model provider. There is exactly **one** change that is
*not* a drop-in: crossing from this gated, advisory posture into **unbounded writing
to real systems**. That is a foundational redesign, and it deliberately belongs to
WS2, not WS1. The flexibility stops precisely where safety should make you stop and
decide on purpose.

---

*Next: Part II begins with [03 — How a request flows](03-request-lifecycle.md), the
spine that connects everything these ideas describe.*
