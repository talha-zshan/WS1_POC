# 04 — The state model

> Part II · Foundations. Two layers of state, one writer each, bridged by a fixed
> table. This is what makes pause-and-resume ([03](03-request-lifecycle.md)) correct
> and every transition auditable.

## Why there are two layers

The Anthropic API is stateless — it forgets everything between calls (PRD §3.7). So
"conversation" is something WS1 *maintains*, and it maintains it at two levels:

- **Conversation state** — the coarse, router-facing status of a conversation
  (IDLE / AWAITING_INPUT / BUSY). This is all the router needs to decide what to do
  with the next message.
- **Deep-agent phase** — the deep agent's fine-grained internal status
  (planning → awaiting_confirmation → executing → synthesising → complete | failed).
  Private to the deep agent; the router never sees it.

The two are not maintained independently — that would invite drift. The phase is the
**single source of truth**, and conversation state is *projected* from it by a fixed
mapping. Nothing is inferred.

## Layer 1 — conversation state (what the router reads)

`ConversationState` (`chatbot/core/state.py:19`):

```
IDLE             free — classify the next message fresh
AWAITING_INPUT   a strategy is paused, needs the user (resume, don't re-classify)
BUSY             a strategy is running, reject new input
```

It lives on the `Conversation` record (`core/conversation.py:20`) alongside history,
`pending_plan_id`, and `active_strategy`. The `Conversation` is a **frozen dataclass**;
every change returns a new copy (`with_state`, `with_active_strategy`,
`with_pending_plan_id` — `conversation.py:36`–`43`).

**Single writer.** Only the `ConversationAgent` (`core/conversation_agent.py:15`)
transitions this state. It is pure plumbing, not an LLM. Its whole job is:

| Method | Transition | Where |
|--------|-----------|-------|
| `begin_strategy` | → BUSY, sets `active_strategy` | `conversation_agent.py:27` |
| `record_response(state=IDLE)` | → IDLE, **clears** `active_strategy` + `pending_plan_id` | `conversation_agent.py:45` |
| `record_response(state=AWAITING_INPUT/BUSY)` | carries `pending_plan_id` forward | `conversation_agent.py:50` |
| `to_idle` | → IDLE, clears both (error-recovery reset) | `conversation_agent.py:52` |

Keeping every write in one class is what lets the router stay dumb (it only *reads*
three values) and makes the state machine auditable — there is exactly one place a
transition can happen.

**The router reads before it acts** (`core/router.py:80`). This is the payoff of the
single-writer design:

```
state == BUSY            → reject immediately (no classification)
state == AWAITING_INPUT  → route back to conversation.active_strategy, is_continuation=True
state == IDLE            → classify a fresh request
```

A continuation carries the conversation's `pending_plan_id` into the decision
(`router.py:100`), which the pipeline threads into `StrategyContext.pending_plan_id`
(`pipeline.py:251`) so the deep agent knows to *resume that plan* rather than propose
a new one.

## Layer 2 — deep-agent phase (private, on the plan)

`DeepAgentPhase` (`core/state.py:25`):

```
planning → awaiting_confirmation → executing → synthesising → complete | failed
```

Written by **only the lead** (the deep-agent strategy), and it lives conceptually on
the plan — the same object the lead alone owns in the plan store
([06 — Stores](06-stores-and-persistence.md)). Fast and ReAct have no phase; they map
directly (running → BUSY, done → IDLE), which the pipeline applies without the table.

## The bridge — a fixed mapping, not inference

`conversation_state_for_phase(phase, *, recoverable=False)` (`core/state.py:43`)
projects a phase onto conversation state through a literal table
(`_PHASE_TO_STATE`, `state.py:34`):

```
planning       → BUSY
executing      → BUSY
synthesising   → BUSY
awaiting_confirmation → AWAITING_INPUT
complete       → IDLE
failed         → AWAITING_INPUT if recoverable else IDLE   ← the only context-dependent case
```

`failed` is the single phase whose projection depends on context: a **recoverable**
execution failure pauses for the user (AWAITING_INPUT, so they can retry/skip/cancel);
a **terminal** planning failure returns to IDLE (nothing to recover). Everything else
is a straight lookup.

## Why this design (the invariant that matters)

```
single writer of conversation state (the conversation agent)
  + single source of truth for phase (the plan, written by the lead)
  + a deterministic mapping between them
  = no state drift; every transition explicit and auditable
```

The router stays a dumb reader of three values; the deep agent's detailed phase stays
private to it; and there is never a moment where two components disagree about "what
state is this conversation in" — because only one of them can write, and the other is
computed. See [17 — Invariants & safety](17-invariants-and-safety.md) for how this is
one of the load-bearing rules the whole audit story rests on.

## How a paused task resumes (the concrete trace)

Putting layers 1 and 2 together, the resume that [03](03-request-lifecycle.md)
sketched is:

1. Turn 1: lead sets phase `awaiting_confirmation` → projects to `AWAITING_INPUT`;
   `record_response` carries `pending_plan_id`; saved.
2. Next message arrives. Router reads `AWAITING_INPUT` → routes back to `deep_agent`,
   `is_continuation=True`, carries `pending_plan_id`. **No re-classification** — the
   message is not treated as a new request.
3. Lead loads that plan by id, verifies its hash, executes. On completion, phase
   `complete` → `IDLE` → `record_response` clears `active_strategy` **and**
   `pending_plan_id`, so the *following* message is a fresh request again.

Step 3's clearing is why `to_idle` (`conversation_agent.py:52`) exists as the
symmetric error-recovery reset: a crash mid-deep-agent must not leave a dangling
`pending_plan_id` that a later fresh request would mistake for a continuation.

---

*Next: [05 — Contracts & Protocols](05-contracts-and-protocols.md) — the exact
interfaces the arrows in [03](03-request-lifecycle.md) cross.*
