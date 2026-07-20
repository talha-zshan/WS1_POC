# 05 — Contracts & Protocols

> Part II · Foundations. The exact interfaces every seam in
> [03](03-request-lifecycle.md) crosses. WS1 is built on `typing.Protocol`
> (structural typing) so implementations are swappable and tests inject fakes —
> this chapter is the reference for those contracts and the dataclasses that move
> between them.

Two kinds of seam appear here: **behavioural contracts** (Protocols — "anything with
these methods fits") and **data contracts** (frozen dataclasses that cross a
boundary). Together they are why a fake LLM client and a stub Jira source let the
whole system run offline in tests.

## Behavioural contracts (the Protocols)

### `LLMClient` — the one exit to the model

`chatbot/models/client.py:88`. Every LLM call in the system goes through this; only
`AnthropicLLMClient` implements it against the SDK. Two methods:

```python
complete(*, model, messages, system=None, max_tokens=…) -> LLMResult            # no tools (fast)
complete_with_tools(*, model, messages, tools, system=None, …) -> LLMToolResult # tool turn (react/deep)
```

**Why it matters:** this is the provider seam. A different model provider is a new
class implementing these two methods; strategies never see the SDK. See
[13 — Models & cost](13-models-and-cost.md). Tests pass a `FakeLLMClient` with the
same shape (see [16 — Composition & wiring](16-composition-and-wiring.md)).

### `Strategy` — the plug-and-play execution unit

`chatbot/strategies/base.py:109`. The contract the dispatcher calls and knows nothing
else about:

```python
@property name -> str
execute(context: StrategyContext) -> StrategyResult
```

Fast, ReAct, and the deep agent each implement this. Adding a strategy is registering
one more implementer (`StrategyRegistry`, `core/registries.py:7`) — no change to the
dispatcher (`core/dispatcher.py:16`) or router. A strategy owns its own skills, hooks,
agents, and model; the contract exposes none of that.

### `Tool` and its three write-out subtypes

`chatbot/tools/interface.py:19`. The base `Tool` Protocol every capability implements:

```python
name, description, input_schema (JSON Schema), access_mode, tool_type, source
call(params: dict) -> dict
```

`access_mode` (`interface.py:9`) is the safety-classifying field:
`READ / EXECUTE / GENERATE / WRITE`. Three **`runtime_checkable`** subtypes tell the
ReAct loop what *extra* trace record a tool produces — detected by `isinstance`:

| Subtype | Adds method | Loop records | Where |
|---------|-------------|--------------|-------|
| `ExternalDataTool` | `describe_access(...)` | an `ExternalDataAccess` (which system, how much read) | `interface.py:42` |
| `ExecutionTool` | `describe_execution(...)` | an `ExecutionEvent` (sandbox run, `access_mode="execute"`, `network="none"`) | `interface.py:57` |
| `ActionTool` | `describe_action(...)` | an `ActionTaken` in `actions_taken`, linked to the `ToolCall` | `interface.py:95` |

`ActionTool` is the **only** subtype on which `access_mode="write"` is legal, and even
then the loop will not call it unless the trace builder's write gate is open (Decision
K). This isinstance-based dispatch is the seam that keeps "ran code but changed
nothing" and "changed something real" as separate, machine-checkable trace blocks. See
[10 — The gated write path](10-gated-write-path.md) and [12 — Tools, MCP &
sandbox](12-tools-mcp-sandbox.md).

### `SandboxRunner` and `McpTransport` — injected infrastructure seams

Two more Protocols exist so their real implementations can be faked offline:

- **`SandboxRunner`** (`chatbot/tools/sandbox.py:90`) — the thing that actually runs a
  container. `DockerSandbox` (the `ExecutionTool`) holds a `SandboxRunner`;
  `DockerRunner` is the real Docker implementation, a fake runner is used in tests.
- **`McpTransport`** (`chatbot/tools/mcp_client.py:70`) — the byte channel to an MCP
  server. `McpClient` speaks JSON-RPC over an injected transport; `StdioTransport`
  (`mcp_client.py:195`) is the real subprocess, a fake transport unit-tests the client
  offline.

Both follow the same pattern as `LLMClient`: the *policy* (what to run, what to call)
is WS1 code; the *mechanism* (Docker, a subprocess) is behind a Protocol.

