# 09 — The deep agent

> Part III · The reasoning tiers. The only strategy with real internal machinery: a
> *lead* that plans, gets human approval, delegates to *specialists*, and synthesises.
> This is where the walkthrough in [03](03-request-lifecycle.md) happens for real.

`chatbot/strategies/deep_agent/strategy.py:129`, `DeepAgentStrategy`. `execute`
(`strategy.py:162`) branches on one thing: is there a `pending_plan_id`?
`None` → `_propose` (turn 1); set → `_resume` (turn 2). Both first resolve the
always-on skill tiers, which are code-injected into **every** lead and specialist
prompt (D10, `strategy.py:167`; see [11 — Skills](11-skills.md)).

## Turn 1 — `_propose`: plan, validate, persist, pause

`strategy.py:175`:

1. **One lead LLM call** to free-plan (`_lead_call`, `purpose="plan_generation"`), on
   opus (the strategy default). The system prompt (`planning.py:35`) instructs the
   model to return **only** a strict JSON plan assigning each step to a registered
   agent.
2. **The untrusted-output boundary** (`parse_plan_text`, `planning.py:86`). LLM output
   is untrusted at a system boundary, so parsing is *strict*: it tolerates prose/fences
   around the JSON but type-checks every field, and a malformed plan raises
   `ValueError`. On failure the turn records a halted `plan` checkpoint and returns the
   unplannable message — **nothing is stored** (`strategy.py:182`).
3. **Structural validation** (`validate_plan`, `validation/plan.py:47`) — see the
   dedicated section below. A halted checkpoint again stores nothing.
4. **Persist with a content hash.** A `StoredPlan(status="proposed")` is written to the
   plan store with `plan_hash = plan_hash_for(summary, steps)` (`strategy.py:208`,
   `planning.py:146`). The hash covers the plan *content*.
5. **Record + pause.** The plan is projected into the trace's `Plan` block
   (phase `awaiting_confirmation`), a `plan_proposed` progress event fires, and the
   strategy returns `StrategyResult(next_state=AWAITING_INPUT, pending_plan_id=…)`.

## Turn 2 — `_resume`: verify, gate, execute, synthesise

`strategy.py:240`. The continuation message *is* the approval (Decision K.1). Before
anything runs, three guards protect the write path:

- **Plan loads?** A missing plan fails back to IDLE (`_LOST_PLAN_RESPONSE`) rather than
  wedging the conversation in AWAITING_INPUT forever (`strategy.py:243`).
- **Not already approved?** A plan whose status is no longer `"proposed"` is refused —
  a plan resumed twice (e.g. a crash after approval) must **not** re-execute, its
  writes already happened (`strategy.py:251`).
- **Content-hash integrity** (Decision K). `plan_hash_for(...)` is recomputed and
  compared to the stored hash (`strategy.py:259`). A mismatch — an on-disk edit between
  proposal and approval, or a step-less pre-4e file — means we cannot know what was
  approved, so it records a halted checkpoint and **never executes**.

Only past all three does the lead flip the plan to `"approved"` and call the one thing
that authorises writes:

```python
context.trace.open_write_gate()   # strategy.py:287 — the ONE call site in the codebase
```

See [10 — The gated write path](10-gated-write-path.md). Then `_execute_steps`, then
either synthesis (all steps ok) or an honest failure report.

## Execution — dependency order with result threading

`_execute_steps` (`strategy.py:339`) walks the steps in **topological order**
(`_topological_order`, Kahn, `strategy.py:668`) and, for each:

- Skips (marks `not_run`) if a prior required step already failed, or if any dependency
  didn't complete (`strategy.py:345`).
- Resolves the specialist (below), fires `step_started`, and calls `run_specialist`
  with `_task_with_context(step, results)` — **the task text plus the results of the
  steps it depends on** (`strategy.py:695`). This is the lead acting as *context
  broker*: specialists never talk to each other; the lead threads each one exactly the
  slice it needs.
- Records the step result as a blob, fires `step_finished`, and on a **required** step
  failing stops the run (remaining steps → `not_run`, `strategy.py:389`).

Honest failure over silent recovery (Phase 4 scope): a failed required step stops
execution and reports it; re-planning / fix-and-verify is Phase 5.

## How the lead finds the agents it needs (agent resolution)

This is the "how does deep find its agents" question, concretely. It is resolution by
**capability name**, in three moves:

