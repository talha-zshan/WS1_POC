# WS1 Handbook

A comprehensive, reader-facing guide to **what WS1 actually is and how it is built** —
end of Phase 4 (deep agent core), with the system built and green.

This handbook documents the *built system*. It is grounded in and traceable to the
five canonical project docs, which remain the source of truth for decisions and
design intent:

- [`PRD.md`](../../PRD.md) — *what* to build and *why* (requirements + reasoning).
- [`ARCHITECTURE.md`](../ARCHITECTURE.md) — the built system, kept current as code lands.
- [`TRACE_SCHEMA.md`](../TRACE_SCHEMA.md) — the audit record, authoritative.
- [`PHASE_PLAN.md`](../PHASE_PLAN.md) — the phase-by-phase build log + decision log.
- [`CLAUDE.md`](../../CLAUDE.md) — session context + the resolved/deferred decisions.

Where this handbook and the code disagree, the code wins — that is a bug in this
handbook; fix it. Where this handbook and a canonical doc disagree on *intent*, the
canonical doc wins.

---

## How to read this — three paths

**If you are a stakeholder / reviewer** (what was built, and why it matters):
Part I is written for you. Read [01](01-what-is-ws1.md) and
[02](02-big-ideas-and-safety-boundary.md), then skim [17 — Invariants &
safety](17-invariants-and-safety.md) and [21 — Status & roadmap](21-status-and-roadmap.md).

**If you are an engineer** (picking up, extending, or maintaining the system):
read Part I for orientation, then Part II ([03](03-request-lifecycle.md) →
[06](06-stores-and-persistence.md)) which is the load-bearing mental model — the
request spine, the state model, the contracts, and the stores. Then read the
subsystem chapters (Parts III–V) for whatever you are touching. Chapter
[16 — Composition & wiring](16-composition-and-wiring.md) is where it all comes
together; read it once the pieces are familiar.

**If you are an operator** (running or configuring it): Part VI —
[18 — Running WS1](18-running-ws1.md) and
[19 — Configuration & secrets](19-configuration-and-secrets.md). Read
[02](02-big-ideas-and-safety-boundary.md) first for the safety boundary you are
operating within.

---

## Contents

### Part I — Orientation
- [01 — What WS1 is](01-what-is-ws1.md)
- [02 — The big ideas & the safety boundary](02-big-ideas-and-safety-boundary.md)

### Part II — Foundations (the spine, the state, the seams, the stores)
- [03 — How a request flows](03-request-lifecycle.md)
- [04 — The state model](04-state-model.md)
- [05 — Contracts & Protocols](05-contracts-and-protocols.md)
- [06 — Stores & persistence](06-stores-and-persistence.md)

### Part III — The reasoning tiers
- [07 — Routing & classification](07-routing.md)
- [08 — Fast & ReAct](08-fast-and-react.md)
- [09 — The deep agent](09-deep-agent.md)
- [10 — The gated write path](10-gated-write-path.md)

### Part IV — Supporting subsystems
- [11 — Skills](11-skills.md)
- [12 — Tools, MCP & the sandbox](12-tools-mcp-sandbox.md)
- [13 — Models & cost](13-models-and-cost.md)
- [14 — The trace](14-trace.md)
- [15 — The web UI](15-web-ui.md)

### Part V — How it all holds together
- [16 — Composition & wiring](16-composition-and-wiring.md)
- [17 — Invariants & safety guarantees](17-invariants-and-safety.md)

### Part VI — Operations
- [18 — Running WS1](18-running-ws1.md)
- [19 — Configuration & secrets](19-configuration-and-secrets.md)

### Part VII — Reference
- [20 — Decision log (distilled)](20-decision-log.md)
- [21 — Status & roadmap](21-status-and-roadmap.md)

---

*Handbook status: Part I + Part II drafted first for review; Parts III–VII follow.
Each chapter's claims are checked against the source at authoring time.*
