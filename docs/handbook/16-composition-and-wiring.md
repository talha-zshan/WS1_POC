# 16 — Composition & wiring

> Part V · How it all holds together. Every component in this handbook is assembled in
> one place. This is the payoff chapter — the literal answer to "how do they all
> connect", and why the whole system runs offline in tests.

## The composition root — `build_pipeline`

`chatbot/core/pipeline.py:324`. One function wires the entire object graph from
settings. It is where the abstract seams of [05 — Contracts](05-contracts-and-protocols.md)
get their concrete implementations:

```
build_pipeline(settings, *, llm_client=None, model_resolver=None, pricing=None,
               skill_registry=None, live_external_tools=False, jira_source=None)

  resolver   = model_resolver or ModelResolver.from_file()        # config/models.yaml
  pricing    = pricing or Pricing.from_file()                     # config/pricing.yaml
  client     = llm_client or AnthropicLLMClient(api_key=…)        # the ONE SDK touchpoint
  skills     = skill_registry or SkillRegistry.with_defaults(LocalSkillStore(user_skills_dir))

  router     = Router(RouteClassifier(client, system_default), …) # [07]
  tools      = ToolRegistry(); tools.register(JiraSearchIssuesStub(source=jira_source))

  registry   = StrategyRegistry()
  registry.register(FastStrategy(client, resolver, pricing, skills))          # [08]
  registry.register(ReactStrategy(client, resolver, pricing, skills, tools))  # [08]
  registry.register(DeepAgentStrategy(PlanStore(plans_dir), client, resolver,
                    pricing, skills, tools, action_tools, execution_tools))    # [09]

  return Pipeline(ConversationAgent(ConversationStore(…)), router,
                  Dispatcher(registry), TraceStore(traces_dir), pricing, max_attachment_bytes)
```

Read top to bottom, this *is* the architecture: the model client and config feed the
router and the three strategies; the strategies share one skill registry and tool
registry; the deep agent additionally gets the plan store and (optionally) the write
tools; the pipeline gets the conversation agent, router, dispatcher, and trace store.
Nothing is discovered at runtime — the graph is fixed here.

## The injectable seams (why tests run offline)

The four `None`-defaulted collaborators — `llm_client`, `model_resolver`, `pricing`,
`skill_registry` — are the offline seam. In production they default to the config-driven
resolver/pricing, a real `AnthropicLLMClient`, and a skill registry over the local user-
skill store. In a test, you pass a **`FakeLLMClient`** and the whole orchestration —
router classification, fast/react/deep, plan proposal and execution, tracing — runs
deterministically with **no network call** (`pipeline.py:336`).

## The live-tools toggle

`live_external_tools` (default **`False`**) is the flagship switch (`pipeline.py:385`).
Off, the pipeline is fully offline — no Docker, no PAT, no network — and `action_tools`
/ `execution_tools` stay empty tuples, so the deep agent's `actions_taken` is `[]` even
with the write gate open. On, it wires the real external toolset via
`chatbot/core/live_tools.py`:

```
github_client   = build_github_mcp_client()          # fails fast without the PAT [12]
read tools      = build_live_read_tools(client)      # GitHubReadTool → the registry
action tools    = build_live_action_tools(client)    # the 3 gated GitHub writes → the lead
execution tools = build_live_execution_tools()       # the Docker sandbox → the writer
```

Note the deliberate split in `live_tools.py:42`: the sandbox goes to `execution_tools`
(the writer), the GitHub writes go to `action_tools` (the lead) — the agent that writes
externally never runs generated code, and the agent that runs generated code can never
write ([09 — The deep agent](09-deep-agent.md), K.1 revision). Wiring a write tool grants
nothing until a hash-verified approval opens the gate ([10](10-gated-write-path.md)).

`jira_source` is the other injection point (`pipeline.py:381`): the configured source
(canned stub by default, `RealJiraSource` when set up) is wired to *both* the agent's
Jira read tool and the web board — the D14 "one source, two consumers"
([12](12-tools-mcp-sandbox.md), [15](15-web-ui.md)).

## The test seams, concretely

`tests/helpers.py` and `tests/conftest.py`:

- **`FakeLLMClient`** (`tests/helpers.py`) returns a deterministic `LLMResult` and
  records its last call for assertions. It recognises a classifier call by the router
  rubric prefix and a planning call by the planning prefix (the same prefixes exported
  from `classifier.py` / `planning.py`), so it can return a route or a plan on cue.
  `DEFAULT_PLAN_JSON` is a minimal valid one-step plan, so a wired pipeline's *deep* path
  proposes and executes offline exactly like fast/react.
- **`make_pipeline`** (`tests/conftest.py:28`) is a factory returning `(pipeline, root)`
  rooted at a `tmp_path`, so a test can drive `process` and then read the written trace
  and conversation files off disk. Model ids come from config (never hardcoded), so a
  `models.yaml` change can't silently desync a test constant.

That the entire system has an offline composition is itself an architectural statement:
the seams are real because the fakes prove them.

## The web composition root

`chatbot/web/server.py` is the production entrypoint for the web surface: it imports real
settings, calls `build_pipeline` (honouring `LIVE_EXTERNAL_TOOLS` so a human can drive
the flagship journey through the UI), and constructs the real `ChatService` for uvicorn.
`web/app.py` `create_app` is the settings-free factory for tests
([15 — The web UI](15-web-ui.md)). See [18 — Running WS1](18-running-ws1.md).

---

*Next: [17 — Invariants & safety guarantees](17-invariants-and-safety.md) — the
load-bearing rules this wiring upholds.*
