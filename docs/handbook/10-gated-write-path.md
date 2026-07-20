# 10 — The gated write path

> Part III · The reasoning tiers. Decision K, in full. WS1 is read-only everywhere
> except one narrow, human-authorised path. This chapter is that path — and the single
> point in the whole codebase where a real write is switched on.

## The rule: two locks, both must be open

Nothing writes to a real system unless **both** are true (ARCHITECTURE §9):

1. The trace builder's **write gate is open** (`write_gate_open`,
   `chatbot/tracing/trace.py:224`), and
2. the tool itself is an **`ActionTool`** declaring `access_mode="write"`
   ([05](05-contracts-and-protocols.md), `tools/interface.py:95`).

Fast and ReAct never see the gate open. Only the deep agent, and only after a human
approved a plan that named the write, can a write tool fire. Everywhere else the read-
only invariant is not removed — it is *conditionally lifted* for the one approved path.

## The one call site

There is exactly **one** call to `open_write_gate()` in the entire codebase:

```python
# chatbot/strategies/deep_agent/strategy.py:287  (inside _resume, turn 2)
context.trace.open_write_gate()
```

And it is reached only *after* the three turn-2 guards from
[09 — The deep agent](09-deep-agent.md) all pass — the plan loaded, was still
`"proposed"`, and **re-hashed to the value the human saw**. The gate opens after the
hash-verified plan flips to `"approved"`, and it lasts for this one request's builder
only (`trace.py:182`, closed at construction). This is the concrete mechanism behind
"the human approves, then the agent acts": approval is not a flag, it is tied to the
exact content the human saw.

## The gate enforced in the trace builder

The builder refuses to *record* a write while the gate is closed — three guard sites,
so a write can't slip in through any of the write-shaped records
(`chatbot/tracing/trace.py`):

| Method | Guard | Line |
|--------|-------|------|
| `record_tool_call` | refuses `access_mode=="write"` unless the gate is open | `trace.py:355` |
| `record_external_data_access` | same refusal | `trace.py:385` |
| `record_action` | an `ActionTaken` *must* be `access_mode="write"` **and** the gate open | `trace.py:393` |

The comparison is `access_mode.lower() == "write"` so a `"WRITE"`/`"Write"` casing
can't slip past (`trace.py:355`). Because the guard lives in the builder — which every
strategy records through — the read-only proof is enforced centrally, not
tool-by-tool.

## The gate enforced in the loop

The loop refuses to even *call* a write tool with the gate closed, before any side
effect (`chatbot/strategies/react/loop.py:350`, `_run_tool`):

```
if tool.access_mode is AccessMode.WRITE and not builder.write_gate_open:
    → observation {"error": "the write gate is closed; no write was performed"}
    → no ToolCall, no ActionTaken, no external call   (the model just sees the error)
```

On a *successful* write with the gate open, the loop records both the `ToolCall` and an
`ActionTaken` (`loop.py:448`), cross-linked by the ToolCall's ref — so every real write
has a linked audit record, and `validate_cross_refs()` checks the link resolves.

## Two more guards narrowing the path

Beyond the gate, two code guards constrain *what* a write can be:

- **Review-gating the plan** (`validation/plan.py:101`, `lead_steps_review_gated`).
  Before a plan is ever stored, any `lead` (action) step must depend — directly or
  transitively — on a **required** `reviewer` step. An optional reviewer is no gate (its
  failure wouldn't stop the run). So execution structurally cannot reach an external
  write without a review having completed first. See [09](09-deep-agent.md).
- **No push to a protected branch** (`tools/github_write_tool.py:316`).
  `GitHubPushFilesTool` refuses in code to push to `main`/`master`
  (`_PROTECTED_PUSH_BRANCHES`, `github_write_tool.py:37`) — the agent can only push to a
  new branch and open a PR, so a **human merge** stays a second gate on top of the
  plan-approval gate (Decision D12). A code guard, not server-side branch protection,
  because the POC repo may not have it set.
- **Path guard on pushed files** (`validation/paths.py:24`, `check_relative_path`).
  The writer's generated file paths are UNVALIDATED by contract, so `GitHubPushFilesTool`
  routes every path through this strict textual guard (`github_write_tool.py:332`)
  before any MCP call. It rejects absolute/traversal/backslash/drive/home paths and the
  entire Unicode Cc/Cf control+format space — a zero-width space or RTL override is
  invisible in a PR diff and could spoof what a reviewer approves, so it is treated as
  an attack, not a filename. See [12 — Tools, MCP & sandbox](12-tools-mcp-sandbox.md).

## What the trace proves

`actions_taken` is the machine-checkable record of everything WS1 changed outside
itself:

- **Empty for every fast and react request** — there is an acceptance test for it.
- **Empty for any deep-agent plan that was never approved** — the gate never opened.
- **Populated only when a real, approved write happened**, each entry cross-referenced
  to the `ToolCall` that performed it, and (via `_audit_actions`, [09](09-deep-agent.md))
  checked to carry a `step_id` belonging to the approved plan.

See [14 — The trace](14-trace.md) and [17 — Invariants & safety](17-invariants-and-safety.md).

## Two accepted residual risks (POC scope)

Recorded honestly in [20 — Decision log](20-decision-log.md), not hidden:

1. **Shape, not content.** The plan-hash and review-gate check the plan's *shape* — that
   an approved, review-gated plan is what runs — not whether the approved step *text*
   matches the concrete write *parameters* chosen at execution time.
2. **Ordering, not verdict.** The review gate is an ordering/audit guarantee (a required
   reviewer step ran before the write) — it does not check that the reviewer's verdict
   was actually "approve" rather than merely having run.

Both are conscious POC-scope gaps; closing them (content-level approval binding,
verdict enforcement) is future work.

---

*Next: Part IV — [11 — Skills](11-skills.md), the first of the supporting subsystems.*
