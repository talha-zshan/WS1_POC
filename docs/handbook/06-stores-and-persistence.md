# 06 — Stores & persistence

> Part II · Foundations. The four places state lives, who is allowed to touch each,
> and how long it lasts. The stores exist because the API is stateless (PRD §3.7) —
> WS1 holds all continuity itself.

## Why there are stores at all

The Anthropic API forgets everything between calls. "Conversation" and "a plan that
spans turns" only exist because WS1 *stores* them and *replays* the relevant parts
into each call's messages. Four stores, four lifetimes:

```
data/conversations/<id>.json     state + history + pending_plan_id       persists
data/plans/<plan_id>.json        deep-agent plans; bridge turns; lead-only  persists
data/traces/<id>.json (+ blobs/) write-once audit record per request      immutable
external user-skill store        user skills, read fresh per request      read-only to WS1
```

## The shared design (all four)

Every store follows the same three rules, which is what makes them independently
testable seams:

1. **The directory is injected; no application config is imported.** Each store takes
   a `Path` in its constructor (`ConversationStore(conversations_dir)`,
   `PlanStore(plans_dir)`, `TraceStore(traces_dir)`, `LocalSkillStore(root)`). None of
   them reads settings. A test points them at a `tmp_path`.
2. **Flat JSON, one file per entity, behind a narrow interface.** Simple for the POC;
   SQLite can replace any of them behind the same interface later (for concurrency)
   without restructuring callers.
3. **Identifiers are validated before they touch the filesystem.**
   `validate_identifier(id, kind=…)` (`chatbot/identifiers.py`) runs in `_path` on the
   conversation, plan, and trace stores, so a hostile id cannot escape the directory.
   The skill store's equivalent is `user_skill_dir` (below).

## `ConversationStore` — coarse state + history

`chatbot/core/conversation_store.py:19`.

- **Responsibility.** Persist the `Conversation` (state, history, `pending_plan_id`,
  `active_strategy`) as `<conversations_dir>/<id>.json`.
- **Contract.** `get(id) -> Conversation | None`, `get_or_create(id) -> Conversation`
  (a missing conversation is a fresh `IDLE` one, `conversation_store.py:34`),
  `save(conversation)`.
- **Owner / caller.** Only the `ConversationAgent` calls it — and the agent is the
  single writer of conversation state ([04](04-state-model.md)). The pipeline never
  touches the store directly; it goes through the agent.
- **Lifecycle.** Loaded at the top of every `process` (`pipeline.py:110`), saved twice
  per turn (before dispatch and after — [03](03-request-lifecycle.md)). Persists
  across the whole conversation.
- **Serialisation.** Explicit both ways (`_serialise` / `_deserialise`,
  `conversation_store.py:47`) so a field change must be handled on both sides.

## `PlanStore` — the deep agent's ground truth

`chatbot/strategies/deep_agent/plan_store.py:54`.

- **Responsibility.** Persist a `StoredPlan` (`plan_store.py:39`) as
  `<plans_dir>/<plan_id>.json` — the summary, the ordered `StoredStep`s
  (`id / agent / task / required / depends_on`), a `plan_hash`, and a `version`.
- **Contract.** `get(plan_id) -> StoredPlan | None`, `save(plan)`. A file that exists
  but has the wrong shape raises a `ValueError` naming the path
  (`plan_store.py:88`) — an actionable failure, not a bare `KeyError` up the stack.
- **Owner / caller — the strict one.** **Only the lead** reads or writes this store
  (CLAUDE.md §4: "lead owns plan store"). Specialists are stateless and receive their
  context from the lead; they never see the plan store. This is a hard invariant —
  see [17 — Invariants & safety](17-invariants-and-safety.md).
- **Lifecycle — spans two turns.** Turn 1: the lead computes `plan_hash` over the
  plan's content and writes it `status="proposed"`. Turn 2: the lead loads it *by id*
  (not from replayed conversation prose — structured ground truth beats re-reading),
  **re-computes the hash and compares** before doing anything, then executes.
