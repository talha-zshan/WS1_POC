# 21 — Status & roadmap

> Part VII · Reference. The honest "what is and isn't built" — so this handbook can't be
> mistaken for claiming more than the code delivers. The live status of record is
> [`CLAUDE.md`](../../CLAUDE.md) §1 and [`PHASE_PLAN.md`](../PHASE_PLAN.md).

## Phases at a glance

| Phase | Scope | Status |
|-------|-------|--------|
| 0 | Freeze & scaffold (trace schema frozen first) | **Complete** |
| 1 | The spine (pipeline, conversation agent, router seam, trace) | **Complete** |
| 2 | Fast path (fast strategy, three-tier skills, cost/pricing) | **Complete** |
| 3 | ReAct path (real router classifier, ReAct loop, tools) | **Complete** |
| 4 | Deep agent core (plan/approve/execute, gated writes, MCP client, sandbox, web UI) | **In progress** — core built + green |
| 5 | Deep agent depth | Not started |
| 6 | Journeys & polish | Not started |

## What IS built (Phase 4)

- The **deep agent** end to end: free-planning, the untrusted-output parse boundary,
  structural plan validation, hash-gated approval, dependency-ordered execution across
  specialists, and synthesis ([09](09-deep-agent.md)).
- The **gated write path**: the single `open_write_gate()` call site, `ActionTaken`, the
  three GitHub write tools, the path guard, and the review-gate ([10](10-gated-write-path.md)).
- WS1's **own MCP client**, the **Docker sandbox**, and the **Jira source** (canned +
  real) ([12](12-tools-mcp-sandbox.md)).
- The **web UI** (D14): read-only Jira board, chat tab with a plan card + approve, and
  live SSE progress ([15](15-web-ui.md)).
- The **flagship gating e2e has run live, twice**: a Jira ticket → plan → human approval
  → execute → a **real GitHub PR** on a new branch, all in one trace (Decision D12).

## What is NOT built yet

Stated plainly so nothing here overclaims:

- **The polished showcase run.** The gating e2e passed, but the end-to-end showcase —
  the deep agent implementing a small board ticket through the UI as a demonstrable
  journey — is the remaining Phase 4 milestone.
- **The Phase-4 close sweep.** A full D4 invariant sweep (moving the documented trace
  invariants into `__post_init__` code guards) plus a security-reviewer pass, after
  which a **human confirms** phase close. WS1 never self-promotes a phase.
- **Phase 5 — deep agent depth.** Plan modify/revise and cancel (turn-2 continuation is
  currently treated wholesale as approval); the capped fix-and-verify recovery loop;
  codified workflows exercised; MCP client genericization (config/registry-driven tool
  registration replacing per-integration wiring).
- **Phase 6 — journeys & polish.** The four E2E journeys and hardening.

## Deferred hardening (not POC-blocking)

These are conscious deferrals, each with a revisit trigger (full text in
[20 — Decision log](20-decision-log.md) and `CLAUDE.md` §7):

- **Before any external/real-data deployment:** an input-length cap on `process` (D7);
  access control on the trace/blob directories, which hold raw user content (D8);
  populating `Environment.model_config_version` for full model reproducibility (D5); a
  secret manager and a scoped subprocess environment, replacing the POC PAT waiver
  ([19](19-configuration-and-secrets.md)).
- **Post-POC:** cross-strategy escalation mid-run (react → deep) (D11); prompt-cache
  cost accounting (D9); the skill-discovery `description` frontmatter index (D13).

## The two accepted residual risks in the built write path

Carried forward from [10](10-gated-write-path.md) / [17](17-invariants-and-safety.md), so
they are visible in the status view too:

1. The plan-hash/review-gate guarantee is **shape, not content**.
2. The review gate is **ordering, not verdict**.

Both are acceptable for the POC; closing them is future work.

## The through-line

WS1 set out to be understandable in 30 minutes, traceable for a model-risk reviewer, and
cheap to extend and migrate. Phases 0–4 deliver that: a multi-strategy agent whose every
run emits one tamper-evident trace, whose one write path is human-gated, and whose edges
(surface, model provider, tools) are adapters on a narrow waist rather than surgery in
the core. What remains is depth and polish on top of a foundation that holds.

---

*Back to the [handbook index](README.md).*
