# 13 — Models & cost

> Part IV · Supporting subsystems. How WS1 picks which model runs where (static,
> config-driven), how it prices every call, and the one seam that makes the whole thing
> provider-swappable.

## Model resolution — three levels, static

`chatbot/models/resolver.py:29`, `ModelResolver`. Resolution walks a fixed hierarchy —
**agent override → strategy default → system default** — and returns a `ModelChoice`
(`resolver.py:21`) carrying both the model id *and where it came from*:

```python
resolve(strategy, agent=None) -> ModelChoice(model_id, source)
  agent override present?   → ModelChoice(…, "agent:<strategy>.<agent>")
  strategy default present? → ModelChoice(…, "strategy:<strategy>")
  otherwise                 → ModelChoice(default, "system_default")
```

The resolver reads `config/models.yaml` (`resolver.py:40`) and **never chooses a model
at runtime** — selection is fixed by config and recorded, with its `source`, in every
LLM call. `system_default` (`resolver.py:47`) is the model the router classifier uses
([07 — Routing](07-routing.md)).

The three-level walk is why the deep agent's model split works with no code change
(Decision P4-C): the lead resolves `deep_agent` → its strategy default (opus); a
specialist resolves `deep_agent` with `agent="researcher"` → the agent-override level
(sonnet, `agents/base.py:136`). Per-agent selection later is a config edit, not a
rewrite ([09 — The deep agent](09-deep-agent.md)).

## Cost — a versioned, fail-fast pricing table

`chatbot/models/pricing.py:24`, `Pricing`. `cost_for(model, input_tokens,
output_tokens)` (`pricing.py:43`) turns usage into a trace `Cost`:

- **Fail-fast on an unpriced model** (`pricing.py:45`): a model with no entry raises
  rather than silently recording zero — an unpriced model is a config gap worth
  noticing.
- **The table is versioned.** `pricing.yaml` carries a `version`, and every recorded
  `Cost` embeds `pricing_table_version` (`pricing.py:56`) alongside the dollar figure —
  so a cost is reproducible from the trace (PRD §15). Pricing keys on the *configured*
  model id (the pricing-table key), never the API-echoed id which may carry a date
  suffix.

## Accumulation across a turn (Decision D6)

The pipeline seeds every trace with `set_cost(zero_cost())` (`pipeline.py:120`), and
every LLM call then uses **`add_cost`** (an accumulator), not `set_cost`. This matters
because react and the deep agent make *many* LLM calls per turn:

- Fast: one `add_cost` onto the zero baseline (`fast/strategy.py:96`).
- React / deep: the loop and the lead each `add_cost` per call; the router's classifier
  cost is `add_cost`-ed by the pipeline before dispatch (`pipeline.py:282`).

So a deep turn's `Cost` is the sum of the classifier call, every specialist LLM call,
and the lead's plan + synthesis calls — all in one trace. See
[14 — The trace](14-trace.md).

## The provider seam — why this is swappable

Every model call in the system goes through the `LLMClient` Protocol
(`chatbot/models/client.py:88`, [05 — Contracts](05-contracts-and-protocols.md)), and
only `AnthropicLLMClient` touches the SDK. Adding a different provider is a new class
implementing `complete` / `complete_with_tools`, plus:

- adding the provider's model ids to `config/models.yaml` and rates to
  `config/pricing.yaml` (both config-driven, no code change), and
- translating the Anthropic wire format the ReAct loop speaks — the tool schema
  (`input_schema`), the `tool_use` / `tool_result` content blocks, and the
  `stop_reason` vocabulary ([08 — Fast & ReAct](08-fast-and-react.md)).

The reasoning core — router, strategies, plan store, trace — is untouched by a provider
swap. That is the payoff of the narrow waist ([02](02-big-ideas-and-safety-boundary.md)):
model provider is quarantined to one file plus config, not woven through the system.

## Config files (not committed here)

`config/models.yaml` and `config/pricing.yaml` hold the model ids, agent overrides, and
per-million-token rates. They are treated as local/environment config and are **not**
part of this documentation set — see [19 — Configuration & secrets](19-configuration-and-secrets.md)
for their shape and the fail-fast behaviour.

---

*Next: [14 — The trace](14-trace.md) — the audit record everything above records into.*