### `ProgressSink` — the fire-and-forget live-progress seam

`chatbot/strategies/base.py:50`, `ProgressSink = Callable[[ProgressEvent], None]`.
Optional (`StrategyContext.on_progress` defaults `None`), so the CLI and tests are
unaffected. Every emitter routes through `emit_progress(sink, event)`
(`base.py:53`), the single choke point that guarantees a raising or slow callback can
**never break or block the run** — a missing sink is a no-op and any exception is
swallowed. See [15 — The web UI](15-web-ui.md) for the SSE bridge on the other end.

## Data contracts (the frozen dataclasses that cross seams)

These are the DTOs that move between the components above. All are frozen.

| Dataclass | Crosses | Key fields | Where |
|-----------|---------|-----------|-------|
| `StrategyContext` | pipeline → strategy | `user_message`, `conversation_history`, `user_id`, `trace` (the builder), `pending_plan_id`, `on_progress` | `base.py:69` |
| `StrategyResult` | strategy → pipeline | `response`, `next_state` (default IDLE), `pending_plan_id` | `base.py:95` |
| `LLMResult` | client → fast strategy | `text`, `model`, `input_tokens`, `output_tokens`, `stop_reason`, `latency_ms` | `client.py:28` |
| `LLMToolResult` | client → react loop | `text`, `tool_uses: tuple[ToolUseBlock,…]`, `model`, token counts, `stop_reason` | `client.py:52` |
| `ToolUseBlock` | inside `LLMToolResult` | `id` (echoed into the tool_result), `name`, `input` | `client.py:39` |
| `LoopResult` | react loop → lead | `text`, `outcome`, `llm_call_refs`, `tool_call_refs`, `execution_event_refs` | `loop.py:90` |
| `AgentInvocation` | lead → trace | `agent`, `purpose`, `step_id`, `outcome`, + the same three ref tuples | `schema.py:147` |
| `StoredPlan` | lead ↔ plan store | `plan_id`, `status`, `summary`, `steps`, `plan_hash`, `version` | `plan_store.py:39` |
| `PipelineResult` | pipeline → caller | `response`, `trace_id` — **and nothing else** | `pipeline.py:66` |
| `ProgressEvent` | strategy → sink | `kind`, `step_id`, `agent`, `detail` | `base.py:20` |

Two of these carry a design decision worth calling out:

**`LoopResult` → `AgentInvocation` is correct-by-construction.** The ReAct loop
returns the exact trace refs it produced (`loop.py:90`), so when the lead builds an
`AgentInvocation` its `llm_call_refs` / `tool_call_refs` / `execution_event_refs`
point at records that provably exist — the lead never hand-assembles refs. (The
singular `llm_call_ref` became a *tuple* `llm_call_refs` under Decision P4-B precisely
because a tool-capable specialist makes multiple LLM calls per invocation —
`schema.py:154`.) See [14 — The trace](14-trace.md).

**`PipelineResult` is deliberately thin** (`pipeline.py:66`): just `response` +
`trace_id`. It does *not* carry the resulting conversation state or `pending_plan_id`.
A caller that needs to know the turn paused (the web layer) must **reload the
conversation from the store** and read its state — see
[15 — The web UI](15-web-ui.md). This keeps the pipeline's return value a pure result,
not a state leak.

## A note on `frozen=True` and mutable fields (Decision D2)

Every dataclass above is `frozen=True`, so the *binding* cannot be reassigned. But
`frozen` does not deep-freeze *contents*: a dict or a builder referenced by a frozen
field can still be mutated in memory. Two deliberate instances:

- `StrategyContext.trace` (`base.py:82`) is a frozen *reference* to a **mutable**
  `TraceBuilder` — that is the point: the strategy records into the builder the
  pipeline owns, and the pipeline finalises it. The reference can't be swapped; the
  builder is meant to accumulate.
- `ToolCall.input_params` and similar dict fields (Decision D2) are accepted as-is:
  the system is single-threaded and single-conversation, and `to_dict()` deep-copies
  on persist, so the written trace and its integrity hash are safe.

This is a conscious posture, not an oversight — recorded as Decision D2 in
[20 — Decision log](20-decision-log.md).

---

*Next: [06 — Stores & persistence](06-stores-and-persistence.md) — where the state
and the plans these contracts carry actually live.*
