# 03 — How a request flows

> Part II · Foundations. This is the **spine** — the single path every request
> takes, and the chapter that connects everything else. Read it first; the rest of
> the handbook is the collaborators named here, each in its own chapter.

Everything enters through **one method**: `Pipeline.process(...)`
(`chatbot/core/pipeline.py:100`). It takes `message + conversation_id`
(+ `principal`, `attachments`, `channel`, `on_progress`), which is what makes the
front-end a swappable channel adapter (PRD §3.4). The CLI demos call it; the web
`/api/chat` endpoint calls it; nothing above it knows how the request arrived.

## The path, in order

`process` does two things: it **owns the trace** for the whole request, and it calls
`_run` inside a top-level `try/except` so a trace is written on *every* path — success
or crash. Here is the exact sequence (`pipeline.py:100`–`274`):

```
process(message, conversation_id, principal, attachments, channel, on_progress)
 │
 1. conversation = agent.load(conversation_id)            core/conversation_agent.py:19
 2. builder = TraceBuilder.start(...)                     tracing/trace.py  ← trace owned here
 3. builder.set_cost(zero_cost())                         default; a strategy may override
 │   ── everything below runs inside try/except ──
 4. validate_input(message, attachments, ...)             validation/input.py
 │      halted?  → failure Outcome, return the reason      (no strategy runs)
 5. conversation = agent.record_user_message(...)         appends the user Message
 6. decision = router.route(conversation, ...)            core/router.py:73  ← reads STATE first
 7. builder.set_routing(...) ; record classifier cost     Routing block + Haiku cost (D6)
 │      not accepted (BUSY)?    → "rejected" Outcome, busy reply
 │      route_label==clarification? → reply, stay IDLE, no strategy
 8. validate_route(strategy_name, ...)                    validation/route.py
 │      halted?  → failure Outcome, return the reason
 9. conversation = agent.begin_strategy(conversation, name)   → BUSY + active_strategy
10. agent.save(conversation)                              persist user msg + BUSY BEFORE dispatch
11. context = StrategyContext(... trace=builder,          strategies/base.py:69
        pending_plan_id, on_progress ...)
12. result = dispatcher.dispatch(name, context)           core/dispatcher.py:20  → strategy.execute
13. conversation = agent.record_response(result.response,
        state=result.next_state,
        pending_plan_id=result.pending_plan_id)           applies the strategy's state change
14. agent.save(conversation)
15. builder.set_outcome(success, ...)
 │   ── end try ──
16. trace = builder.finalise() ; trace_store.write(...)   guarded: an audit-write failure
        return PipelineResult(response, trace_id)         never crashes the caller
```

### The three things worth internalising

**The trace is owned by the pipeline, not the strategy** (`pipeline.py:111`, `144`).
The strategy is *handed* the builder (via `StrategyContext.trace`) and records what
only it knows — LLM calls, cost, resolved skills — but the pipeline is the sole
finaliser and writer. That is why "one trace per request, even on failure" holds from
a single top-level handler (`pipeline.py:127`) instead of being every strategy's
job. Even a strategy that raises leaves a partial trace that still gets persisted.
See [14 — The trace](14-trace.md).

**The router reads state before it does anything else** (`router.py:80`). This is the
hinge of the whole design. If the conversation is `BUSY`, the request is rejected; if
`AWAITING_INPUT`, the message is routed straight back to the waiting strategy with no
classification (that is how a paused deep-agent plan resumes); only if `IDLE` does the
router classify a fresh request. See [04 — The state model](04-state-model.md) and
[07 — Routing](07-routing.md).

**State is persisted twice, deliberately** (`pipeline.py:241` and `262`). The user
message + `BUSY` are saved *before* dispatch (step 10) so a crash mid-strategy cannot
lose the user's message from history; the response + final state are saved *after*
(step 14). The conversation agent is the only writer in both cases — see
[04](04-state-model.md).

### The non-dispatching exits

Not every request reaches a strategy. Four early exits each still write a complete
trace with an honest `Outcome`:

