# 19 — Configuration & secrets

> Part VI · Operations. Every knob lives in one place; nothing is hardcoded elsewhere.
> This chapter is the operator's map of settings and the honest state of secret handling.

## `config/settings.py` — the single settings object

`Settings` (a `pydantic-settings` `BaseSettings`) loads from the environment and a
`.env` file (`config/settings.py`). All limits and paths live here. The knobs that
matter:

| Setting | Env var | Default | Purpose |
|---------|---------|---------|---------|
| `anthropic_api_key` | `ANTHROPIC_API_KEY` | *(required)* | the model credential |
| `react_step_limit` | `REACT_STEP_LIMIT` | 10 | ReAct hard cap (OPEN item 2) |
| `fix_verify_cap` | `FIX_VERIFY_CAP` | 5 | fix-and-verify cap (OPEN item 3, Phase 5) |
| `low_confidence_threshold` | `LOW_CONFIDENCE_THRESHOLD` | 0.6 | router clarify threshold (Decision J) |
| `attachment_max_bytes` | `ATTACHMENT_MAX_BYTES` | 10 MB | attachment size cap |
| `conversations_dir` / `plans_dir` / `traces_dir` | — | `data/…` | the flat-JSON stores ([06](06-stores-and-persistence.md)) |
| `user_skills_dir` | — | `data/user_skills` | the local user-skill store (Decision A, [11](11-skills.md)) |
| `sandbox_image` | `SANDBOX_IMAGE` | `ws1-sandbox:latest` | the sandbox container image |
| `live_external_tools` | `LIVE_EXTERNAL_TOOLS` | **false** | the flagship switch ([16](16-composition-and-wiring.md)) |
| `use_real_jira` + 4 fields | `USE_REAL_JIRA`, `JIRA_*` | false / "" | real Jira Cloud vs the canned stub ([12](12-tools-mcp-sandbox.md)) |

Two behaviours worth knowing:

- **`live_external_tools` defaults false.** The default server, units, and CLI stay
  fully offline and the read-only invariant holds (`actions_taken == []`). Setting it
  true is what runs the deep-agent showcase.
- **Real Jira needs all four fields.** `use_real_jira` plus `jira_base_url` (must be
  `https`), `jira_email`, `jira_api_token`, `jira_project_key` — any missing field, or a
  non-`https` URL, falls both consumers back to the canned stub.

`extra = "ignore"` on the config (`settings.py`) is a deliberate trade-off: `.env` also
holds secrets for tools WS1 does *not* consume (e.g. the GitHub PAT the MCP integration
uses), and the default `forbid` would echo a secret's value into a validation error. The
cost is that a typo in a WS1-owned setting name is silently ignored rather than raising.

## `config/models.yaml` and `config/pricing.yaml`

Two config files drive model selection and cost (not reproduced here — treated as
local/environment config):

- **`models.yaml`** — the system `default` model, per-strategy defaults, and per-agent
  overrides (the three-level resolver, [13 — Models & cost](13-models-and-cost.md)). The
  deep agent's split (lead on opus, specialists on sonnet, P4-C) lives here as config.
- **`pricing.yaml`** — a `version` string and per-model `input_per_mtok` /
  `output_per_mtok` rates. **Fail-fast:** a model used but not priced raises rather than
  recording zero cost, and the `version` lands in every trace's `Cost`
  ([13](13-models-and-cost.md), [14](14-trace.md)).

## Secrets

Three credentials, none ever hardcoded:

- **`ANTHROPIC_API_KEY`** — the model credential, read into `Settings`. Any Anthropic-key
  pattern is redacted from persisted trace errors (`pipeline.py:_safe_error`), so an SDK
  error can never leak the key into an audit record.
- **`GITHUB_PERSONAL_ACCESS_TOKEN`** — the PAT for the GitHub MCP server. Read from the
  environment (lifted from `.env` only if absent, `github_mcp.py:20`), passed to the
  container via `docker run -e VAR` so it **never appears on the argv**, and **never
  logged**. The server image is **pinned by digest** so a repointed `:latest` can't
  exfiltrate it ([12 — Tools, MCP & sandbox](12-tools-mcp-sandbox.md)).
- **`jira_api_token`** — Basic-auth password for real Jira; never logged, and a
  `JiraError` message never carries it.

`.env` is gitignored — do not commit it, and do not read secret *values* out of it into
logs or traces.

## The POC secret-management waiver (Decision K)

Secret management is **waived for the POC**, with the residual gaps recorded (not
hidden):

- While the GitHub MCP container runs, the PAT is visible via `docker inspect`.
- `build_github_mcp_client` forwards the **full host environment** to the `docker run`
  subprocess (`github_mcp.py:58`), not a minimal allowlist.

Both are accepted POC-scope gaps. Before any real-data or shared deployment, a secret
manager and a minimal, scoped environment are prerequisites — along with the other
deferred hardening in [17 — Invariants & safety](17-invariants-and-safety.md) and
[21 — Status & roadmap](21-status-and-roadmap.md).

---

*Next: Part VII — [20 — Decision log](20-decision-log.md).*
