# 11 — Skills

> Part IV · Supporting subsystems. Three tiers of prompt fragments, composed into the
> system prompt — and the one design decision (D10) that says *when* each tier is
> injected and *how*.

## The three tiers, and who controls each

A **skill** is a Markdown fragment with YAML frontmatter (`name` + `version`) and a
body of instruction text (`SkillFragment`, `chatbot/skills/fragment.py:40`). The loader
is strict: a fragment missing frontmatter, name, or version fails fast rather than
contributing an unidentifiable instruction to an audited prompt (`fragment.py:47`). The
name must be a safe single path segment — it becomes a filename and a trace token
(`fragment.py:32`).

The `SkillRegistry` (`chatbot/skills/registry.py:28`) knows where each tier lives:

| Tier | Source | Control | Accessor |
|------|--------|---------|----------|
| **strategy** | ships with code, `strategies/<name>/skills/` | dev-controlled | `strategy_skills(strategy)` |
| **org** | ships with code, `skills/org/` | dev-controlled | `org_skills()` |
| **user** | the source-agnostic `SkillStore` | externally sourced, per `user_id` | `user_skills(user_id)` |

Strategy + org are dev-controlled and ship with the code (org conventions are the
team's for the POC). User skills come from the `SkillStore` Protocol
([06 — Stores](06-stores-and-persistence.md), Decision A — a local store, no Bitbucket).

## Composition — a fixed, hashed order

`compose(strategy, org, user)` (`chatbot/skills/composer.py:24`) assembles the prompt in
one deterministic order — **strategy → org → user** — joining bodies with a blank line
and hashing the result. Two properties make it audit-safe:

- **The hash is the audit anchor.** `resolved_system_prompt_hash = hash_text(composed)`
  (`composer.py:63`) is recorded in the trace's `skills_resolved` block, equal *by
  construction* to the string the model actually received. The trace proves what the
  model was told.
- **Name collisions are resolved and recorded.** A higher tier wins (strategy beats org
  beats user); the loser is dropped from both the prompt and its `SkillRef` list, and
  the drop is recorded in `conflicts_detected` (`composer.py:42`) — the audit shows what
  survived and what was suppressed.

## Injection — *when* and *how* (Decision D10)

This is the crux, and it differs by strategy — the difference is a defining line
between fast and react/deep.

- **Org + strategy tiers are ALWAYS code-injected, unconditionally** — never the
  agent's choice. Their guardrails and instructions must always apply.
- **The user tier's delivery is what varies:**

**Fast — user skills always-on, at compose time.** Fast calls `resolve(strategy,
user_id)` (`registry.py:60`), composing *all three* tiers into the single system
prompt before its one LLM call. Fast is one pure-reasoning call with no second step to
pull anything on demand, so it injects the user's skills always-on and lets the model
use what's relevant.

**React & deep — user skills on-demand, at tool-call time.** They call
`resolve_always_on(strategy)` (`registry.py:68`), which composes only strategy + org —
the user tier is deliberately empty. Instead they carry a `SkillTool`
(`chatbot/tools/skill_tool.py:34`): a READ-only, `user_id`-bound tool the model calls to
**list** the user's skills (name/version/preview) and then **read** a chosen one's full
body. Because these loads are tool calls, "which user skills were used, and when" is
recorded for free in the trace's `tool_calls` block — no schema change.

For the deep agent specifically, the always-on tiers ride on **every** lead and
specialist prompt via `_with_always_on` (`strategies/deep_agent/strategy.py:658`), so
org/strategy guardrails apply to every deep-path call; the `SkillTool` is included in
each specialist's read toolset for on-demand user skills.

## Why fast can't lazy-load (Decision D13)

Lazy loading needs a discover-then-fetch second step that fast structurally lacks —
adding a fetch tool would turn fast into react. So fast's cost scales with the user's
skill count. The natural grain that bounds this: large procedural skills are
react/deep-shaped (already lazy + model-selected), while the small always-relevant
personal-context skills fast actually needs are cheap to always-inject. The agreed
refinement — an optional `description` frontmatter field as a curated discovery index —
is deferred to the next react/deep skill work (D13, [20 — Decision log](20-decision-log.md)).

## Where the router does NOT fit

There is deliberately **no** pre-dispatch or router-level skill selector. The router is
skill-blind (D10, [07 — Routing](07-routing.md)) — it classifies work-shape, not skill
relevance. Relevance is known only once the model engages the request, so react/deep
pull as the need surfaces; nothing pre-selects skills before the model runs.

---

*Next: [12 — Tools, MCP & the sandbox](12-tools-mcp-sandbox.md).*
