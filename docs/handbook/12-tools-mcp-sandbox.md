# 12 — Tools, MCP & the sandbox

> Part IV · Supporting subsystems. How WS1 reaches the outside world: the tool
> interface, its own MCP client, the GitHub and Jira tools, and the Docker sandbox.
> All of it read-only except the gated GitHub writes ([10](10-gated-write-path.md)).

## The tool interface (recap)

Every capability implements `Tool` (`chatbot/tools/interface.py:19`): `name`,
`description`, `input_schema` (JSON Schema), `access_mode`, `tool_type`, `source`,
`call`. Three `runtime_checkable` subtypes tell the loop what extra trace record a tool
produces — `ExternalDataTool` → `ExternalDataAccess`, `ExecutionTool` → `ExecutionEvent`,
`ActionTool` → `ActionTaken` ([05](05-contracts-and-protocols.md),
[08](08-fast-and-react.md)). The POC tools:

| Tool | Subtype | access_mode | Purpose |
|------|---------|-------------|---------|
| `SkillTool` | (plain, READ) | read | on-demand user skills ([11](11-skills.md)) |
| `JiraSearchIssuesStub` | `ExternalDataTool` | read | search Jira issues |
| `GitHubReadTool` | `ExternalDataTool` | read | read file contents from a repo |
| `DockerSandbox` | `ExecutionTool` | execute | run code in a sealed container |
| `GitHubWriteTool` | `ActionTool` | write | open an issue |
| `GitHubCreateBranchTool` | `ActionTool` | write | create a branch |
| `GitHubPushFilesTool` | `ActionTool` | write | push files to a branch |
| `GitHubCreatePullRequestTool` | `ActionTool` | write | open a PR |

Tools sit at the **model-to-code boundary**, so each `call` validates the model's
arguments and returns an error dict rather than raising (e.g. `SkillTool.call`,
`skill_tool.py:80`) — the loop's never-raises contract turns any failure into an
observation.

## MCP — WS1's own client (Decision K.1, option b)

`chatbot/tools/mcp_client.py`. WS1 reaches an MCP server (the GitHub MCP server) by
**spawning it as a local subprocess** and speaking newline-delimited JSON-RPC 2.0 over
its stdio — **not** the Anthropic SDK's MCP connector, which would run tools inside the
API and break WS1's ownership of the trace (`mcp_client.py:1`). Owning the client is
what lets every MCP call land in WS1's own `tool_calls` / `actions_taken` blocks.

- **The transport is a Protocol.** `McpTransport` (`mcp_client.py:70`) is injected;
  `StdioTransport` (`mcp_client.py:195`) is the real subprocess, a fake transport
  unit-tests `McpClient` offline.
- **Lifecycle.** `McpClient` (`mcp_client.py:80`) is a context manager. It does the
  handshake — `initialize` → `notifications/initialized` → then `tools/call` — matching
  responses to requests by JSON-RPC id, skipping server notifications. One request in
  flight at a time.
- **Robustness.** Every read is bounded by a timeout (`_READ_TIMEOUT_S`), a line-size
  cap (`_MAX_LINE_CHARS`, ~10 MB), and a skip cap (`mcp_client.py:42`); every
  transport-level failure surfaces as `McpError` with the server's stderr tail folded in
  — so a hung server degrades into an observation rather than wedging the request.
- **The server reports its version** (`server_version`, `mcp_client.py:109`) for the
  trace's `mcp_server_versions` lineage.

### The GitHub client and PAT handling

`chatbot/tools/github_mcp.py:49`, `build_github_mcp_client`. Security-critical details:

- **PAT from the environment, never on argv.** The container reads the PAT from its own
  env via `docker run -e GITHUB_PERSONAL_ACCESS_TOKEN` (`github_mcp.py:46`) — the value
  is never placed on the command line and never logged. A missing PAT raises a
  `RuntimeError` whose message contains no secret (`github_mcp.py:54`).
- **The image is pinned by digest**, not `:latest` (`github_mcp.py:40`) — this container
  receives the PAT, so an unpinned tag would let a repointed image exfiltrate it.
