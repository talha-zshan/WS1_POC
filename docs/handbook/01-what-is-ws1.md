# 01 — What WS1 is

> Part I · Orientation. Written for anyone — stakeholder, reviewer, or engineer on
> day one. No code here; just the shape of the thing and why it exists.

## In one paragraph

WS1 is a Python chatbot that **routes each request to the right amount of work** —
a fast single-call answer, a tool-using ReAct loop, or a multi-step deep agent that
plans, gets a human's confirmation, and executes through specialist sub-agents. It
can **read** from external systems (Jira, GitHub, files) and **run code in a sealed
sandbox** to check its own suggestions, but it **changes nothing real unless a human
has approved a plan that named the change**. Every single request emits **one
tamper-evident audit trace**. It is a proof-of-concept foundation, not a production
system.

## Why it exists

WS1 is the central artifact of an internal AI trial in a **regulated (bank)
environment**. Its job is to be real enough that every other workstream has something
concrete to build on:

- **WS2** (developer efficiency) builds its tooling on this codebase.
- **WS3** (blueprint) documents these patterns.
- **WS4** (model-risk validation) builds its MRV framework around these traces.
- **WS5** (modernisation) uses this as the migration target.

That context is why WS1 looks the way it does. Three constraints shaped every
decision, and wherever there was a choice they pulled toward the simpler, more
auditable, more modular option:

1. **Understandable in 30 minutes.** A new developer should grasp the whole system
   quickly. (This handbook, and `ARCHITECTURE.md`, are held to that bar.)
2. **Traceable enough for a bank's model-risk reviewer.** Every run must be
   reconstructable from its trace: which model, which exact prompt, which tools, what
   it cost, and — critically — proof it wrote nothing it shouldn't have.
3. **Self-contained enough to extend and migrate cleanly.** Capabilities grow by
   *addition* through registries, never by rewriting what already works — because WS5
   will eventually migrate this codebase to another language.

**The core idea, stated plainly:** a chatbot that does the right amount of work for
each request, can safely run code to check its own suggestions, and *proves on every
run* that it never changed anything it shouldn't have.

## What it does — the three tiers

Every request is classified into one of three execution strategies. The whole system
is organised around picking the cheapest tier that can actually do the job.

| Tier | What it is | Use it when | Example |
|------|-----------|-------------|---------|
| **Fast** | One LLM call, no tools, pure reasoning. | The answer needs no fetching. | "Explain this stack trace." |
| **ReAct** | One agent looping reason → act → observe with tools, until it can answer or hits a hard step cap. | The answer needs fetching, and the path is discovered as it goes. | "What's the status of ticket FOO-123?" |
| **Deep agent** | A *lead* + *specialists* that plans, confirms the plan with the human, then executes across dependent steps. Spans multiple turns. | The task is multi-step with a structure worth planning and approving up front. | "Implement this ticket and open a PR." |

Two questions decide the route: *does it need to fetch anything?* (no → fast) and
*is it worth planning and confirming before acting?* (no → react, yes → deep). See
[07 — Routing](07-routing.md).

## The safety boundary (the part a reviewer cares about most)

WS1 has four capability levels, and the line between the third and fourth is the
whole point:

```
read      observe external systems (Jira, GitHub, repo, files) — no changes
execute   run code in a SEALED, network-less sandbox to gather information — no changes
generate  produce code / docs / fixes as PROPOSALS a human applies — no changes
write     GATED — change a real external system (open a PR), ONLY for the deep agent,
          ONLY under a plan the human has already approved
```

Fast and ReAct are **provably read-only** — there is an acceptance test asserting
their `actions_taken` is always empty. The deep agent is read-only too, *unless* a
human approved a plan that named a write. That single gated path is what turns "the
agent could change things" from a fear into an auditable, human-authorised event.
See [02](02-big-ideas-and-safety-boundary.md) and [10 — The gated write
path](10-gated-write-path.md).

## Current status

Phases 0–4 are **built and green**:

| Phase | What it delivered | Status |
|-------|-------------------|--------|
| 0 | Freeze & scaffold (trace schema frozen first) | Complete |
| 1 | The spine (pipeline, conversation agent, router seam, trace) | Complete |
| 2 | Fast path (fast strategy, three-tier skills, cost/pricing) | Complete |
| 3 | ReAct path (real router classifier, ReAct loop, tools) | Complete |
| 4 | Deep agent core (plan/approve/execute, gated writes, MCP client, sandbox, web UI) | In progress — core built + green |

The Phase 4 flagship path has run **live**: the deep agent took a Jira ticket →
proposed a plan → a human approved it → it executed and opened a **real GitHub pull
request** on a new branch, all recorded in one trace. What remains in Phase 4 is the
polished *showcase run* and the final invariant sweep before phase close. Phases 5–6
(deep-agent depth, journeys & polish) are not started. See
[21 — Status & roadmap](21-status-and-roadmap.md) for the honest "not built yet" list.

## What it deliberately does NOT do

These are conscious boundaries, recorded so they read as decisions, not gaps:

- No unauthorised writing to real systems (the only write path is the gated one above).
- No autonomous debugging — code iteration is hard-capped and always hands back to a human.
- No concurrency — one conversation at a time.
- No real or sensitive data — non-sensitive test data only.
- No authentication, multi-tenancy, or production deployment.
- Not a UI project — the front-end is a swappable channel adapter, not the point.

---

*Next: [02 — The big ideas & the safety boundary](02-big-ideas-and-safety-boundary.md)
— the handful of design decisions that make everything else fall into place.*