1. **The roster is fixed and validated up front.** A plan step's `agent` must be one of
   `PLAN_AGENT_ROSTER = {"researcher", "writer", "reviewer", "lead"}`
   (`planning.py:26`). `validate_plan` rejects — before storage — any step naming an
   agent outside the registered set (`validation/plan.py:66`). So by execution time,
   every `step.agent` is known-good.
2. **The name maps to a builder.** `_specialist_for(agent, …)` (`strategy.py:490`)
   switches on the name: `researcher`/`reviewer` → `build_researcher`/`build_reviewer`
   with the **read-only** toolset; `writer` → `build_writer` with the **execution**
   (sandbox) toolset; `lead` → a specialist carrying the read tools **plus the injected
   WRITE tools** (the external-action seam). The `else` branch is unreachable —
   validation already halted unknown agents.
3. **The name is also the model key.** `run_specialist` resolves the model via
   `resolver.resolve("deep_agent", agent=specialist.name)` (`agents/base.py:136`) — the
   agent-override level of `models.yaml` (P4-C: specialists run `claude-sonnet-4-6`
   while the lead plans on opus). See [13 — Models & cost](13-models-and-cost.md).

The lead never mentions a specialist by class or import at plan time — it delegates by
capability, so a new specialist is a roster addition, not a change to the lead
([02](02-big-ideas-and-safety-boundary.md), extension seam 3).

## Specialists are structurally scoped (not prompt-scoped)

`chatbot/strategies/deep_agent/agents/base.py`. A `Specialist` (`base.py:44`) is a
frozen name + prompt + **fixed** tool set + step limit. Scoping is enforced at
*construction*, not by asking the model nicely:

- `require_read_only(name, tools)` (`base.py:73`) — the researcher and reviewer refuse
  any non-READ tool. A WRITE/EXECUTE/GENERATE tool in their set is a wiring bug that
  fails loudly at build time.
- `require_execute_only(name, tools)` (`base.py:84`) — the writer (K.1 revision) may
  hold *only* the sandbox. It runs its own generated code to self-verify, but a READ or
  WRITE tool would let generated-then-executed code reach real systems.

So execute and write live in **different agents**: the writer executes (sandbox) but
cannot write; the lead writes (GitHub) but does not run code. That separation is what
keeps `lead_steps_review_gated` sound (below) and is the structural backbone of the
safety story.

## `run_specialist` and correct-by-construction cross-refs

`run_specialist` (`agents/base.py:109`) runs the shared ReAct loop
([08](08-fast-and-react.md)) with the specialist's prompt and tools, then builds the
`AgentInvocation` **here, from the refs the loop returned** (`base.py:169`) — the lead
never hand-assembles refs. Loop outcome `"completed"` maps to invocation `"success"`;
any other outcome is recorded verbatim; a loop-raised failure records an
`outcome="error"` invocation (with empty ref tuples) *before* re-raising, so the
delegation trail shows the specialist was launched and died. See
[14 — The trace](14-trace.md).

## Structural validation — `validate_plan`

`chatbot/validation/plan.py:47`. Content quality is the human approver's judgment;
*structure* is enforced in code before a plan is stored, shown, or run. Six checks
(`plan.py:21`): `plan_non_empty`, `all_steps_reference_registered_agent`,
`unique_step_ids`, `valid_dependencies`, `no_cycles` (iterative colouring,
`plan.py:152`), and `lead_steps_review_gated`. The last is a write-path guard covered
in [10](10-gated-write-path.md): any `lead` (action) step must depend, directly or
transitively, on a **required** `reviewer` step, so execution can never reach an
external write without a review having completed first.

## Two non-halting audit checkpoints on the way out

Before returning, the lead records two audits into the trace (non-halting — the write
already happened; these are the record, not the gate):

- `_audit_actions` (`strategy.py:578`) — the `action` checkpoint: every recorded
  `ActionTaken` must carry a `step_id` belonging to the approved plan. With no writes,
  the result is an explicit `not_applicable` (an auditor can tell "checked, nothing
  written" from "never checked").
- `_audit_cross_refs` (`strategy.py:637`) — runs `validate_cross_refs()` so any dangling
  ref is in the trace before the pipeline finalises it.

---

*Next: [10 — The gated write path](10-gated-write-path.md) — Decision K in full, and
the single point in the whole codebase where a real write is authorised.*