- **`load_pat_from_dotenv`** (`github_mcp.py:20`) lifts the PAT from `.env` into
  `os.environ` only if absent, so a live run started from the web server or a demo
  reaches the container. It runs only on the live-tools path.

Secret management is otherwise **waived for the POC** (Decision K): the PAT is visible
via `docker inspect` while the container runs, and the full host env is forwarded to the
subprocess — recorded as accepted POC-scope gaps, not fixed. See
[19 — Configuration & secrets](19-configuration-and-secrets.md).

## The Jira source — one source, two consumers

`chatbot/tools/jira_source.py`. `JiraSource` (`jira_source.py:39`) is a structural
Protocol with four members (`live`, `search_issues`, `board_issues`, `close`). The D14
"one source, two consumers" split ([15 — The web UI](15-web-ui.md)): the agent's
`JiraSearchIssuesStub` READ tool and the board endpoint depend only on this Protocol, so
the implementation swaps freely:

- `CannedJiraSource` (`jira_source.py:106`) — the offline default, five fixed sample
  issues framed as WS1's own backlog so the showcase targets tasks implementable against
  this repo (`FOO-101` is the recommended target).
- `RealJiraSource` (`chatbot/tools/jira_real.py`) — live Jira Cloud REST via `httpx`,
  selected by `build_jira_source` from config when `use_real_jira` and all four
  connection fields are present; otherwise both consumers fall back to the stub.

A `JiraError` (`jira_source.py:22`) lives on the contract so both consumers handle a
failed read without depending on the concrete real-source module; its message never
carries credentials. The board surfaces it as a 502; the agent tool turns it into a
correctable observation.

## The sandbox — execute, change nothing

`chatbot/tools/sandbox.py`, `DockerSandbox`. The deep agent's execution surface: it
takes a shell command (and optionally a few files), runs them in a disposable Docker
container, and reports what happened. It implements `ExecutionTool`, so the loop records
an `ExecutionEvent`, never a `ToolCall`. Two design rules carry the audit weight:

- **Outcome classification (PRD §8.2).** A run that *happened* is a step **success**
  even on a non-zero exit (`completed_with_failures` — e.g. tests found bugs). Only a
  run that *could not happen* — the sandbox died, timed out, or a malformed request never
  reached Docker — is a step **failure** (`could_not_run`). A non-zero exit is data, not
  a sandbox failure (`sandbox.py:10`).
- **Zero blast radius (invariant 4).** Every event is `access_mode="execute"` with
  `network="none"`; the container runs `--network none` with no added capabilities and a
  process cap, and the TraceBuilder re-asserts execute/none on record (`sandbox.py:18`).

Other guards: a per-file size cap and an output cap (so a runaway generation or a
gigabyte of logs can't OOM the host, `sandbox.py:54`), and `_safe_target`
(`sandbox.py:104`) — the containment guard that rejects empty/absolute/traversal/
control-char filenames so a generated `files` map can't write onto the host (the
filesystem-resolving cousin of `check_relative_path`, [10](10-gated-write-path.md)).
Docker is reached through an injectable `SandboxRunner` (`sandbox.py:90`) so units run
offline; `DockerRunner` is the real implementation. The premade image
(`ws1-sandbox:latest`, built from `sandbox/Dockerfile`) has fixed contents — no dynamic
dependency resolution (PRD §9.2). Generation of the code is a *separate* concern (the
writer specialist's LLM output, [09](09-deep-agent.md)); this module only executes.

## Where new capability plugs in

Adding a tool is registering one more `Tool` in the `ToolRegistry` — no change to any
strategy ([02](02-big-ideas-and-safety-boundary.md), extension seam 2). The live GitHub
tools + sandbox are wired only when `live_external_tools=True`
([16 — Composition & wiring](16-composition-and-wiring.md)); the offline default keeps
units and the CLI fully offline.

---

*Next: [13 — Models & cost](13-models-and-cost.md) · then [14 — The trace](14-trace.md).*