| Exit | Where | Outcome status | Conversation state |
|------|-------|----------------|--------------------|
| Input validation failed | `pipeline.py:170` | `failure` | unchanged (IDLE) |
| Conversation BUSY | `pipeline.py:193` | `rejected` | unchanged (BUSY) |
| Low-confidence → clarification | `pipeline.py:208` | `success` | IDLE (no work began) |
| Route validation failed | `pipeline.py:223` | `failure` | IDLE |

The classifier's Haiku cost is priced into the trace *before* any of these early
returns (`pipeline.py:191`), so a clarification turn still records what it cost (D6).

## The deep-agent walkthrough — the spine touching everything

A fast request runs the path above once and finishes `IDLE`. The deep agent is where
the spine crosses every store, Protocol, and injection point — across **two turns**.
This is the connective-tissue view; each named piece has its own chapter.

**Turn 1 — plan and pause** (conversation starts `IDLE`):

```
process("implement FOO-123 …")
  router.route → IDLE → Haiku classifier → "deep" → strategy "deep_agent"   [07]
  begin_strategy → BUSY, save
  dispatcher.dispatch("deep_agent", context)                                 [09]
    lead makes ONE opus LLM call to free-plan            → recorded in trace  [13,14]
    planning.py parses the untrusted LLM output          (strict boundary)    [09]
    validation/plan.py structurally validates the plan   (agents registered,
        unique ids, acyclic deps, review-gated writes)                        [09,10]
    lead computes plan_hash, writes StoredPlan(status="proposed") to PlanStore [06]
    emit_progress(plan_proposed) → (SSE, if a UI is attached)                 [15]
    returns StrategyResult(next_state=AWAITING_INPUT, pending_plan_id=…)      [05]
  record_response → AWAITING_INPUT, carries pending_plan_id, save             [04]
  trace written                                                              [14]
```

The conversation is now paused on the plan. The web layer, if present, reloads the
conversation, sees `AWAITING_INPUT` + a `pending_plan_id`, loads the `StoredPlan`, and
renders a plan card with an Approve button (see [15 — The web UI](15-web-ui.md)).

**Turn 2 — approve and execute** (conversation is `AWAITING_INPUT`):

```
process("approve")   ← ANY next message is the approval (Decision K.1)
  router.route → AWAITING_INPUT → routes straight back to "deep_agent"        [07]
        (no classification; is_continuation=True, pending_plan_id carried)
  begin_strategy → BUSY, save
  dispatcher.dispatch("deep_agent", context with pending_plan_id)             [09]
    lead loads the StoredPlan from PlanStore by id (not memory)               [06]
    RE-COMPUTES plan_hash, compares to stored → mismatch or already-approved
        halts honestly; the write gate never opens                           [09,10]
    hash verified → open_write_gate()  ← the ONE call site in the codebase    [10]
    for each step in dependency order:                                        [09]
        resolve the named agent from the roster (registered? model override?)
        run_specialist(...) → a scoped ReAct loop (react/loop.py)             [08]
            researcher/reviewer read-scoped; writer execute-scoped (sandbox)  [09,12]
            skills injected: strategy+org always-on; user skills on-demand    [11]
        LoopResult → lead builds an AgentInvocation, cross-refs by construction [14]
        emit_progress(step_started / step_finished)                          [15]
    synthesise: one more lead LLM call → final answer                        [13]
    returns StrategyResult(next_state=IDLE)  ← pending plan cleared          [04,05]
  record_response → IDLE, clears active_strategy + pending_plan_id, save     [04]
  trace written: llm_calls, tool_calls, execution_events, actions_taken      [14]
```

Follow the bracketed chapter numbers to go deeper on any leg. The single most
important property this walkthrough demonstrates: **the plan a human approved is
provably the plan that executed** — the hash check at turn 2 ties approval to the
exact content the human saw, and the write gate opens *only* on a hash-verified
approval. See [10 — The gated write path](10-gated-write-path.md).

---

*Next: [04 — The state model](04-state-model.md) — the two-layer state that makes the
pause-and-resume above correct and auditable.*
