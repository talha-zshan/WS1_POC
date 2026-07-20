# 20 — Decision log (distilled)

> Part VII · Reference. The "why" index. Every chapter links back here. This is a
> distilled pointer to the decisions that shaped the built system — the authoritative,
> full-text record lives in [`CLAUDE.md`](../../CLAUDE.md) §6/§7 and
> [`PHASE_PLAN.md`](../PHASE_PLAN.md)'s decision log.

## Foundational decisions (Phases 0–3)

| # | Decision | Chapter |
|---|----------|---------|
| D1 | `StrategyResult.next_state` — strategies can pause (AWAITING_INPUT) or stay BUSY, not just IDLE | [04](04-state-model.md), [05](05-contracts-and-protocols.md) |
| D2 | Frozen dataclasses with mutable dict fields accepted as-is (single-threaded; `to_dict` deep-copies on persist) | [05](05-contracts-and-protocols.md) |
| D3 | `record_llm_call_with_blob` builder ergonomics (auto-refs + blob wiring) | [14](14-trace.md) |
| A | User-skill store is a **local** source behind the source-agnostic interface — no Bitbucket | [06](06-stores-and-persistence.md), [11](11-skills.md) |
| B1 | Strategies receive the `TraceBuilder` via `StrategyContext`; the pipeline stays sole finaliser | [05](05-contracts-and-protocols.md), [14](14-trace.md) |
| C | Thinking **off** on the fast call (latency) | [08](08-fast-and-react.md) |
| E | User skills are **user-scoped**, cross-conversation, read fresh per request | [11](11-skills.md) |
| Cost pricing | `pricing.yaml` — versioned companion to `models.yaml`, fail-fast on unpriced model | [13](13-models-and-cost.md) |
| F/G/H/I | Skill-tier build staging, trace-block population, doc reconciliation, ingest containment guard | [11](11-skills.md), [06](06-stores-and-persistence.md) |
| J | The two-question routing rubric (deterministic pre-checks → Haiku Q1/Q2 → clarify on low confidence); skill-blind | [07](07-routing.md) |
| D10 | How skills are delivered: always-on (fast) vs on-demand skill tool (react/deep); org+strategy always code-injected; router stays skill-blind | [11](11-skills.md) |

## Deep-agent & gated-write decisions (Phase 4)

| # | Decision | Chapter |
|---|----------|---------|
| MCPs | GitHub (read+write) + Jira (read); Confluence dropped | [12](12-tools-mcp-sandbox.md) |
| Container runtime | **Docker** (confirmed) | [12](12-tools-mcp-sandbox.md) |
| P4-A | Specialists are tool-capable mini-agents (scoped ReAct loops), not single-shot | [09](09-deep-agent.md) |
| P4-B | `AgentInvocation.llm_call_refs` amended singular → **tuple** (a specialist makes many LLM calls) — a frozen-schema amendment | [05](05-contracts-and-protocols.md), [14](14-trace.md) |
| P4-C | Model split: lead = opus, specialists = sonnet (via `models.yaml` agent overrides) | [13](13-models-and-cost.md) |
| P4-D | Real Docker sandbox + code execution folded into the flagship journey | [12](12-tools-mcp-sandbox.md) |
| **K** | The **gated external write path**: `AccessMode.WRITE`, the TraceBuilder write gate, `ActionTaken`, guarded by the deep agent's plan-then-approve. Read-only invariant kept for all other paths. Secret management waived for the POC | [10](10-gated-write-path.md) |
| K.1 | GitHub via WS1's **own** stdio/JSON-RPC MCP client (not the SDK connector — trace ownership); turn-2 continuation **is** approval; **2026-07-06 revision** — the writer is execute-scoped and self-verifies in the sandbox, the lead holds the GitHub writes (execute and write in different agents) | [09](09-deep-agent.md), [10](10-gated-write-path.md), [12](12-tools-mcp-sandbox.md) |
| D12 | Flagship writes to **this** repo — a new branch + PR; a human merge is a second gate. Simple gating e2e + a separate showcase run | [10](10-gated-write-path.md), [21](21-status-and-roadmap.md) |

## Two accepted residual risks (write path, POC scope)

1. **Shape, not content.** The plan-hash and review-gate check the plan's shape, not
   whether the approved step text matches the concrete write parameters at execution.
2. **Ordering, not verdict.** The review gate guarantees a required reviewer step *ran*
   before a write — it does not check the reviewer's *verdict* was "approve".

See [10 — The gated write path](10-gated-write-path.md) and
[17 — Invariants & safety](17-invariants-and-safety.md).

## Deferred (decided later — see [21 — Status & roadmap](21-status-and-roadmap.md))

| # | What it is | Trigger to revisit |
|---|-----------|--------------------|
| D4 | Trace-invariant enforcement in code (`__post_init__` guards for access_mode/network/cross-refs) | the Phase-4 close sweep |
| D5 | `Environment.model_config_version` not populated | before any external deploy |
| D6 | Multi-call cost accumulation — **done** (`add_cost`) | resolved in Phase 3 |
| D7 | No max input-length cap on `process` | before any external deploy |
| D8 | Trace/blob dirs hold raw user content — access control | before any external deploy |
| D9 | Cache tokens ignored in cost | if prompt caching is enabled |
| D11 | Cross-strategy escalation mid-run (react → deep) left out of POC | post-POC hardening |
| D13 | Skill-discovery `description` frontmatter index (+ fast user-skill bloat) | next react/deep skill work |
| D14 | The web UI (chat + Jira board + live SSE progress) — **built** | resolved in Phase 4 |

Open policy question **Q1** (user self-authoring of skills) is operational, not a build
blocker — the POC proves loading either way.

---

*Next: [21 — Status & roadmap](21-status-and-roadmap.md).*
