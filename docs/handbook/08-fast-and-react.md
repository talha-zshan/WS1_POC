# 08 — Fast & ReAct

> Part III · The reasoning tiers. The two simpler strategies, and the ReAct loop that
> backs both react *and* the deep agent's specialists.

## Fast — one call, no tools

`chatbot/strategies/fast/strategy.py:36`. The whole strategy is one `execute`
(`fast/strategy.py:54`):

1. **Resolve the model** (config-driven, [13](13-models-and-cost.md)):
   `self._resolver.resolve(self.name)`.
2. **Compose the system prompt** from all three skill tiers and record what was
   resolved: `self._skills.resolve(self.name, context.user_id)` →
   `context.trace.set_skills_resolved(...)`. Fast is the *only* strategy that injects
   the user tier always-on (it has no second step to pull skills on demand — see
   [11 — Skills](11-skills.md)).
3. **One `complete` call** with the conversation history (`fast/strategy.py:70`) — no
   tools, thinking off (Decision C).
4. **Record** the LLM call + blob (`record_llm_call_with_blob`) and **accumulate cost**
   with `add_cost` (not `set_cost`) onto the pipeline's zero baseline — the same
   accumulator react/deep use (D6, `fast/strategy.py:96`).
5. Return `StrategyResult(response=result.text)` — default `next_state=IDLE`.

One detail that matters for the audit: the recorded `system_prompt_hash` is the
composer's `resolved_system_prompt_hash` (`fast/strategy.py:83`) — equal *by
construction* to the hash of the string actually sent, so the trace can never silently
diverge from what the model was told.

## ReAct — reason, act, observe, until an answer or the cap

`chatbot/strategies/react/strategy.py:36`. React can call tools. The strategy itself is
thin — it resolves the model, composes the prompt, assembles tools, and hands off to
the loop (`react/strategy.py:58`):

- **Skills.** `resolve_always_on(self.name)` composes only the strategy + org tiers
  (`react/strategy.py:65`). User skills are **not** injected; react gets a `SkillTool`
  and pulls them on demand, so each use is a recorded tool call (D10).
- **Tools.** `_assemble_tools` (`react/strategy.py:95`) = the request-scoped `SkillTool`
  plus every tool in the injected registry (e.g. the Jira read tool).
- **Attachments fail honestly.** React is where attachments route, but the POC can't
  process them yet — it returns an explicit failure rather than silently ignoring the
  file (`react/strategy.py:61`).
- **Step limit** defaults to 10 (`react/strategy.py:29`, Decision default).

React has no plan, so it passes `step_id=None` and ignores the ref tuples the loop
returns, keeping only the final text.

## The ReAct loop — the one place WS1 iterates over tools

`chatbot/strategies/react/loop.py`, `run_react_loop`. This loop backs both react and
the deep agent's specialists (Decision P4-A), so it is worth understanding once.

**The hard cap is a real counter, not a prompt** (`loop.py:1`–`8`): iteration is
`range(step_limit)`, so at most `step_limit` LLM calls happen regardless of what the
model asks for. On cap, the partial result gathered so far is returned.

**The shape of one iteration:**

```
1. Call complete_with_tools(messages, tools) → LLMToolResult
2. stop_reason == "max_tokens"       → honest capacity error; done
3. no tool_uses (any other stop)     → return the answer; done
4. for each tool_use block: _run_tool(...) → observation + trace ref
5. append the observations as the next "user" turn; loop
6. steps used == step_limit          → return partial; done  (HARD CAP)
```

The loop speaks the **Anthropic wire format** directly (it owns orchestration, no
framework): tool schemas as `{name, description, input_schema}`, the model's request as
`tool_use` content blocks (`ToolUseBlock.id/name/input`, `client.py:39`), results fed
back as `tool_result` blocks keyed by the same `id`, and it branches on the
`stop_reason` vocabulary (`"tool_use"` / `"max_tokens"`). This is the coupling a
different LLM provider's adapter would translate — see [13](13-models-and-cost.md).

**Tool dispatch and the three record types** (`_run_tool`, `loop.py:326`). The loop
uses `isinstance` against the tool subtypes from
[05 — Contracts](05-contracts-and-protocols.md) to decide what to record:

| Tool is a… | Recorded as | Extra record |
|------------|-------------|--------------|
| `ExecutionTool` | `ExecutionEvent` (not a ToolCall) | `access_mode="execute"`, `network="none"` |
| `ExternalDataTool` | `ToolCall` | + an `ExternalDataAccess` entry |
| `ActionTool` (write) | `ToolCall` | + an `ActionTaken`, linked by the ToolCall ref |
| plain read tool | `ToolCall` | — |

**A tool failure becomes an observation, never an exception** (`loop.py:396`) — one bad
tool call degrades the turn, it doesn't kill it. The model sees the error and can
adjust.

**The write-gate seam lives here** (`loop.py:350`). A WRITE tool is refused *before it
runs* when the gate is closed: no external write, and nothing recorded (the model just
sees "the write gate is closed"). This is the shared choke point behind Decision K —
see [10 — The gated write path](10-gated-write-path.md).

**The loop returns a `LoopResult`** (`loop.py:90`): the text, an `outcome`
(`completed` / `incomplete` / `capacity` / `step_limit`), and the three ref tuples it
recorded — which is what lets the deep agent's lead build a cross-ref-clean
`AgentInvocation` correct by construction ([05](05-contracts-and-protocols.md),
[14](14-trace.md)). Refs are allocated by the *builder*, never a loop-local counter, so
two specialists sharing one trace can't collide.

---

*Next: [09 — The deep agent](09-deep-agent.md) — the lead that plans, gets approval,
and drives this loop across specialists.*