- **The hash is the anti-tamper / anti-replay mechanism.** `plan_hash`
  (`plan_store.py:50`) is recomputed at approval; a mismatch (an on-disk edit between
  proposal and approval, or corruption) halts the turn and the write gate never opens.
  The same check rejects re-running a plan already `status="approved"`, so a write can
  never happen twice. `PlanStatus` is exactly `"proposed" | "approved"`
  (`plan_store.py:25`). This is the concrete mechanism behind "the plan a human
  approved is provably the plan that executes" — see
  [09 — The deep agent](09-deep-agent.md) and
  [10 — The gated write path](10-gated-write-path.md).
- **Note on `StoredPlan` vs the trace's `Plan`.** `StoredPlan` is the deep agent's own
  domain object; the trace has a separate `Plan` (the audit projection). They are
  deliberately distinct — the store is operational, the trace is the record.

## `TraceStore` — write-once audit

`chatbot/tracing/store.py:26`.

- **Responsibility.** Write a finalised `Trace` to `<traces_dir>/<trace_id>.json` and
  its bulk content to the blob paths the trace references
  (`<traces_dir>/blobs/<trace_id>/<name>.json`).
- **Contract.** `write(trace, blobs) -> Path`. **Write-once:** re-writing an existing
  trace raises `FileExistsError` (`store.py:47`) — an audit record is never mutated
  after the fact.
- **Owner / caller.** Only the pipeline, at the end of `process` (`pipeline.py:145`),
  inside a guard so an audit-write failure never crashes the caller or loses the
  already-computed response.
- **Lifecycle.** Written exactly once per request, on every path including failure.
  Immutable thereafter. Blobs live at `traces_dir/blobs/…` so a reader can resolve a
  `blobs/…` ref against `traces_dir` with no extra configuration.
- See [14 — The trace](14-trace.md) for what goes *in* the trace and the hash chain.

## The user-skill store — source-agnostic, read-only

`chatbot/skills/store_interface.py`.

- **Responsibility.** Return a user's personal skill fragments, keyed by `user_id`,
  read fresh at each request.
- **Contract.** The `SkillStore` Protocol is a single method:
  `get_user_skills(user_id) -> tuple[SkillFragment, …]` (`store_interface.py:23`). The
  read path never knows or cares where the data comes from — a future remote source (a
  repo, a database) drops in behind the same Protocol without touching any caller. The
  POC implementation is `LocalSkillStore` over `<root>/<user_id>/*.md`
  (`store_interface.py:42`; Decision A — no Bitbucket dependency).
- **Owner / caller.** The skill registry (and, in react/deep, the on-demand skill
  tool). WS1 only ever *reads* this store; user-skill *ingestion* is a separate
  write-path helper outside the request pipeline (`skills/ingest.py`).
- **The containment guard.** `user_skill_dir(root, user_id)` (`store_interface.py:27`)
  maps `(root, user_id)` to a per-user directory, or **`None`** if the `user_id` is
  empty (which would otherwise resolve to the store root) or escapes the root via
  traversal. This one guard is shared by both the read store and the ingest write
  path, so a hostile or malformed `user_id` can never resolve to the root or outside
  it. See [11 — Skills](11-skills.md).

## Ownership at a glance

| Store | Sole writer | Read by | Lifetime |
|-------|-------------|---------|----------|
| Conversation | `ConversationAgent` | router (via the agent), pipeline | conversation |
| Plan | the **lead** only | the lead only | across turns |
| Trace | the **pipeline** only | offline audit tooling | write-once |
| User-skill | WS1 never writes it (ingest is out-of-band) | skill registry / skill tool | read fresh per request |

The pattern — one writer per store, an injected directory, flat JSON behind a narrow
interface — is what keeps state drift out and lets any store be swapped for SQLite
later without touching a caller.

---

*Next: Part III — [07 — Routing & classification](07-routing.md), where a fresh
request first gets its shape.*
