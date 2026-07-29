# WS1 Tests Registry

> Canonical list of every test in the WS1 suite, built from the actual test
> files. Updated when tests are added, deleted, or change what behaviour they
> verify.
>
> **Coverage note (2026-07-05, block 4e):** the verified current suite total is
> 393 unit + 5 integration + 3 e2e tests (401 total; 396 when unit+e2e are
> combined, matching the "396 unit+e2e" figure quoted in session records),
> ruff + mypy --strict clean, confirmed via
> `.venv/bin/python -m pytest --collect-only -q` (per-directory: `tests/unit`
> 393, `tests/integration` 5, `tests/e2e` 3) — do not trust a raw
> `grep -c "^def test_"` count against these files; several use
> `@pytest.mark.parametrize` and a plain grep undercounts. Block 4e's own new/
> rewritten tests are fully catalogued below: `tests/unit/strategies/
> test_deep_agent.py` (rewritten, 11 tests), `tests/unit/strategies/
> test_planning.py` (new, 16 pytest cases from 6 `def`s — one is
> parametrised with 11 cases), `tests/unit/validation/test_plan.py` (new, 8
> tests), `tests/unit/strategies/test_plan_store.py` (+2 tests, 8 total), and
> the 2 deep-agent-related rows in `tests/unit/core/test_pipeline.py` that
> changed intention this session (18 tests total in that file). This also
> closes a pre-existing gap: `test_deep_agent.py` and `test_plan_store.py`
> were never catalogued in earlier passes (block 4-seam added them without a
> doc-keeper pass) — both are now fully current as a side effect of this
> session touching them. The remaining known gap, unchanged from the block-4d
> note: `tests/unit/tracing/test_trace.py`'s block-4a additions and
> `tests/unit/tools/test_sandbox.py` (block 4c) are still not fully
> catalogued — see the block-4b-and-tests-registry-gap note in agent memory.
>
> **Coverage note (2026-07-05, flagship groundwork):** the verified current
> suite total is 452 unit + 5 integration + 3 e2e (460 total; 455 when
> unit+e2e are combined), 95% coverage, confirmed via
> `.venv/bin/python -m pytest --collect-only -q` per directory and
> `pytest tests/unit tests/e2e -q` for the coverage figure. Four new files are
> fully catalogued below: `tests/unit/validation/test_paths.py` (new, 31
> cases from 3 defs), `tests/unit/core/test_live_tools.py` (new, 3 tests),
> `tests/unit/tools/test_github_flagship_write_tools.py` (new, 17 cases from
> 14 defs), and `tests/unit/validation/test_plan.py` (+8 tests for the new
> lead-steps-review-gated rule, 16 total). The remaining known gap is
> unchanged and still exactly the two files noted above and in the
> block-4b-and-tests-registry-gap agent-memory note: `test_trace.py`'s
> block-4a additions and `test_sandbox.py` (block 4c).
>
> **Coverage note (2026-07-06, block D14-a):** the verified current suite
> total is 468 unit + 5 integration + 4 e2e (477 total; 472 when unit+e2e
> are combined), confirmed via `.venv/bin/python -m pytest --collect-only -q`
> per directory. Two new files from this block are fully catalogued below:
> `tests/unit/tools/test_jira_source.py` (new, 5 tests — the shared
> `JiraSource` extracted for Decision D14's "one source, two consumers") and
> `tests/unit/web/test_jira_board.py` (new, 6 tests — the read-only
> `GET /api/jira/board` endpoint). `tests/unit/tools/test_jira_stub.py` is
> unchanged (still 4 tests, same intentions — the stub now reads from an
> injected `JiraSource` instead of an inline tuple, an implementation detail,
> not a behaviour change). **Newly observed gap while verifying this count:**
> `tests/e2e/test_flagship_journey.py` (the D12 gating e2e, 1 test) is not yet
> catalogued in this file — it was added at the "flagship gating e2e" block,
> which did not include a tests_registry.md pass. Left un-backfilled here
> (out of scope for this diff-scoped D14-a pass); the known gap is now three
> files: `test_trace.py`'s block-4a additions, `test_sandbox.py` (block 4c),
> and `test_flagship_journey.py` (flagship gating e2e).
>
> **Coverage note (2026-07-29, Phase 5 close-out session):** the verified
> current suite total is 575 unit + 5 integration + 4 e2e (584 total; 582
> offline, 2 skipped — the live-gated GitHub MCP integration test and the
> now-opt-in flagship e2e), 97% coverage, ruff clean, `mypy chatbot` +
> `demos/eval_router_grounding.py` clean (75 source files), all confirmed via
> `pytest --collect-only -q` (per directory) and a full `pytest -q` run — not
> estimated. Four sections below are updated for this session's two fixes:
> `test_classifier.py` (15 → 21; +6 for `build_rubric`/config-driven router
> grounding), `test_mcp_client.py` (10 → 14; +4 for `extract_resource_text`
> and JSON-serialisable result dicts), `test_github_read_tool.py` (7 → 11;
> +4 for the D16 file-body fix — directory-vs-file-vs-binary classification,
> truncation, genuinely-empty-file), and `test_github_mcp_integration.py`
> (still 1 test, strengthened to assert real body content rather than mere
> truthiness — the D16 regression guard). One new file is fully catalogued:
> `tests/unit/core/test_router_config.py` (new, 8 tests, `RouterConfig`
> loader). `tests/e2e/test_flagship_journey.py` gained an opt-in-env gate
> (`WS1_RUN_FLAGSHIP_E2E=1`) fixing a real defect (it was running, and
> opening real PRs, on any machine with Docker + a `.env`) — still 1 test,
> no catalogued section to update (pre-existing gap, unchanged). The
> remaining known gap is unchanged: `test_trace.py`'s block-4a additions and
> `test_sandbox.py` (block 4c) are still not fully catalogued.
>
> **Coverage note (2026-07-06, block D14-b):** the verified current suite
> total is 475 unit + 5 integration + 4 e2e (484 total; 479 when unit+e2e are
> combined — 478 when the single live-gated `test_flagship_journey.py` case is
> excluded, matching the "478 offline tests" figure quoted in session
> records), confirmed via `.venv/bin/python -m pytest --collect-only -q` per
> directory. One new file from this block is fully catalogued below:
> `tests/unit/web/test_chat.py` (new, 7 tests — `POST /api/chat`, the chat
> surface over the pipeline plus the deep agent's plan-card/approve moment).
> The three-file known gap is unchanged: `test_trace.py`'s block-4a additions,
> `test_sandbox.py` (block 4c), and `test_flagship_journey.py` (flagship
> gating e2e) — none of them were touched by this diff-scoped pass.
>
> **Coverage note (2026-07-06, block D14-c):** the verified current suite
> total is 482 unit + 5 integration + 4 e2e (491 total; 486 when unit+e2e are
> combined), confirmed via `.venv/bin/python -m pytest --collect-only -q` per
> directory. No new files this block; three existing files gained tests for
> the live-progress `on_progress`/SSE work: `tests/unit/strategies/
> test_deep_agent.py` (+4, 15 total — plan-proposed/full-milestone-sequence/
> raising-callback-is-swallowed progress emission), `tests/unit/strategies/
> test_react.py` (+1, 15 total — thinking + tool_call progress emission), and
> `tests/unit/web/test_chat.py` (+3, 10 total — the new `POST /api/chat/stream`
> SSE endpoint: a fast stream, a deep stream, and an unsafe-id rejection).
> Frontend Vitest also grew (8 tests total across `BoardTab.test.tsx` and
> `ChatTab.test.tsx`, incl. progress-milestone rendering and the board→chat
> thin-reference handoff) but frontend tests are not catalogued in this
> Python-focused registry, consistent with prior D14 blocks. The three-file
> known gap is unchanged: `test_trace.py`'s block-4a additions,
> `test_sandbox.py` (block 4c), and `test_flagship_journey.py` (flagship
> gating e2e) — none of them were touched by this diff-scoped pass.
>
> **Coverage note (2026-07-07, showcase preparation):** the verified current
> suite total is 501 unit + 5 integration + 4 e2e (510 total; 505 when
> unit+e2e are combined; 504 offline, excluding the single live-gated
> `test_flagship_journey.py` case), confirmed via
> `.venv/bin/python -m pytest --collect-only -q` per directory. One new file
> is fully catalogued below: `tests/unit/web/test_server.py` (new, 2 tests —
> the `live_external_tools` server-wiring toggle). Two existing files gained
> tests: `tests/unit/tools/test_jira_stub.py` (+2, 6 total — a `JiraError`
> from an injected source becomes a correctable observation, and the `stub`
> flag reflects source provenance) and `tests/unit/web/test_jira_board.py`
> (+1, 7 total — a `JiraError` from a real source becomes a 502). One brand
> new file: `tests/unit/tools/test_jira_real.py` (new, 14 tests — the real
> `RealJiraSource`/`build_jira_source` behind the `JiraSource` seam, driven
> over `httpx.MockTransport` so no network is used). `test_jira_source.py`
> is unchanged (still 5 tests). The three-file known gap is unchanged:
> `test_trace.py`'s block-4a additions, `test_sandbox.py` (block 4c), and
> `test_flagship_journey.py` (flagship gating e2e) — none of them were
> touched by this diff-scoped pass.
>
> **Coverage note (2026-07-20, D15 + Phase 4 close):** the verified current
> suite total is 513 unit + 5 integration + 4 e2e (522 total; 518 when
> unit+e2e are combined; 516 offline, excluding the single live-gated
> `test_flagship_journey.py` case), confirmed via
> `.venv/bin/python -m pytest --collect-only -q` per directory (not a raw
> `grep -c "^def test_"` count — several files use `@pytest.mark.parametrize`).
> No new files this pass; three existing files gained tests for the D15
> multi-turn plan-refinement dialogue: `tests/unit/strategies/
> test_deep_agent.py` (+6, 21 total — `test_a_missing_intent_defaults_to_
> refine_never_approve` the footgun regression test, `test_suggest_changes_
> revises_the_plan_in_place_and_repauses`, `test_suggest_changes_emits_a_
> plan_revised_milestone`, `test_a_revision_that_fails_to_parse_keeps_the_
> current_plan`, `test_ask_answers_and_keeps_the_plan_paused_unchanged`,
> `test_cancel_discards_the_plan_to_idle_with_no_llm_call`), `tests/unit/
> core/test_pipeline.py` (+1, 19 total — `test_deep_continuation_without_
> approve_intent_does_not_execute`, the same footgun guard at the pipeline
> level), and `tests/unit/web/test_chat.py` (+5, 15 total — the four-affordance
> plan card plus the same footgun guard at the HTTP boundary, and a 422 on a
> garbage `intent` value). One row was RENAMED, not added: `test_deep_agent.py`'s
> `test_continuation_with_a_tampered_plan_never_executes` is now
> `test_approving_a_stepless_plan_halts_without_opening_the_gate` — D15's lean
> model (no stored hash until approval) drops the between-turns tamper
> check this test used to cover; the remaining approve-path guard it checks
> is that a step-less (hand-edited/pre-4e-shape) plan never opens the write
> gate. The three-file known gap is unchanged: `test_trace.py`'s block-4a
> additions, `test_sandbox.py` (block 4c), and `test_flagship_journey.py`
> (flagship gating e2e) — none of them were touched by this diff-scoped pass.
>
> **Coverage note (Phase 5, MCP-SDK swap):** the verified current suite total
> is 505 unit + 5 integration + 4 e2e (514 total; 509 when unit+e2e are
> combined; 508 offline, excluding the single live-gated
> `test_flagship_journey.py` case), confirmed via
> `.venv/bin/python -m pytest --collect-only -q` per directory. This pass
> reconciles the MCP-client swap (`chatbot/tools/mcp_client.py` rewritten as a
> sync facade over the official `mcp` SDK; see CLAUDE.md §6/PHASE_PLAN.md
> Phase 5 decision log): `test_mcp_client.py` rewritten (18 → 10 tests — it no
> longer tests hand-rolled JSON-RPC framing, exercises the facade against a
> local `FastMCP` test server instead), and `test_github_read_tool.py` /
> `test_github_write_tool.py` / `test_github_flagship_write_tools.py` /
> `test_live_tools.py` all updated to inject the shared `FakeMcpClient`
> (`tests/helpers.py`) at the client level — same assertions, simpler doubles,
> no test-intent change. While reconciling this diff, also fixed two
> pre-existing staleness bugs unrelated to the swap itself, found while this
> file was open for the same sections: `test_github_read_tool.py`'s header
> said "8 tests" (actually 7, apparently stale since block 4b); and
> `test_live_tools.py`'s row for `test_live_action_tools_are_...` still named
> the pre-K.1-revision test (`..._are_sandbox_plus_gated_writes`, now
> `..._are_exactly_the_gated_writes`) and was missing a row entirely for
> `test_live_execution_tools_are_the_sandbox` (count corrected 3 → 4). The
> three-file known gap from prior passes is UNCHANGED — `test_trace.py`'s
> block-4a additions, `test_sandbox.py` (block 4c), and
> `test_flagship_journey.py` (flagship gating e2e) — none were touched by
> this diff-scoped pass.
>
> **Coverage note (Phase 5, config-driven MCP registration — minimal):** the
> verified current suite total is 523 offline (unit + e2e, excluding the
> single live-gated `test_flagship_journey.py` case; plus 5 integration),
> confirmed via `.venv/bin/python -m pytest --collect-only -q` per directory.
> This pass reconciles config-driven MCP tool registration at the SERVER
> level (`config/mcp.yaml` + `chatbot/tools/mcp_config.py` + a rewritten
> `chatbot/core/live_tools.py`; see CLAUDE.md §6/PHASE_PLAN.md Phase 5
> decision log). `test_live_tools.py` grows 4 → 7 tests: two rows renamed
> (`test_live_read_tools_are_read_only` → `test_github_read_tools_are_read_
> only`, `test_live_action_tools_are_exactly_the_gated_writes` →
> `test_github_action_tools_are_exactly_the_gated_writes` — both now exercise
> the per-server `github_toolset` builder directly, same assertions) plus
> three new rows for the config-driven assembler (`build_live_tools`
> assembles-configured-servers / fails-fast-on-unregistered-server /
> requires-env). Two brand new files, both fully catalogued below:
> `tests/unit/tools/test_mcp_config.py` (new, 10 tests — the `McpConfig`
> loader, including two regression tests for a python-reviewer finding this
> pass: a present-but-null config field must degrade to an empty list rather
> than raising a raw `TypeError`, and a non-list `required_env` must raise a
> named `ValueError` rather than iterating per-character) and `tests/unit/
> tools/test_github_mcp.py` (new, 2 tests — `build_github_mcp_client` now
> sources its spec from an injected `McpConfig`). The GitHub tool WRAPPER
> test files (`test_github_read_tool.py`, `test_github_write_tool.py`,
> `test_github_flagship_write_tools.py`) are UNCHANGED — the wrappers
> themselves were deliberately not touched by this genericization. The
> three-file known gap from prior passes is UNCHANGED — `test_trace.py`'s
> block-4a additions, `test_sandbox.py` (block 4c), and
> `test_flagship_journey.py` (flagship gating e2e) — none were touched by
> this diff-scoped pass.
>
> **Coverage note (2026-07-21, Phase 5 — text attachments + user-skill
> authoring + D13):** the verified current suite total is 544 unit + 5
> integration + 4 e2e (553 total; 548 when unit+e2e are combined; 547
> offline, excluding the single live-gated `test_flagship_journey.py` case),
> confirmed via `.venv/bin/python -m pytest --collect-only -q` per directory
> (not a raw grep count). Two new files are fully catalogued below:
> `tests/unit/skills/test_authoring.py` (new, 7 tests — `parse_fragment`'s
> `description` handling + `add_user_skill_content` + `generate_description`)
> and `tests/unit/web/test_skills.py` (new, 13 tests — the `SkillService` /
> `POST/GET/DELETE /api/skills` + `/api/skills/import` router). Three
> existing files gained/changed tests: `tests/unit/strategies/
> test_react.py` (the old `test_attachment_yields_an_honest_failure_
> without_any_llm_call` is REMOVED — react no longer refuses attachments —
> replaced by two new tests, `test_text_attachment_content_reaches_the_model`
> and `test_attachment_without_text_still_runs_with_a_note`; net +1, 16
> total), `tests/unit/tools/test_skill_tool.py` (same 10-test count, but
> `test_call_without_a_name_lists_skills_with_preview` is RENAMED to
> `test_call_without_a_name_lists_skills_with_descriptions` and
> `test_preview_truncates_a_long_first_line_at_the_limit` is REPLACED by
> `test_a_skill_without_a_description_shows_a_placeholder` — D13's
> description index replaces the old scraped-first-line preview), and
> `tests/unit/web/test_chat.py` (+3, 18 total — `test_to_pipeline_
> attachments_enriches_metadata`, `test_a_text_attachment_is_accepted_and_
> answered`, `test_too_many_attachments_is_rejected`). Frontend Vitest also
> grew (18 total, 5 new: one `ChatTab.test.tsx` attach-file test plus four
> new `frontend/src/skills/SkillsTab.test.tsx` tests) but frontend tests are
> not catalogued in this Python-focused registry, consistent with prior D14
> blocks. The three-file known gap from prior passes is UNCHANGED —
> `test_trace.py`'s block-4a additions, `test_sandbox.py` (block 4c), and
> `test_flagship_journey.py` (flagship gating e2e) — none were touched by
> this diff-scoped pass.
>
> **Coverage note (2026-07-22, Phase 5 — conversation persistence + recents
> sidebar):** the verified current suite total is 553 unit + 5 integration +
> 4 e2e (562 total; 557 when unit+e2e are combined; 556 offline, excluding
> the 6 live/infra-gated cases — 4 in `test_sandbox_integration.py`
> (`requires_docker`), 1 in `test_github_mcp_integration.py`
> (`requires_github_mcp`), 1 `test_flagship_journey.py` (`requires_live_
> stack`) — the figure this document reports regardless of what the
> verifying environment happens to have available), confirmed via
> `.venv/bin/python -m pytest --collect-only -q` per directory (not a raw
> grep count). One new file is fully catalogued below:
> `tests/unit/web/test_conversations.py` (new, 9 tests — the
> `ConversationService` behind `GET /api/conversations[/{id}]`).
> `tests/unit/core/test_conversation_store.py` is UNCHANGED at 5 tests — the
> new `list_ids_by_recency`, atomic `save()`, and malformed-record-raises-
> `ValueError` behaviour this feature added to `ConversationStore` is only
> exercised indirectly, through `test_conversations.py`'s web-layer tests;
> no direct unit test was added to `test_conversation_store.py` itself. Worth
> a direct backfill later (not blocking — the behaviour IS covered, just not
> at the layer a reader would expect it). Frontend `ChatTab.test.tsx` gained
> 2 tests (10 total; 20 Vitest total across the frontend suite) but, as with
> prior Phase 5 web-UI passes, frontend tests are not catalogued in this
> Python-focused registry. While touching the summary table this pass, two
> pre-existing staleness bugs (unrelated to this feature) were also fixed:
> the "Web -- Chat" row said 15 tests (the 2026-07-21 attachment tests were
> added to the file's own section but never reflected in the summary table)
> — corrected to 18; and "Web -- Skills" (`test_skills.py`, 13 tests) had no
> summary-table row at all despite a full section existing since 2026-07-21
> — added. The three-file known gap from prior passes is UNCHANGED —
> `test_trace.py`'s block-4a additions, `test_sandbox.py` (block 4c), and
> `test_flagship_journey.py` (flagship gating e2e) — none were touched by
> this diff-scoped pass.

---

## How to read this document

Each section maps to one test file. Within a section, every test is a row in a
table with four columns:

| Column      | Meaning |
|-------------|---------|
| Test name   | The `def test_...` function name (parametrised tests expand inline). |
| What it checks | Plain-English description of the behaviour under test. |
| Type        | `unit`, `integration`, or `e2e/acceptance`. |
| Notes       | Invariant references, decision references, or empty. |

---

## tests/helpers.py

Shared test doubles and factories (no tests). Provides:

- `FakeLLMClient` -- deterministic, offline LLM client. Supports `model_override`
  (simulate API echoing a dated id), `tool_turns` (scripted sequence for the ReAct
  loop), `route` / `route_confidence` (returns classifier JSON when the system
  prompt matches the classifier rubric prefix — the same fake doubles as both the
  strategy call and the routing call in a wired pipeline).
- `build_fast_strategy` -- wires a FastStrategy with FakeLLMClient + real
  config-driven ModelResolver, Pricing, and SkillRegistry (shipped strategy+org
  skills, empty user store).
- `build_react_strategy` -- wires a ReactStrategy with FakeLLMClient + real
  config-driven deps + the POC ToolRegistry (JiraSearchIssuesStub). Accepts an
  optional `tool_registry` override and `step_limit`.
- `build_tool_registry` -- builds a ToolRegistry holding the POC's external tools
  (JiraSearchIssuesStub).
- `build_router` -- builds a Router whose fake classifier returns a fixed `route`
  at a fixed `confidence` (default: fast / 0.95), offline. Used by all routing
  tests that need a wired router without hitting Haiku.
- `build_skill_registry` -- builds a SkillRegistry over the shipped dev-controlled
  skill fragments with an empty LocalSkillStore.
- `make_principal` -- builds a Principal fixture.
- `make_trace_builder` -- builds a standalone TraceBuilder for unit-testing
  strategies in isolation.
- `CANNED_ANSWER` -- the deterministic response string.
- `HAIKU_MODEL_ID` -- the classifier model id, sourced from `ModelResolver.from_file()`.
- `REACT_MODEL_ID` -- the react strategy model id, sourced from `ModelResolver.from_file()`.

---

## tests/conftest.py

Shared fixtures only (no tests). Provides:

- `principal` -- a reusable `Principal` fixture.
- `make_pipeline` -- factory that builds a pipeline rooted at a temp dir
  and returns `(pipeline, root)`. Uses `FakeLLMClient` (offline). Accepts
  `route` (default: "fast") and `confidence` (default: 0.95) kwargs to control
  what the fake classifier returns — so Phase 3 routing paths (clarification,
  deep, react) are exercisable without a real Haiku call.

---

## tests/unit/core/test_conversation.py

5 tests. Module under test: `chatbot.core.conversation`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_new_conversation_defaults_to_idle_and_empty` | A fresh Conversation starts IDLE with empty history and no active strategy or pending plan. | unit | |
| `test_add_message_returns_a_new_record_without_mutating_the_original` | `add_message` produces a new Conversation; the original is untouched (immutability). | unit | |
| `test_next_turn_number_counts_user_messages` | `next_turn_number` counts all messages (user + assistant), not just user turns. | unit | |
| `test_with_state_returns_a_new_record` | `with_state` returns a copy with the new state; the original keeps its old state. | unit | |
| `test_with_active_strategy_and_pending_plan` | `with_active_strategy` and `with_pending_plan_id` chain correctly on an immutable record. | unit | |

---

## tests/unit/core/test_conversation_agent.py

7 tests. Module under test: `chatbot.core.conversation_agent`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_load_returns_idle_conversation_for_new_id` | Loading an unknown conversation ID yields a fresh IDLE conversation. | unit | |
| `test_record_user_message_appends_a_user_turn` | `record_user_message` adds a user-role message to history. | unit | |
| `test_begin_strategy_marks_busy_and_records_active_strategy` | `begin_strategy` transitions to BUSY and sets the active strategy name. | unit | |
| `test_record_response_to_idle_appends_assistant_and_clears_strategy` | `record_response` with IDLE state appends assistant message and clears active strategy. | unit | |
| `test_record_response_keeps_strategy_when_not_idle` | `record_response` with AWAITING_INPUT keeps the active strategy set (mid-flight pause). | unit | D1 |
| `test_to_idle_resets_state_and_strategy` | `to_idle` forces IDLE state and clears the active strategy. | unit | |
| `test_save_persists_via_the_store` | `save` round-trips through the underlying ConversationStore. | unit | |

---

## tests/unit/core/test_conversation_store.py

5 tests. Module under test: `chatbot.core.conversation_store`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_get_returns_none_for_unknown_conversation` | `get` returns None when the conversation does not exist on disk. | unit | |
| `test_get_or_create_returns_a_fresh_idle_conversation` | `get_or_create` returns a new IDLE conversation when no file exists. | unit | |
| `test_save_then_get_round_trips_all_fields` | All Conversation fields survive a save-then-load cycle (including AWAITING_INPUT state, history, plan, strategy). | unit | |
| `test_save_creates_the_directory_if_missing` | `save` creates missing parent directories instead of crashing. | unit | |
| `test_path_traversal_conversation_id_is_rejected` | A conversation ID containing `../` is rejected with ValueError (path traversal defence). | unit | Security |

---

## tests/unit/core/test_dispatcher.py

2 tests. Module under test: `chatbot.core.dispatcher`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_dispatch_resolves_and_executes_the_registered_strategy` | The dispatcher looks up a strategy by name in the registry and calls `execute`. | unit | |
| `test_dispatch_raises_for_an_unregistered_strategy` | Dispatching an unknown strategy name raises `UnknownStrategyError`. | unit | |

---

## tests/unit/core/test_live_tools.py

7 tests. Module under test: `chatbot.core.live_tools` (Phase 5 — config-driven
MCP registration, minimal)

Registration is now config-driven at the SERVER level: `build_live_tools()`
reads `config/mcp.yaml` (via `chatbot.tools.mcp_config.McpConfig`) and, for
each declared server, looks up a builder in the `_SERVER_TOOLSETS` registry
that turns one `McpToolClient` into that server's `(read_tools,
action_tools)`. `github_toolset` is the GitHub server's builder (read tool
plus the three gated writes). The old, GitHub-hardcoded
`build_live_read_tools`/`build_live_action_tools` functions are REMOVED. Tests
inject `tests.helpers.FakeMcpClient` (a client-level double recording
`call_tool` invocations) and an injectable `McpConfig` pointed at a `tmp_path`
YAML fixture — fully offline; `McpClient` construction is lazy (no Docker
spawn) and the default `DockerSandbox` construction never touches the Docker
daemon.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_github_read_tools_are_read_only` | `github_toolset` returns exactly the GitHub read tool, `access_mode` READ. | unit | renamed from `test_live_read_tools_are_read_only` — now exercises the per-server builder directly, not the old server-hardcoded function |
| `test_github_action_tools_are_exactly_the_gated_writes` | `github_toolset` returns exactly the three gated GitHub writes (branch/push/PR) — the sandbox is NOT in this set (K.1 revision moved it to the writer's own execution toolset) — all `access_mode` WRITE, all `ActionTool` and none an `ExecutionTool` (the dual-claim shape the loop refuses outright). | unit | renamed from `test_live_action_tools_are_exactly_the_gated_writes` |
| `test_build_live_tools_assembles_configured_servers` | `build_live_tools(config)` iterates every server named in the config and aggregates its read/action tools — exercised here with the `github` entry, returning the read tool plus the three gated writes. | unit | new — the config-driven assembler |
| `test_build_live_tools_fails_fast_on_unregistered_server` | A server declared in config but absent from `_SERVER_TOOLSETS` raises `ValueError` ("no registered toolset") before spawning anything — a config/code mismatch is loud, not a silent no-op. | unit | new |
| `test_build_live_tools_requires_env` | `build_live_tools` calls `require_env` per server, so a missing PAT raises `RuntimeError` naming the variable before any client is built. | unit | new |
| `test_live_execution_tools_are_the_sandbox` | `build_live_execution_tools(sandbox=...)` returns exactly the given sandbox, one-tuple — unchanged, the sandbox is not an MCP server and is not part of this registration. | unit | |
| `test_default_sandbox_is_constructed_offline` | Omitting the `sandbox` override still constructs a real `DockerSandbox` without touching the Docker daemon. | unit | |

---

## tests/unit/core/test_pipeline.py

19 tests. Module under test: `chatbot.core.pipeline` (D15 added 1 test —
see below)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_happy_path_returns_response_and_marks_conversation_idle` | A normal request returns the strategy response (canned LLM answer) and leaves the conversation IDLE with 2 history entries. | unit | |
| `test_fast_request_records_the_classifier_cost` | The Haiku classifier's token usage is priced into the trace's cost breakdown in addition to the strategy's Sonnet cost — two model breakdowns in one trace. | unit | D6, Phase 3 |
| `test_low_confidence_routes_to_a_clarification_response` | A low-confidence classifier result returns a clarification message; the trace records route="clarification"; no strategy LLM call fires; only the Haiku classifier is priced; conversation stays IDLE. | unit | Decision J, Phase 3 |
| `test_deep_request_dispatches_to_the_deep_agent_and_pauses` | A deep classification dispatches the real lead (block 4e — was the block 4-seam stub): one lead LLM call on `strategy:deep_agent`, both the Haiku classifier and the lead priced into the trace, a `proposed`/`awaiting_confirmation` trace `Plan`, and the conversation pauses with a `pending_plan_id`. | unit | Decision J, K, Phase 4 |
| `test_deep_continuation_turn_resumes_the_plan_and_completes` | The next turn's continuation resumes the paused plan (state-based, not re-classification), carrying an explicit `ApprovalIntent.APPROVE` (Decision D15 — approval is a structured intent, not any message): approval executes the plan through its specialist(s) plus lead synthesis, records `llm_calls` for researcher then lead, a `complete` trace `Plan` with `approved_version=1`, `actions_taken == []` (no write tools wired in 4e), and returns the conversation to IDLE with the plan cleared. | unit | Decision K, K.1, D15, Phase 4 |
| `test_deep_continuation_without_approve_intent_does_not_execute` | D15 footgun guard at the pipeline level: a continuation message with NO approval intent does not execute the plan — the conversation stays `AWAITING_INPUT` (treated as a refinement), so no message can silently open the write gate. | unit | D15 |
| `test_pipeline_honours_strategy_next_state` | The pipeline transitions to whatever `next_state` the strategy returns (not hardcoded IDLE). | unit | D1 |
| `test_strategy_result_defaults_to_idle` | `StrategyResult.next_state` defaults to IDLE so existing strategies need no changes. | unit | D1 |
| `test_every_request_writes_exactly_one_trace` | One request produces exactly one trace JSON file, named by trace ID. | unit | Invariant 1 |
| `test_validation_failure_still_writes_a_trace` | A blank-input request writes a trace with status "failure", halted validation, and empty actions_taken. | unit | Trace-on-failure |
| `test_attachment_is_deterministically_routed_to_react` | An attachment bypasses the classifier entirely (deterministic pre-check); the trace records method="deterministic" and deterministic_override="attachment"; the react strategy is dispatched. | unit | Decision J, Phase 3 |
| `test_route_validation_halts_an_attachment_misrouted_to_fast` | Defense-in-depth: even if a rogue router sends an attachment to fast, route validation halts it with an honest failure and no LLM call. | unit | PRD 12.1, PRD 13 |
| `test_unhandled_strategy_error_still_writes_a_trace_and_resets_idle` | An exception mid-strategy still writes a failure trace, resets to IDLE, and preserves the user message. | unit | Trace-on-failure |
| `test_busy_conversation_is_rejected_and_traced` | A request to a BUSY conversation is rejected and a rejection trace is written. | unit | |
| `test_turn_number_increments_across_turns` | Successive turns on the same conversation increment `turn_number` in the trace. | unit | |
| `test_long_response_summary_is_truncated` | A response longer than the summary limit is truncated with "..." in `final_output_summary`. | unit | |
| `test_router_accepting_without_a_strategy_is_handled_gracefully` | A corrupt router that accepts but names no strategy is caught by the top-level handler. | unit | |
| `test_trace_write_failure_does_not_crash_the_request` | A disk/IO error in TraceStore.write does not crash the caller; the response is still returned. | unit | |
| `test_build_pipeline_factory_wires_a_working_pipeline` | `build_pipeline` factory wires a fully functional pipeline from a settings object (with FakeLLMClient + `build_skill_registry` injection seam, stays offline). | unit | |

---

## tests/unit/core/test_registries.py

6 tests. Module under test: `chatbot.core.registries`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_strategy_registry_register_get_and_list` | A registered strategy can be retrieved by name and appears in `list_names`. | unit | |
| `test_strategy_registry_get_missing_returns_none` | `get` returns None for an unregistered strategy name. | unit | |
| `test_tool_registry_register_get_and_list` | A registered tool can be retrieved by name and appears in `list_names`. | unit | |
| `test_tool_registry_get_missing_returns_none` | `get` returns None for an unregistered tool name. | unit | |
| `test_strategy_registry_rejects_duplicate_name` | Registering two strategies with the same name raises ValueError. | unit | |
| `test_tool_registry_rejects_duplicate_name` | Registering two tools with the same name raises ValueError. | unit | |

---

## tests/unit/core/test_classifier.py

21 tests. Module under test: `chatbot.core.classifier` (Phase 3 — new file;
+6 tests Phase 5 close-out for `build_rubric`/config-driven router-strategy
grounding — see `docs/design/router-strategy-grounding.md`)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_classifies_fast` | The classifier returns route="fast" with correct confidence and reason when the LLM outputs clean JSON. | unit | Decision J |
| `test_classifies_react` | A react classification is parsed and returned correctly. | unit | Decision J |
| `test_classifies_deep` | A deep classification is parsed and returned correctly. | unit | Decision J |
| `test_passes_token_usage_through_for_costing` | `input_tokens` and `output_tokens` from the LLM call are carried on the ClassifierResult so the pipeline can price the Haiku call. | unit | D6 |
| `test_parses_json_wrapped_in_markdown_fences` | JSON enclosed in `` ```json ... ``` `` fences is parsed correctly. | unit | |
| `test_parses_json_embedded_in_prose` | A JSON object embedded in surrounding prose is extracted and parsed. | unit | |
| `test_malformed_output_yields_a_zero_confidence_sentinel` | Prose with no JSON object produces a sentinel ClassifierResult with confidence == 0.0. | unit | |
| `test_braces_with_invalid_json_yield_a_zero_confidence_sentinel` | A `{...}` span with unquoted keys is not valid JSON; produces a zero-confidence sentinel instead of crashing. | unit | |
| `test_parses_the_first_of_two_json_objects` | When the output contains two JSON objects, only the first is parsed (raw_decode semantics, not a greedy match). | unit | |
| `test_ignores_trailing_prose_containing_a_brace` | A closing brace in trailing prose after a valid JSON object does not confuse the parser. | unit | |
| `test_bool_confidence_yields_a_zero_confidence_sentinel` | JSON `true` is an int subclass; the type guard must reject it as non-float and produce a zero-confidence sentinel. | unit | |
| `test_null_reason_becomes_empty_string_not_the_literal_none` | A JSON `null` reason field becomes `""` rather than the string `"None"`. | unit | |
| `test_unknown_route_value_yields_a_zero_confidence_sentinel` | An unrecognised route string (not fast/react/deep) produces a zero-confidence sentinel. | unit | |
| `test_non_numeric_confidence_yields_a_zero_confidence_sentinel` | A string confidence value (e.g. `"high"`) produces a zero-confidence sentinel. | unit | |
| `test_confidence_is_clamped_to_unit_interval` | A confidence value above 1.0 is clamped to 1.0 rather than propagating an out-of-range value. | unit | |
| `test_default_rubric_carries_the_questions_and_the_configured_shapes` | `default_rubric()` includes both Decision J's Q1/Q2 text and the shape descriptions loaded from `config/router.yaml`. | unit | Router-strategy-grounding |
| `test_shapes_render_in_canonical_order_so_the_prompt_is_stable` | `build_rubric` renders the three shapes in the fixed `ROUTE_ORDER`, not mapping-iteration order, so the prompt (and its audit hash) is deterministic. | unit | Router-strategy-grounding |
| `test_an_empty_shape_mapping_yields_the_ungrounded_baseline_rubric` | `build_rubric({})` returns Decision J's original Q1/Q2-only rubric — the legal baseline the grounding is measured against (`demos/eval_router_grounding.py`). | unit | Router-strategy-grounding |
| `test_shapes_that_do_not_cover_every_route_fail_fast` | A shape mapping missing or adding a route raises ValueError rather than shipping a degraded prompt. | unit | Router-strategy-grounding |
| `test_the_classifier_sends_the_configured_rubric_by_default` | `RouteClassifier` with no injected `rubric` sends `default_rubric()`'s system prompt. | unit | Router-strategy-grounding |
| `test_a_blank_shape_fails_fast_rather_than_dangling_in_the_prompt` | A shape value that is empty or whitespace-only raises ValueError instead of rendering a dangling `"- fast: "` line. | unit | Router-strategy-grounding |

---

## tests/unit/core/test_router.py

9 tests. Module under test: `chatbot.core.router` (Phase 3 — rewritten; Phase 2 stub tests removed)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_busy_conversation_is_rejected_without_classifying` | A BUSY conversation is rejected immediately; no classifier call is made. | unit | |
| `test_awaiting_input_routes_back_to_the_waiting_strategy` | An AWAITING_INPUT conversation is routed back to its active strategy with `is_continuation=True` and `pending_plan_id` forwarded. | unit | D1 |
| `test_attachment_is_a_deterministic_route_to_react_without_the_classifier` | An attachment present triggers the deterministic pre-check: method="deterministic", deterministic_override="attachment", strategy="react" — classifier not called. | unit | Decision J |
| `test_idle_request_is_classified_to_fast` | An IDLE request with no attachment is sent to the Haiku classifier; a fast route is accepted with method="classifier" and route_label="fast". | unit | Decision J |
| `test_idle_request_is_classified_to_react` | A react classification from the fake classifier produces route_label="react" and strategy_name="react". | unit | Decision J |
| `test_deep_is_recorded_but_not_dispatched` | A deep classification sets route_label="deep" in the decision but leaves strategy_name=None (deep is under construction in the POC). | unit | Decision J POC stub |
| `test_low_confidence_routes_to_clarification` | A classifier result below the confidence threshold is converted to a clarification decision: route_label="clarification", low_confidence_action="clarify", strategy_name=None. | unit | Decision J |
| `test_low_confidence_deep_route_clarifies_rather_than_recording_deep` | When confidence is low, the confidence guard fires before the deep guard — a low-confidence "deep" becomes clarification, not an under-construction deep record. | unit | Decision J |
| `test_classifier_token_usage_is_carried_on_the_decision` | The RouteDecision carries `classifier_input_tokens` and `classifier_output_tokens` so the pipeline can accumulate the Haiku cost. | unit | D6 |

---

## tests/unit/core/test_router_config.py

8 tests. Module under test: `chatbot.core.router_config` (new file, Phase 5
close-out — router-strategy-grounding refinement to Decision J)

`RouterConfig` loads `config/router.yaml`'s per-route shape descriptions that
`chatbot.core.classifier.build_rubric` composes into the classifier's system
prompt. Deliberately knows nothing about which route names are valid (the
classifier owns that vocabulary and checks coverage) — this module only
loads and type-checks the mapping.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_loads_a_shape_per_route` | `RouterConfig.from_file` loads a route → shape-description mapping from a YAML file. | unit | |
| `test_a_folded_block_becomes_one_flat_line` | A YAML folded scalar (`>-`) collapses to one whitespace-normalised line, not a string with embedded newlines. | unit | |
| `test_the_shipped_config_is_loadable` | `config/router.yaml` itself loads cleanly via `RouterConfig.from_file()` with no path argument. | unit | |
| `test_strategy_shapes_are_copied_so_a_caller_cannot_mutate_the_config` | `strategy_shapes` returns a copy; mutating the returned dict does not affect the loaded config. | unit | Immutability |
| `test_a_missing_strategy_shapes_block_is_a_named_error` | A YAML document with no `strategy_shapes` key raises a named ValueError. | unit | |
| `test_a_non_mapping_document_is_a_named_error` | A YAML document that is not a mapping (e.g. a bare list) raises a named ValueError. | unit | |
| `test_a_null_or_non_string_shape_is_a_named_error` | A present-but-null or non-string shape value (e.g. `fast:` with nothing after it) raises a named ValueError rather than silently degrading to an empty prompt line. | unit | |
| `test_a_non_string_route_key_is_a_named_error` | A non-string route key (e.g. YAML's bareword `yes` parsing to the boolean `True`) raises a named ValueError naming the layer, rather than deferring to the classifier's coverage check and losing the bad key. | unit | |

---

## tests/unit/core/test_state.py

4 test functions, 8 test cases (parametrised). Module under test: `chatbot.core.state`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_conversation_state_has_three_values` | `ConversationState` has exactly {idle, awaiting_input, busy}. | unit | |
| `test_phase_projects_to_conversation_state` [PLANNING] | PLANNING phase maps to BUSY. | unit | Parametrised |
| `test_phase_projects_to_conversation_state` [AWAITING_CONFIRMATION] | AWAITING_CONFIRMATION phase maps to AWAITING_INPUT. | unit | Parametrised |
| `test_phase_projects_to_conversation_state` [EXECUTING] | EXECUTING phase maps to BUSY. | unit | Parametrised |
| `test_phase_projects_to_conversation_state` [SYNTHESISING] | SYNTHESISING phase maps to BUSY. | unit | Parametrised |
| `test_phase_projects_to_conversation_state` [COMPLETE] | COMPLETE phase maps to IDLE. | unit | Parametrised |
| `test_recoverable_failure_pauses_for_the_user` | A FAILED phase with `recoverable=True` maps to AWAITING_INPUT. | unit | |
| `test_terminal_failure_returns_to_idle` | A FAILED phase (non-recoverable) maps to IDLE. | unit | |

---

## tests/unit/models/test_resolver.py

6 tests. Module under test: `chatbot.models.resolver`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_resolves_strategy_default` | Resolves the strategy-level default model with `source` "strategy:<name>". | unit | PRD 10 |
| `test_falls_back_to_system_default_for_unknown_strategy` | An unconfigured strategy falls back to the system default. | unit | PRD 10 |
| `test_agent_override_wins_over_strategy_default` | An agent-level override takes precedence over the strategy default. | unit | PRD 10 |
| `test_unconfigured_agent_falls_back_to_strategy_default` | An unconfigured agent falls back to its strategy's default. | unit | PRD 10 |
| `test_missing_system_default_is_rejected` | A config with no `default` key raises ValueError at construction time (fail-fast). | unit | |
| `test_from_file_resolves_the_real_fast_model` | `from_file()` loads config/models.yaml and resolves the real fast model (claude-sonnet-4-6). | unit | PRD 10 |

---

## tests/unit/models/test_pricing.py

4 tests. Module under test: `chatbot.models.pricing`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_cost_is_computed_per_million_tokens` | Cost is computed correctly at per-million-token rates with total tokens and pricing version recorded. | unit | |
| `test_cost_records_a_model_breakdown` | The returned Cost includes a model breakdown entry with model name and token counts. | unit | |
| `test_unknown_model_raises` | Requesting cost for an unpriced model raises ValueError (fail-fast). | unit | |
| `test_from_file_prices_the_real_fast_model` | `from_file()` loads config/pricing.yaml and prices the real fast model (claude-sonnet-4-6). | unit | |

---

## tests/unit/models/test_client_tools.py

6 tests. Module under test: `chatbot.models.client` — tool-use response normalisation (Phase 3 — new file)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_extract_text_concatenates_only_text_blocks` | `_extract_text` concatenates text-type content blocks and ignores tool_use blocks. | unit | |
| `test_extract_text_is_empty_when_no_text_blocks` | When the response contains only tool_use blocks, `_extract_text` returns `""`. | unit | |
| `test_extract_tool_uses_returns_typed_blocks_in_order` | `_extract_tool_uses` returns a tuple of ToolUseBlock in the order they appear in the response. | unit | |
| `test_extract_tool_uses_is_empty_when_no_tool_use_blocks` | A response with only text blocks produces an empty tuple from `_extract_tool_uses`. | unit | |
| `test_extract_tool_uses_copies_input_so_the_block_is_independent` | The extracted ToolUseBlock holds its own copy of the input dict; mutating the SDK object's dict afterwards does not affect the block. | unit | Immutability |
| `test_extract_tool_uses_deep_copies_nested_input_structures` | Nested dicts and lists in the tool input are deep-copied, not shallow-copied. | unit | Immutability |

---

## tests/unit/validation/test_route.py

3 tests. Module under test: `chatbot.validation.route`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_fast_without_attachment_passes` | A fast-routed request with no attachments passes route validation. | unit | PRD 13 |
| `test_attachment_routed_to_fast_fails_and_halts` | An attachment routed to fast fails and halts (must go to react). | unit | PRD 12.1, PRD 13 |
| `test_attachment_routed_to_react_passes` | An attachment routed to react passes route validation. | unit | PRD 13 |

---

## tests/unit/validation/test_plan.py

16 tests. Module under test: `chatbot.validation.plan` (block 4e — new file;
+8 tests at the flagship-groundwork sub-block for the new review-gate rule)

The structural checkpoint the deep-agent lead runs on every LLM-generated plan
before storing, presenting, or executing it: non-empty, every step assigned to
a registered agent, unique step ids, dependencies that reference real steps,
an acyclic dependency graph, and (flagship groundwork) a write-bearing `lead`
step must depend, directly or transitively, on a REQUIRED `reviewer` step.
Content quality is the human approver's judgment; this module only checks
structure.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_a_wellformed_plan_passes` | A valid multi-step plan with dependencies passes with `result="pass"`, `halted=False`, and empty findings. | unit | PRD §13 |
| `test_an_empty_plan_halts` | A plan with zero steps halts with an "empty" finding. | unit | |
| `test_an_unregistered_agent_halts` | A step assigned to an agent not in the registered roster halts, naming the bad agent. | unit | |
| `test_duplicate_step_ids_halt` | Two steps sharing the same id halts with a "duplicate" finding. | unit | |
| `test_a_dependency_on_a_missing_step_halts` | A step depending on an id that doesn't exist halts, naming the missing id. | unit | |
| `test_a_self_dependency_halts` | A step depending on its own id halts. | unit | |
| `test_dependencies_may_reference_steps_listed_later` | List order is not execution order — a step depending on an id listed after it still passes; only the graph matters. | unit | |
| `test_a_dependency_cycle_halts` | A 3-step circular dependency chain halts with a "cycle" finding (iterative DFS colouring). | unit | |
| `test_all_findings_are_reported_together` | A plan with multiple simultaneous problems (unknown agent + duplicate id + missing dependency) reports all of them in one pass, not just the first. | unit | |
| `test_a_lead_step_with_a_direct_required_reviewer_dep_passes` | A `lead` step directly depending on a required `reviewer` step passes. | unit | flagship groundwork |
| `test_a_lead_step_with_a_transitive_required_reviewer_dep_passes` | A `lead` step gated by a required `reviewer` earlier in its dependency chain (not a direct dep) passes. | unit | flagship groundwork |
| `test_a_lead_step_with_no_reviewer_anywhere_halts` | A `lead` step with no reviewer anywhere in its dependency chain halts, naming the review-gate finding. | unit | flagship groundwork |
| `test_a_reviewer_on_a_parallel_branch_does_not_gate_the_lead_step` | A reviewer step that exists in the plan but not in the `lead` step's own dependency chain does not satisfy the gate. | unit | flagship groundwork |
| `test_an_optional_reviewer_does_not_gate_the_lead_step` | A `reviewer` step with `required=False` does not satisfy the gate (an optional review's failure would not stop the run, so it is no gate). | unit | flagship groundwork |
| `test_a_plan_without_lead_steps_needs_no_reviewer` | A plan with no `lead`-assigned step passes with no review-gate finding at all. | unit | flagship groundwork |
| `test_review_gate_walk_survives_a_dependency_cycle` | A cyclic plan still gets both the "cycle" finding and the review-gate finding — the gate walk's visited-set makes it cycle-safe rather than hanging. | unit | flagship groundwork |

---

## tests/unit/validation/test_paths.py

31 cases (3 defs — 2 parametrised). Module under test: `chatbot.validation.paths`
(flagship groundwork — new file)

`check_relative_path` is the matching guard for the writer specialist's
`extract_files()` documented "paths returned UNVALIDATED" contract, for
consumers with no local filesystem to resolve against (`GitHubPushFilesTool`).
Purely textual: returns `None` for a safe repo-relative path, or a short
human-readable rejection reason.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_safe_relative_paths_are_accepted` | 8 parametrised safe paths (plain names, nested dirs, a space inside a segment, a dotfile segment, leading dots in a name) are all accepted (`None`). | unit | |
| `test_unsafe_paths_are_rejected_with_a_reason` | 22 parametrised unsafe paths — empty, absolute (POSIX/UNC/drive-letter), backslash, home (`~`), `.`/`..` segments (incl. embedded and trailing), NUL/newline/C1 control chars, and Unicode zero-width-space/RTL-override (Cf) characters — are all rejected with a non-empty reason. | unit | Zero-width/RTL-override chars are rejected because they could hide an invisible character in a PR diff, spoofing what a reviewer approves. |
| `test_overlong_path_is_rejected` | A path beyond the 512-character cap is rejected with a "long" reason. | unit | |

---

## tests/unit/strategies/test_fast.py

7 tests. Module under test: `chatbot.strategies.fast.strategy`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_name_is_fast` | `FastStrategy.name` is "fast". | unit | |
| `test_execute_returns_the_model_answer` | The fast strategy returns the LLM's response text (canned answer from FakeLLMClient). | unit | Phase 2 |
| `test_execute_records_one_llm_call_into_the_trace` | Exactly one `llm_call` is recorded in the trace with the correct agent, model_source, and token counts. | unit | Phase 2 |
| `test_execute_records_real_cost_with_pricing_version` | The trace contains a non-zero cost with a pricing_table_version and correct output_tokens. | unit | Phase 2 |
| `test_execute_resolves_and_records_skills_into_the_trace` | skills_resolved is populated with strategy and org tier refs (direct-answer, communication-standard), user tier is empty, and no conflicts are detected. Flipped from the 2a canary that asserted skills_resolved was None. | unit | Milestone 2b |
| `test_cost_is_priced_by_resolver_id_even_if_api_echoes_a_dated_model` | Cost is priced by the resolver's configured model id, not the API-echoed dated variant; the trace still records the API-echoed id for audit fidelity. | unit | Phase 2 |
| `test_execute_sends_history_as_messages_and_composed_prompt_as_system` | Conversation history is sent as messages and the composed skill prompt is passed as the system argument; the recorded system_prompt_hash equals hash_text(system). Flipped from the 2a canary that asserted system prompt is None. | unit | Milestone 2b |

---

## tests/unit/strategies/test_react.py

16 tests. Module under test: `chatbot.strategies.react.strategy` + `chatbot.strategies.react.loop` (Phase 3 — new file; block D14-c added the progress-emission test; Phase 5 REMOVED the honest-refusal attachment test and added two attachment-processing tests — react no longer refuses attachments)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_text_attachment_content_reaches_the_model` | A text attachment is folded into a `user`-role message appended to the loop's messages, so its content reaches the model and is visible in the recorded `llm_call` input. | unit | Phase 5, PRD 12.1 |
| `test_attachment_without_text_still_runs_with_a_note` | An attachment with no readable text (`text` missing/empty) degrades to a `[attachment ...: no readable text]` note rather than failing the whole request. | unit | Phase 5 |
| `test_answers_in_one_call_when_no_tools_are_needed` | When the model returns an end_turn response with no tool calls on the first step, the answer is returned and one llm_call is recorded. | unit | |
| `test_user_skills_are_not_injected_always_on` | `skills_resolved.user_skills` is empty after a react run — user skills are on-demand, not always-on. | unit | D10 |
| `test_next_state_is_idle` | The strategy always returns `next_state=IDLE` after completing (react never pauses mid-loop). | unit | |
| `test_runs_a_tool_then_answers_recording_the_tool_call_and_costs` | A tool-use turn followed by an answer produces two llm_calls, one tool_call (jira_search_issues, access_mode=read, result_status=success), and accumulated cost totalling both calls. | unit | D6 |
| `test_external_data_tool_records_an_external_data_access` | A Jira tool call produces one entry in `external_data_access` with system="jira" and access_mode="read". | unit | |
| `test_a_tool_failure_becomes_an_observation_and_the_loop_continues` | A tool call that returns an error (missing required param) is fed back to the model as an observation; the loop continues; tool_call result_status="error". | unit | |
| `test_an_unknown_tool_name_becomes_an_error_observation` | A tool name not in the registry becomes an error observation; the loop continues; the tool name appears in the error field. | unit | |
| `test_hard_step_cap_returns_a_partial_answer_and_stays_idle` | A model that keeps requesting tools forever is stopped at the step limit; exactly `step_limit` llm_calls are made (the cap is a real counter); cost is recorded faithfully; next_state=IDLE. | unit | PRD §9.3 |
| `test_step_cap_with_partial_text_returns_progress_plus_a_note` | When the model includes reasoning text alongside tool_uses, that progress is preserved in the final response after cap; a note about the step limit is appended. | unit | |
| `test_max_tokens_returns_an_honest_capacity_error_not_empty_string` | A `stop_reason="max_tokens"` response returns a non-empty error message containing "limit"; the cut-off call is still priced. | unit | |
| `test_batches_multiple_tool_uses_from_one_turn` | A single LLM turn requesting two tools executes both; two tool_call records are created with unique refs (tool-1, tool-2). | unit | |
| `test_skill_tool_is_dispatched_through_the_loop_and_recorded` | The model calling the `user_skills` tool is handled through the loop: the call is recorded as tool_type="builtin", access_mode="read", result_status="success"; the result is stored as a blob; no external_data_access entry is created. | unit | D10 |
| `test_a_raising_tool_is_captured_as_an_error_observation` | A tool whose `call()` raises RuntimeError is caught by the loop; the exception message appears in the tool_call error field; the loop continues. | unit | |
| `test_react_emits_thinking_and_tool_call_progress` | A react turn with a tool call emits a `thinking` progress event per loop iteration and a `tool_call` event (detail = tool name) via the optional `on_progress` sink; unaffected when no sink is set. | unit | D14-c |

---

## tests/unit/strategies/test_react_loop.py

19 tests. Module under test: `chatbot.strategies.react.loop` (`run_react_loop` /
`LoopResult`), exercised directly rather than through `ReactStrategy` — this
file pins the contract the deep agent's tool-capable specialists (block 4d)
will rely on. Block 4-loop built the first 15 tests (loop reuse: builder-owned
refs, `LoopResult`, `step_id`, the `ExecutionTool` branch); block 4b added the
final 4 (the gated write seam).

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_a_sandbox_tool_satisfies_the_execution_tool_protocol` | A fake sandbox tool matches `isinstance(tool, ExecutionTool)`; a plain read tool does not. | unit | |
| `test_loop_returns_loopresult_with_text_outcome_and_llm_refs` | A no-tool answer returns a `LoopResult` with `text`, `outcome="completed"`, and one `llm_call_ref`. | unit | |
| `test_llm_refs_are_collected_across_every_turn` | A tool-then-answer run collects `llm_call_refs` for every turn and the tool's `tool_call_refs`. | unit | |
| `test_tool_refs_are_builder_owned_and_collision_free` | Tool refs continue the `TraceBuilder`'s own sequence (e.g. `tool-2` after a prior `tool-1`) instead of restarting at `tool-1` — no collision when specialists share one trace. | unit | |
| `test_step_id_is_threaded_into_recorded_tool_calls` | A `step_id` passed into the loop appears on the recorded `ToolCall`. | unit | |
| `test_react_default_step_id_is_none` | React's default call (no `step_id`) records `step_id=None` on the `ToolCall`. | unit | |
| `test_execution_tool_records_an_execution_event_not_a_tool_call` | An `ExecutionTool` call is recorded as an `ExecutionEvent` (not a `ToolCall`); `step_id`, `iteration`, `command`, `outcome`, `output_ref`, and `access_mode="execute"` are all set correctly. | unit | Invariant 4 |
| `test_execution_tool_failure_is_recorded_as_could_run_with_failures` | A sandbox run with a non-zero exit code records `outcome="completed_with_failures"` (ran, reported a failure — still a step success per PRD §8.2). | unit | PRD §8.2 |
| `test_a_raising_sandbox_tool_is_captured_not_propagated` | An `ExecutionTool` whose `call()` raises is captured as an observation, not propagated; the event's `outcome="could_not_run"` (a genuine step failure — the sandbox never ran). | unit | PRD §8.2 |
| `test_a_raising_describe_access_falls_back_without_crashing` | A read tool whose `describe_access` raises still gets its `ToolCall` recorded; a fallback `ExternalDataAccess` (`system="unknown"`) stands in instead of crashing the loop. | unit | |
| `test_a_raising_describe_execution_falls_back_without_crashing` | A sandbox tool whose `describe_execution` raises produces a fallback `could_not_run` `ExecutionEvent`, still invariant-4 clean, instead of crashing the loop. | unit | |
| `test_one_turn_with_a_read_tool_and_a_sandbox_tool_splits_refs` | One LLM turn requesting both a read tool and a sandbox tool records one `ToolCall` and one `ExecutionEvent` with correctly split refs. | unit | |
| `test_outcome_is_step_limit_when_the_cap_stops_the_loop` | A model that requests tools forever is stopped at `step_limit`; `outcome="step_limit"` with a non-empty explanatory response. | unit | PRD §9.3 |
| `test_outcome_is_capacity_on_max_tokens` | A `stop_reason="max_tokens"` turn yields `outcome="capacity"` with "limit" in the response text. | unit | |
| `test_outcome_is_incomplete_on_an_empty_terminal_answer` | An empty terminal answer yields `outcome="incomplete"` with a non-empty fallback response (never an empty string to the user). | unit | |
| `test_write_tool_records_a_tool_call_and_a_linked_action_when_gate_open` | With `builder.open_write_gate()` called, a `WRITE` `ActionTool` call records a `ToolCall` (`access_mode="write"`) and a linked `ActionTaken` whose `tool_call_ref` points at it. | unit | Decision K |
| `test_write_tool_is_refused_when_gate_closed_with_no_side_effect` | With the gate closed (default), a `WRITE` tool call is refused: no `ToolCall`, no `ActionTaken`, no ref enters the `LoopResult`; the loop still completes off the refusal observation. | unit | Decision K |
| `test_describe_action_raising_falls_back_without_crashing_the_loop` | A write tool whose `describe_action` raises still gets its `ToolCall` recorded; a fallback `ActionTaken` (`system="unknown"`) stands in rather than crashing the loop. | unit | |
| `test_a_tool_claiming_both_execution_and_write_is_refused` | A structurally illegal tool (satisfies `ExecutionTool` AND declares `access_mode=WRITE`) is refused outright, even with the gate open — closes a shape that could otherwise bypass Decision K's gate via the execution branch (which has no gate check). | unit | Decision K, Invariant 4, python-reviewer/security finding |

---

## tests/unit/strategies/test_specialists.py

15 tests. Module under test: `chatbot.strategies.deep_agent.agents.base`
(`Specialist`, `SpecialistResult`, `run_specialist`) + `agents/researcher.py`,
`agents/writer.py`, `agents/reviewer.py` (block 4d — new file).

A specialist (Decision P4-A) is a scoped ReAct loop over the shared
`react/loop.py` machinery, not a single-shot call. `run_specialist` resolves
the model through the agent-override level of `models.yaml` (P4-C: all three
specialists run claude-sonnet-4-6), runs the loop, and records an
`AgentInvocation` built straight from the loop's returned ref tuples.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_run_specialist_returns_text_and_records_an_agent_invocation` | A no-tool run returns the loop's text with `outcome="completed"`; exactly one `AgentInvocation` is recorded with `agent="researcher"`, the given `purpose`, `outcome="success"` (schema wording), `started_at`/`ended_at` set, and `llm_call_refs` matching the trace's recorded `llm_calls`. | unit | P4-A |
| `test_run_specialist_resolves_the_model_via_the_agent_override` | The LLM call uses the per-agent override model (`agent:deep_agent.researcher`, sonnet), not the `deep_agent` strategy default (opus); `model_source` on the recorded `llm_call` reflects the agent-level source. | unit | P4-C |
| `test_run_specialist_sends_the_specialists_system_prompt` | The specialist's own `system_prompt` is passed as the `system` argument to the LLM call. | unit | |
| `test_run_specialist_threads_step_id_and_collects_tool_refs` | A `step_id` passed into `run_specialist` appears on the recorded `ToolCall` and on the `AgentInvocation`; `tool_call_refs` matches the tool call actually recorded. | unit | |
| `test_run_specialist_invocation_cross_refs_validate_clean` | After a tool-using specialist run, `builder.validate_cross_refs()` returns no findings — the recorded `AgentInvocation`'s refs are correct-by-construction. | unit | |
| `test_two_specialists_share_one_trace_without_ref_collisions` | Two specialists run against one shared `TraceBuilder` produce two `AgentInvocation` records whose `tool_call_refs`/`llm_call_refs` are pairwise disjoint (builder-owned refs); `validate_cross_refs()` still clean. | unit | |
| `test_run_specialist_maps_a_non_completed_outcome_honestly` | When the loop hits its step cap, the `SpecialistResult` and the recorded `AgentInvocation` both report `outcome="step_limit"` — not "success". | unit | |
| `test_run_specialist_records_an_error_invocation_when_the_llm_raises` | An LLM/client failure propagates (`RuntimeError` re-raised for the pipeline's trace-on-failure handler), but an `AgentInvocation` with `outcome="error"`, a set `ended_at`, and empty `llm_call_refs` is still recorded first — the delegation trail shows the specialist was launched and died. | unit | |
| `test_build_researcher_returns_a_read_scoped_specialist` | `build_researcher(tools=[...])` returns a `Specialist` named "researcher" carrying exactly the given (READ) tools and a non-empty hand-written system prompt. | unit | P4-A |
| `test_build_researcher_rejects_a_non_read_tool` | `build_researcher` raises `ValueError` (naming "researcher" and the offending tool) when given a WRITE or EXECUTE-access tool — structural read-scoping, not prompt-level. | unit | |
| `test_build_writer_is_toolless_and_single_shot` | `build_writer()` returns a `Specialist` with no tools, `step_limit=1`, and a system prompt instructing the `file=` output format (Decision K.1: `code_generator` is the writer's LLM output). | unit | Decision K.1 |
| `test_extract_files_parses_file_fenced_blocks` | `extract_files` parses multiple fenced blocks tagged `file=<relative-path>` into a `{path: contents}` dict, preserving each block's body verbatim. | unit | |
| `test_extract_files_ignores_plain_fences_and_handles_no_files` | A fenced code block with no `file=` tag is ignored (not treated as a file); text with no fences at all, or an empty string, yields `{}`. | unit | |
| `test_extract_files_last_block_wins_for_a_repeated_path` | Two fenced blocks tagged with the same `file=` path: the later block's contents win in the returned dict. | unit | |
| `test_build_reviewer_is_read_scoped_and_defaults_to_no_tools` | `build_reviewer()` defaults to no tools with a non-empty system prompt; passing READ tools is accepted; a WRITE tool is rejected the same way `build_researcher` rejects one. | unit | |

---

## tests/unit/strategies/test_planning.py

16 pytest cases (6 `def`s; one is parametrised with 11 cases). Module under
test: `chatbot.strategies.deep_agent.planning` (block 4e — new file)

The lead's planning-call helpers: parsing the LLM's strict JSON plan into a
type-checked `ParsedPlan`, the content hash that anchors Decision K's
approve-then-execute integrity check, and the human-facing plan presentation.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_parse_plan_text_parses_a_valid_plan` | A well-formed JSON plan parses into a `ParsedPlan` with the correct summary and typed `StoredStep`s. | unit | |
| `test_parse_plan_text_tolerates_prose_and_code_fences` | JSON surrounded by prose or a code fence still parses (only the outermost `{...}` span is used). | unit | |
| `test_parse_plan_text_defaults_required_and_depends_on` | A step omitting `required`/`depends_on` defaults to `required=True`, `depends_on=()`. | unit | |
| `test_parse_plan_text_rejects_malformed_plans` [11 parametrised cases] | Each malformed input (no JSON, invalid JSON, empty summary, non-list steps, non-dict step, non-int/bool id, empty agent, blank task, non-bool required, non-int depends_on entries) raises `ValueError` with a message matching the expected reason. | unit | Untrusted-LLM-output boundary |
| `test_plan_hash_is_stable_and_content_sensitive` | `plan_hash_for` returns the same hash for identical content and a different hash when the content changes. | unit | Decision K |
| `test_present_plan_lists_steps_and_asks_for_confirmation` | `present_plan` lists every step (agent, task, optional/dependency annotations) and ends with a confirmation prompt. | unit | Decision K |

---

## tests/unit/strategies/test_deep_agent.py

21 tests. Module under test: `chatbot.strategies.deep_agent.strategy`
(`DeepAgentStrategy`) (block 4e — full rewrite, replaces the block 4-seam
stub; block D14-c added 3 progress-emission tests; D15 added 6 tests for the
multi-turn plan-refinement dialogue). Also backfills
`test_writer_step_self_verifies_in_the_sandbox`, which landed with the K.1
self-verifying-writer revision (flagship gating e2e block) but was never
added to this registry until now — the same undocumented-test-addition
pattern flagged elsewhere in this file's coverage notes.

Runs entirely offline on `FakeLLMClient`. Turn 1 is one planning LLM call
(recognised by its system-prompt prefix); turn 2+ carries an explicit
`ApprovalIntent` (Decision D15) — only `APPROVE` hashes the plan, opens the
write gate, and delegates to the block-4d specialists in dependency order via
`run_specialist`; `SUGGEST_CHANGES`/`ASK`/`CANCEL` never touch the gate.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_strategy_name_is_deep_agent` | `DeepAgentStrategy.name` is `"deep_agent"`. | unit | |
| `test_turn_one_plans_with_one_llm_call_and_pauses` | Turn 1 makes exactly one lead LLM call, persists the plan with its steps and content hash, presents it step-by-step, pauses at `AWAITING_INPUT` with `pending_plan_id` set, and records a `proposed`/`awaiting_confirmation` trace `Plan` with a passing structural checkpoint; `actions_taken == ()`. | unit | Decision K, P4-B |
| `test_deep_path_composes_always_on_tiers_and_records_skills_resolved` | D10: the strategy + org always-on skill tiers reach both the lead's planning system prompt and the resumed specialist's system prompt; `skills_resolved` records the org/strategy tiers with `user_skills` empty (on-demand only). | unit | D10 |
| `test_turn_one_with_unparseable_plan_fails_honestly` | An LLM response with no parseable JSON plan returns an honest failure, stores nothing on disk, and records a halted "plan" validation checkpoint. | unit | |
| `test_turn_one_with_an_invalid_plan_fails_honestly` | A structurally invalid plan (step assigned to an unregistered agent) fails honestly, stores nothing, and the checkpoint names the bad agent. | unit | |
| `test_continuation_approves_executes_and_synthesises` | Turn 2 approves the plan, opens the write gate, executes both steps via their specialists, synthesises a final answer, and records: approved plan on disk, `llm_calls` for researcher/writer/lead in order, `AgentInvocation`s with correct `step_id`s, a `complete`/`approved_version=1` trace `Plan` with per-step result blobs, `actions_taken == ()` (no write tools wired in 4e), a passing `cross_refs` audit, and a `not_applicable` `action` audit checkpoint. | unit | Decision K, K.1 |
| `test_turn_one_emits_a_plan_proposed_progress_event` | Turn 1 emits exactly one `plan_proposed` progress event via `on_progress`, carrying the plan summary as `detail`. | unit | D14-c |
| `test_continuation_emits_the_full_milestone_sequence` | Turn 2 emits the full milestone sequence in order — `plan_approved`, `step_started`/`step_finished` per step (with `step_id`/`agent` on the start event), `synthesising`, `done` (`detail="complete"`). | unit | D14-c |
| `test_a_raising_progress_callback_never_breaks_the_run` | A progress callback that raises on every call does not break or interrupt the turn — the run still completes normally and returns the expected response. | unit | D14-c |
| `test_dependent_step_receives_the_result_of_its_dependency` | The writer step's task message includes the researcher's (its dependency's) result text. | unit | |
| `test_writer_step_self_verifies_in_the_sandbox` | With the strategy's execution tools wired, the writer runs its generated code in the sandbox before delivering; the run is recorded as one `ExecutionEvent` attributed to the writer's plan step (`step_id`), grouped under the writer's `AgentInvocation`, and produces no `ActionTaken` (execute is not write). | unit | K.1 revision |
| `test_a_failed_required_step_stops_execution_and_reports` | A required step that fails (hits its own step-limit cap) stops execution, marks the remaining step `not_run`, skips synthesis, and reports the failure by step id and agent. | unit | PRD §8 |
| `test_continuation_with_a_missing_plan_fails_gracefully_to_idle` | Resuming with a `pending_plan_id` that has no stored plan returns gracefully to `IDLE` instead of wedging. | unit | |
| `test_approving_a_stepless_plan_halts_without_opening_the_gate` | D15 lean model: a proposed plan carries no stored hash, so there is no between-turns tamper check; a step-less plan (a hand-edited/pre-4e file) approved via `ApprovalIntent.APPROVE` still halts before opening the write gate — no specialist runs, and a halted `"plan_has_steps"` checkpoint is recorded. Renamed from `test_continuation_with_a_tampered_plan_never_executes` (D15 dropped the tamper check this test used to cover). | unit | Decision K, D15 |
| `test_a_missing_intent_defaults_to_refine_never_approve` | THE FOOTGUN REGRESSION TEST: a continuation with no explicit `ApprovalIntent` stays paused at `AWAITING_INPUT` (never executes) — the write gate stays closed and no specialist runs, closing the 2026-07-13 "any message approves" bug. | unit | D15 |
| `test_suggest_changes_revises_the_plan_in_place_and_repauses` | `ApprovalIntent.SUGGEST_CHANGES` revises the SAME plan id in place (a fresh lead call produces a different step set), re-pauses at `AWAITING_INPUT`, records a user-driven `"revised"` `PlanRevision` with the change text, and never opens the write gate. | unit | D15 |
| `test_suggest_changes_emits_a_plan_revised_milestone` | A `SUGGEST_CHANGES` turn emits exactly one `plan_revised` progress event via `on_progress`. | unit | D15 |
| `test_a_revision_that_fails_to_parse_keeps_the_current_plan` | An unparseable revise-call response is an honest failure: the ORIGINAL plan is left untouched on disk, the turn re-pauses, and a halted "plan" checkpoint is recorded. | unit | D15 |
| `test_ask_answers_and_keeps_the_plan_paused_unchanged` | `ApprovalIntent.ASK` answers a question about the plan (a `plan_discussion` agent invocation) without touching the stored plan or its step count; the turn re-pauses, gate closed, no specialist runs. | unit | D15 |
| `test_cancel_discards_the_plan_to_idle_with_no_llm_call` | `ApprovalIntent.CANCEL` discards the plan (`status="cancelled"`) and returns to `IDLE` with NO LLM call at all, emitting a `plan_cancelled` progress event. | unit | D15 |
| `test_an_already_approved_plan_is_not_reexecuted` | Resuming a plan already marked `approved` (e.g. after a crash post-approval) is refused rather than re-executed — the write gate never opens a second time — even on an explicit re-`APPROVE` (the status guard runs before the intent branch). | unit | Decision K, D15 |

---

## tests/unit/strategies/test_plan_store.py

8 tests. Module under test: `chatbot.strategies.deep_agent.plan_store`
(`PlanStore`, `StoredPlan`, `StoredStep`)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_get_returns_none_for_an_unknown_plan` | `get` returns `None` when no file exists for the given plan id. | unit | |
| `test_save_then_get_round_trips_the_plan` | A saved `StoredPlan` round-trips unchanged through `get`. | unit | |
| `test_save_persists_approval_fields` | `status="approved"` and `approved_at_turn` survive a save/load cycle. | unit | |
| `test_stored_plan_is_frozen` | `StoredPlan` is a frozen dataclass; attribute assignment raises `FrozenInstanceError`. | unit | |
| `test_unsafe_plan_id_is_rejected` | A traversal-style plan id (e.g. `../../etc/passwd`) is rejected with `ValueError` before touching the filesystem. | unit | Security |
| `test_corrupt_plan_file_raises_a_path_bearing_value_error` | A plan file missing required keys raises `ValueError` naming the file path, not a bare `KeyError`. | unit | |
| `test_save_then_get_round_trips_steps_hash_and_version` | block 4e: a plan with `steps`, `plan_hash`, and `version` round-trips those fields unchanged. | unit | Decision K |
| `test_a_pre_4e_plan_file_without_steps_still_loads` | A pre-4e plan file on disk (no `steps`/`plan_hash`/`version` keys, block 4-seam shape) still loads, with those fields defaulted (`steps=()`, `plan_hash=""`, `version=1`) rather than crashing. | unit | Forward-compat |

---

## tests/unit/tools/test_skill_tool.py

10 tests. Module under test: `chatbot.tools.skill_tool` (Phase 3 — new file; Phase 5/D13 replaced the scraped-first-line preview with the `description` field)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_skill_tool_is_a_read_tool` | `SkillTool.name` is "user_skills" and `access_mode` is `AccessMode.READ`. | unit | D10 |
| `test_input_schema_makes_name_optional` | The JSON schema has a `name` property but `required` is empty (the name parameter is optional). | unit | |
| `test_call_without_a_name_lists_skills_with_descriptions` | Calling with `{}` returns a `skills` list with name, version, and the stored `description`. | unit | D13, renamed from `..._with_preview` |
| `test_call_with_an_empty_name_also_lists` | An explicit empty-string `name` is treated the same as no name (returns the list). | unit | |
| `test_call_with_a_name_returns_the_full_body` | Calling with `{"name": "brevity"}` returns the full skill body. | unit | |
| `test_call_with_an_unknown_name_returns_an_error_and_available_names` | An unrecognised name returns `{"error": ..., "available": [<names>]}`. | unit | |
| `test_call_with_no_skills_returns_an_empty_list` | When the user has no skills, the tool returns `{"skills": []}`. | unit | |
| `test_call_reads_user_skills_fresh_each_time` | A change to the backing store between calls is reflected without re-creating the SkillTool (no internal caching). | unit | Decision E |
| `test_call_rejects_a_non_string_name` | Passing a non-string `name` (e.g. 7) returns an error containing "string". | unit | |
| `test_a_skill_without_a_description_shows_a_placeholder` | A skill fragment with no stored `description` shows the `"(no description)"` placeholder — deliberately NOT a scraped first line. | unit | D13, replaces `test_preview_truncates_a_long_first_line_at_the_limit` |

---

## tests/unit/tools/test_mcp_config.py

10 tests. Module under test: `chatbot.tools.mcp_config` (new, Phase 5 —
config-driven MCP registration)

`McpConfig` — the loader for `config/mcp.yaml`'s per-server CONNECTION specs
(command/args/required_env only; no tool schemas), mirroring the
`config/models.yaml` resolver pattern. Every test writes a fixture YAML into
`tmp_path` and loads it via `McpConfig.from_file`; no MCP server is spawned.
Covers the parse-error/degrade-cleanly edge cases found by python-reviewer
during this pass (a present-but-null field must not raise a raw `TypeError`;
a scalar where a list is expected must raise a clear, named `ValueError`).

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_server_names_lists_declared_servers` | `server_names()` returns every server key declared under `servers:`. | unit | |
| `test_build_server_params_shape_and_env_passthrough` | `build_server_params(name)` returns an `mcp.StdioServerParameters` with `command`/`args` from the config and `env` set to a copy of the full process environment (so a `docker run -e VAR` picks up a secret from the daemon env without it ever landing on argv). | unit | |
| `test_build_server_params_unknown_server_errors` | Requesting params for a server name absent from the config raises `ValueError` ("unknown MCP server"). | unit | |
| `test_require_env_raises_and_names_only_the_variable` | `require_env(name)` raises `RuntimeError` naming the missing variable when a required env var is unset — the message never contains a `VAR=value` form (no secret leak). | unit | |
| `test_require_env_passes_when_set` | `require_env(name)` does not raise once the required variable is set. | unit | |
| `test_missing_servers_mapping_errors` | A config document with no `servers:` mapping raises `ValueError` ("no 'servers'"). | unit | |
| `test_non_mapping_document_errors` | A YAML document that parses to a list (not a mapping) raises `ValueError` ("must be a mapping"). | unit | |
| `test_missing_command_errors` | A server entry with no `command` field raises `ValueError` ("no 'command'") when building its params. | unit | |
| `test_null_args_and_required_env_degrade_to_empty` | A present-but-null `args:`/`required_env:` field (valid YAML, parses to `None`) degrades to an empty list rather than raising a raw `TypeError`. | unit | regression test for a python-reviewer finding this pass |
| `test_non_list_required_env_errors` | A bare string where `required_env` expects a list raises a clear `ValueError` ("must be a list") instead of silently iterating per-character. | unit | regression test for a python-reviewer finding this pass |

---

## tests/unit/tools/test_github_mcp.py

2 tests. Module under test: `chatbot.tools.github_mcp` (Phase 5 — config-driven
MCP registration)

`build_github_mcp_client` now sources its connection spec from an injected
`McpConfig` instead of the deleted `_IMAGE`/`_DOCKER_ARGS` constants, and its
PAT check is `McpConfig.require_env("github")` in place of the old inline
check. Both tests stay offline — `McpClient` construction is lazy, so no
Docker subprocess is spawned.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_build_github_client_requires_the_pat` | With the PAT env var unset, `build_github_mcp_client(config)` raises `RuntimeError` naming `GITHUB_PERSONAL_ACCESS_TOKEN`. | unit | |
| `test_build_github_client_constructs_lazily_from_config` | With the PAT set, `build_github_mcp_client(config)` returns an `McpClient` built from the config's server params, with no Docker spawn yet (`server_version is None`). | unit | |

---

## tests/unit/tools/test_mcp_client.py

14 tests. Module under test: `chatbot.tools.mcp_client` (block 4b; REWRITTEN
Phase 5 — MCP-SDK swap; +4 tests Phase 5 close-out for `extract_resource_text`
and JSON-serialisable result dicts, D16)

**Phase 5, MCP-SDK swap (2026-07-20-ish):** `McpClient` is now a synchronous
facade over the official `mcp` Python SDK's `ClientSession`
(`mcp.client.stdio.stdio_client`), replacing WS1's hand-rolled stdio/JSON-RPC
2.0 speaker (Decision K.1 option-b, unchanged: still WS1's own in-process
client, not the Anthropic SDK's MCP connector — trace ownership is preserved).
This file was rewritten accordingly: it no longer tests hand-rolled JSON-RPC
framing (id-matching, notification-skip, line-delimited parsing — now the
SDK's job) or `StdioTransport`'s bespoke robustness (that class is gone). It
now exercises the sync-facade/async-bridge behaviour against a tiny local
`FastMCP` test server run as a real subprocess (offline, no Docker/network),
plus keeps the `extract_text_content` unit tests as-is.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_server_version_is_none_until_first_use` | `server_version` is `None` before any `initialize`/`call_tool`, matching the old client's lazy-handshake behaviour. | unit | |
| `test_call_tool_auto_initializes_and_returns_the_result_dict` | `call_tool` auto-initialises the session and returns the `{"content": [...], "isError": ...}` dict shape tools already expect. | unit | |
| `test_a_server_tool_error_sets_isError_without_raising` | A tool-level error from the server sets `isError: True` in the returned dict rather than raising. | unit | |
| `test_close_resets_the_handshake_so_reuse_rehandshakes` | After `close()`, `server_version` is cleared and the next `call_tool` re-initialises against a freshly spawned server. | unit | |
| `test_client_is_a_context_manager` | `McpClient` used as a context manager tears down the session (and its subprocess) on exit. | unit | |
| `test_a_dead_session_is_respawned_on_the_next_call` | If the background session dies between calls, the next `call_tool` self-heals by respawning rather than hanging or raising forever. | unit | new behaviour vs. the old client |
| `test_drain_queue_fails_pending_calls_and_ignores_the_sentinel` | On worker shutdown, `_drain_queue` sets an exception on every still-pending call future and ignores the `None` shutdown sentinel. | unit | async-bridge robustness, python-reviewer finding |
| `test_a_bad_server_command_raises_mcp_error` | An unspawnable server command surfaces `McpError` rather than hanging the caller. | unit | |
| `test_extract_text_content_concatenates_text_blocks` | `extract_text_content` concatenates `text`-type content blocks, ignoring non-text blocks (e.g. `image`). | unit | unchanged from the pre-rewrite client |
| `test_extract_text_content_is_empty_for_missing_or_bad_content` | Missing, non-list, or non-string-text content all yield `""` rather than raising. | unit | unchanged from the pre-rewrite client |
| `test_extract_text_content_ignores_embedded_resource_bodies` | `extract_text_content` does not fold an embedded resource's `text` into its result — a caller wanting the server's status-line message never silently gets the file body too. | unit | D16 |
| `test_extract_resource_text_concatenates_embedded_resource_bodies` | `extract_resource_text` concatenates `resource.text` across embedded-resource blocks — the github-mcp-server's actual file-body channel. | unit | D16 |
| `test_extract_resource_text_is_empty_for_missing_or_bad_content` | Missing content, a binary resource (`blob`, no `text`), or no resource block at all all yield `""` from `extract_resource_text`. | unit | D16 |
| `test_a_result_dict_is_plain_json_serialisable` | `_result_to_dict`'s output round-trips through `json.dumps` even when a block carries a pydantic `AnyUrl` (an embedded resource's `uri`), which `model_dump(mode="json")` renders as a plain string. | unit | D16, react-loop `json.dumps` safety |

---

## tests/unit/tools/test_github_read_tool.py

11 tests. Module under test: `chatbot.tools.github_read_tool` (block 4b;
+4 tests Phase 5 close-out for the D16 file-body fix)

`GitHubReadTool` — a READ `ExternalDataTool` over WS1's MCP client, wrapping the
github-mcp-server's `get_file_contents`. Since the Phase 5 MCP-SDK swap, tests
inject `tests.helpers.FakeMcpClient` (the narrow `call_tool` surface) at the
client level rather than scripting a fake JSON-RPC transport — same
assertions, simpler doubles; no subprocess, no network either way.

**D16 fix (2026-07-29):** the github-mcp-server answers a file read with a
plain text block carrying only a status line PLUS an embedded resource block
carrying the actual body; a directory listing has no resource block. The tool
now classifies on resource presence/text-key rather than truthiness, so a
genuinely empty (0-byte) file is distinguished from a binary file rather than
both collapsing to the old bug (the status line returned as if it were the
file's content).

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_is_a_read_external_data_tool` | The tool satisfies `ExternalDataTool`, `access_mode` is `AccessMode.READ`, `tool_type` is "mcp", `source` is "github". | unit | |
| `test_input_schema_requires_owner_repo_path` | The JSON schema requires `owner`, `repo`, and `path`. | unit | |
| `test_call_invokes_get_file_contents_and_returns_the_file_body` | `call` sends a `get_file_contents` `tools/call` and returns the embedded resource's text as the file body — not the status-line text block (the D16 regression case). | unit | D16 |
| `test_call_returns_a_directory_listing_from_the_text_block` | With no resource block in the result, `content` is the plain text block itself (a directory listing). | unit | D16 |
| `test_call_truncates_an_oversized_file_body_and_flags_it` | A body over `MAX_CONTENT_CHARS` is truncated to the cap and `truncated: true` is set. | unit | D16 |
| `test_call_returns_an_empty_body_for_a_genuinely_empty_file` | A resource carrying `text: ""` returns `content: ""` (an authoritative empty body), not a binary-file error and not the status line. | unit | D16 |
| `test_call_reports_a_binary_file_it_cannot_render_as_text` | A resource with no `text` key (only `blob`) returns an explicit `{"error": ...}` naming the path as binary, rather than base64 noise or a silent empty string. | unit | D16 |
| `test_call_forwards_optional_ref` | An optional `ref` (branch/commit) param is forwarded to the MCP call. | unit | |
| `test_call_validates_required_params_without_calling_the_server` | A missing required param (`path`) returns an error without making a `tools/call`. | unit | |
| `test_call_maps_an_mcp_tool_error_to_a_correctable_error` | An MCP-level tool error (`isError: True`) is mapped to a `{"error": ...}` result the caller can act on. | unit | |
| `test_describe_access_records_a_read_of_one_target` | `describe_access` returns an `ExternalDataAccess` with `system="github"`, `access_mode="read"`, `records_accessed=1`, and a scope naming the repo and path. | unit | |

---

## tests/unit/tools/test_github_write_tool.py

7 tests. Module under test: `chatbot.tools.github_write_tool` (block 4b)

`GitHubWriteTool` — a WRITE `ActionTool` over WS1's MCP client, wrapping the
github-mcp-server's `create_issue`. Covers the tool in isolation (identity,
validation, call shaping, the `ActionTaken` it builds); loop-level write-gate
enforcement is covered in `test_react_loop.py`, where the gate lives. Since
the Phase 5 MCP-SDK swap, tests inject `tests.helpers.FakeMcpClient` at the
client level instead of a fake JSON-RPC transport — same assertions.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_is_a_write_action_tool` | The tool satisfies `ActionTool`, `access_mode` is `AccessMode.WRITE`, `tool_type` is "mcp", `source` is "github". | unit | Decision K |
| `test_input_schema_requires_owner_repo_title` | The JSON schema requires `owner`, `repo`, and `title`. | unit | |
| `test_call_invokes_create_issue` | `call` sends a `create_issue` `tools/call` with the right arguments. | unit | |
| `test_call_validates_title_without_calling_the_server` | A missing `title` returns an error without making a `tools/call`. | unit | |
| `test_call_maps_mcp_error_to_correctable_error` | An MCP-level tool error is mapped to a `{"error": ...}` result. | unit | |
| `test_describe_action_records_a_reversible_write_linked_to_its_tool_call` | `describe_action` returns an `ActionTaken` with `system="github"`, `operation="create_issue"`, `target="owner/repo"`, `access_mode="write"`, `result_status="success"`, `reversible=True`, and the passed-through `tool_call_ref`/`invoked_by_agent`/`step_id`. | unit | Decision K |
| `test_describe_action_marks_a_failed_write_as_error` | A result containing `"error"` produces an `ActionTaken` with `result_status="error"` and the error message carried through. | unit | |

---

## tests/unit/tools/test_github_flagship_write_tools.py

17 cases (14 defs — 1 parametrised x4). Module under test:
`chatbot.tools.github_write_tool` (flagship groundwork — new tools in an
existing block-4b file: `GitHubCreateBranchTool`, `GitHubPushFilesTool`,
`GitHubCreatePullRequestTool`)

The three writes the D12 gating journey needs, completing the gated write path
started at block 4b. Same seam as `test_github_write_tool.py`: since the
Phase 5 MCP-SDK swap, a `FakeMcpClient` (the narrow `call_tool` surface)
injected as the client, no subprocess, no network. `push_files` is the one
carrying model-generated paths, so its rejection-before-any-MCP-call
behaviour (unsafe path, protected branch) is covered explicitly.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_create_branch_is_a_write_action_tool` | `GitHubCreateBranchTool` satisfies `ActionTool`, `access_mode` WRITE, name `github_create_branch`. | unit | |
| `test_create_branch_calls_mcp_with_optional_from_branch` | `call` sends `create_branch` with owner/repo/branch and an optional `from_branch`. | unit | |
| `test_create_branch_validates_before_calling_the_server` | A missing `branch` returns an error without any `tools/call`. | unit | |
| `test_create_branch_action_targets_repo_at_branch` | `describe_action` returns an `ActionTaken` with `target="o/r@feat-x"`, `result_status="success"`, `reversible=True`. | unit | |
| `test_push_files_translates_the_files_map_for_mcp` | `call` translates a `{path: contents}` object into the MCP `files` list shape and forwards the commit message. | unit | |
| `test_push_files_rejects_an_unsafe_path_without_calling_the_server` | A traversal path (`../escape.py`) in `files` is rejected — naming the offending path — before any `tools/call`. | unit | |
| `test_push_files_refuses_a_protected_branch` | 4 parametrised branch values (`main`, `master`, `MAIN`, `" main "`) are all refused with a "protected" error and no `tools/call` — case/whitespace-insensitive. | unit | D12 |
| `test_push_files_rejects_an_empty_files_map` | An empty or non-dict `files` value is rejected. | unit | |
| `test_push_files_rejects_non_string_content` | Non-string file content is rejected. | unit | |
| `test_push_files_action_targets_repo_at_branch` | `describe_action` returns `operation="push_files"`, `target="o/r@feat-x"`, `reversible=True`. | unit | |
| `test_create_pull_request_calls_mcp` | `call` sends `create_pull_request` with owner/repo/title/head/base/body. | unit | |
| `test_create_pull_request_requires_head_and_base` | Missing `head`/`base` returns an error without any `tools/call`. | unit | |
| `test_create_pull_request_action_targets_the_merge_direction` | `describe_action` returns `target="o/r:feat-x->main"`, `result_status="success"`, `reversible=True`. | unit | |
| `test_failed_mcp_write_maps_to_error_action` | An MCP-level error result maps to `describe_action`'s `result_status="error"` with the error message carried through. | unit | |

---

## tests/unit/tools/test_jira_stub.py

6 tests. Module under test: `chatbot.tools.jira_stub` (Phase 3 — new file;
showcase preparation added the two provenance/error-handling rows)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_jira_stub_is_a_read_tool` | `JiraSearchIssuesStub.name` is "jira_search_issues" and `access_mode` is `AccessMode.READ`. | unit | |
| `test_input_schema_requires_jql` | The JSON schema requires the `jql` field. | unit | |
| `test_call_echoes_the_query_and_returns_canned_issues` | `call` returns the `jql` query, a non-empty `issues` list, and `stub=True`. | unit | |
| `test_canned_issues_have_a_stable_shape` | Every canned issue has at least `key`, `summary`, and `status` keys. | unit | |
| `test_a_jira_error_becomes_a_correctable_observation_not_a_raise` | A `JiraError` from an injected (e.g. real, unreachable) source becomes a `{"error": ...}` observation the model can react to, not a raise. | unit | |
| `test_stub_flag_reflects_source_provenance` | `call`'s `stub` field is `True` for the canned source and `False` for an injected live source. | unit | |

---

## tests/unit/tools/test_jira_source.py

5 tests. Module under test: `chatbot.tools.jira_source` (block D14-a — new file)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_default_source_spans_multiple_statuses` | The default canned issue set spans at least two distinct statuses (a meaningful board needs more than one column populated). | unit | |
| `test_board_issues_carry_key_summary_status_and_url` | `board_issues()` returns `JiraIssue` records with non-empty `key`/`summary`/`status`/`url`. | unit | |
| `test_search_issues_returns_the_agent_tool_shape` | `search_issues(jql)` returns the historical agent-tool dict shape — exactly `key`/`summary`/`status` keys (no `url`). | unit | |
| `test_stub_reads_from_the_injected_source` | `JiraSearchIssuesStub(source=...)` reads from an injected `JiraSource`, proving the "one source, two consumers" split (Decision D14). | unit | |
| `test_stub_defaults_to_the_shared_source` | `JiraSearchIssuesStub()` with no injection falls back to the module-level `DEFAULT_JIRA_SOURCE`. | unit | |

---

## tests/unit/tools/test_jira_real.py

14 tests. Module under test: `chatbot.tools.jira_real` (showcase preparation
— new file). Drives a real `httpx.Client` over `httpx.MockTransport` — no
network — so request-building and Jira-JSON parsing are exercised together.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_board_issues_parse_into_jira_issues_with_urls` | `board_issues()` parses a Jira search response into `JiraIssue` records with a browse URL per issue. | unit | |
| `test_board_query_scopes_to_the_project` | The board query's JQL scopes to the configured `project_key`. | unit | |
| `test_search_issues_returns_the_agent_tool_shape_and_passes_the_jql` | `search_issues(jql)` passes the given JQL through verbatim and returns the historical agent-tool `key`/`summary`/`status` shape (no `url`). | unit | |
| `test_missing_fields_fall_back_to_safe_defaults` | An issue with no `fields` still parses, with `summary=""` and `status="Unknown"`. | unit | |
| `test_an_http_error_becomes_a_jira_error_without_leaking` | A non-2xx response becomes a `JiraError` whose message never contains the API token. | unit | |
| `test_a_transport_error_becomes_a_jira_error` | An `httpx` transport-level error (e.g. connection failure) becomes a `JiraError`, not an uncaught exception. | unit | |
| `test_a_200_with_an_unexpected_shape_becomes_a_jira_error` | A 200 response with a non-dict JSON body (e.g. a wrong-endpoint proxy page) becomes a `JiraError`, not an `AttributeError`. | unit | |
| `test_odd_issue_entries_are_skipped_not_crashed` | A malformed (non-dict) issue entry in the response is skipped rather than crashing the whole parse. | unit | |
| `test_close_closes_the_underlying_client` | `close()` closes the injected `httpx.Client`. | unit | |
| `test_build_jira_source_rejects_non_https` | `build_jira_source` falls back to the stub for a non-`https` base URL (cleartext Basic auth would expose the token). | unit | |
| `test_real_source_reports_live_true` | `RealJiraSource.live` is `True`. | unit | |
| `test_build_jira_source_returns_real_when_fully_configured` | `build_jira_source` returns a `RealJiraSource` when `use_real=True` and all four fields are present and valid. | unit | |
| `test_build_jira_source_falls_back_to_stub_when_flag_off` | `build_jira_source` returns the canned stub when `use_real=False`, regardless of the other fields. | unit | |
| `test_build_jira_source_falls_back_when_a_field_is_missing` | A half-configured set of credentials (e.g. an empty token) falls back to the stub rather than going live. | unit | |

---

## tests/unit/web/test_jira_board.py

7 tests. Module under test: `chatbot.web.jira_board` + `chatbot.web.app`
(block D14-a — new file; showcase preparation added the 502 row)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_board_groups_issues_into_status_columns` | `GET /api/jira/board` groups issues by status into the correct columns. | unit | |
| `test_columns_follow_a_fixed_order_then_unknown_statuses` | Columns lead with the fixed order (Open, In Progress, Done); any unknown status is appended after. | unit | |
| `test_issue_payload_shape_is_key_title_url_status` | Each issue in the response has exactly `key`/`title`/`url`/`status`. | unit | |
| `test_empty_fixed_columns_are_still_present` | The three fixed columns are present (empty list) even when no issue has that status, so the UI renders a stable layout. | unit | |
| `test_board_does_not_go_through_the_pipeline` | `create_app()` with no pipeline still serves the board — proves the board is a plain adapter (no LLM/routing/trace). | unit | |
| `test_board_returns_502_when_the_real_backend_fails` | A `JiraError` raised by a real source becomes a friendly 502, not an unhandled 500. | unit | |
| `test_create_app_without_a_source_uses_the_default` | `create_app()` with no injected source falls back to `DEFAULT_JIRA_SOURCE` (the branch `demos/serve.py`'s module-level app actually exercises). | unit | |

---

## tests/unit/web/test_chat.py

18 tests. Module under test: `chatbot.web.chat` + `chatbot.web.app` (block
D14-b — new file; block D14-c added the `POST /api/chat/stream` SSE tests;
D15 added 5 tests for the four-affordance plan card + explicit-intent
dialogue; Phase 5 added 3 tests for text attachments)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_fast_message_replies_idle_with_no_plan` | `POST /api/chat` on a fast-routed message returns a response + trace_id, state "idle", no plan, `awaiting_approval` False. | unit | |
| `test_deep_request_returns_a_plan_card_awaiting_approval` | A deep-routed message returns state "awaiting_input", `awaiting_approval` True, and a `pending_plan_id` matching the returned plan card. | unit | |
| `test_plan_steps_expose_agent_task_and_dependencies` | Each plan-card step exposes exactly `id`/`agent`/`task`/`required`/`depends_on`, with non-empty `agent`/`task`. | unit | |
| `test_approving_resumes_the_plan_and_completes` | A follow-up message carrying an explicit `intent="approve"` (Decision D15 — approval is a structured intent, not any message) resumes and executes the plan — turn 2 returns state "idle", no plan, no `pending_plan_id`. | unit | Decision K.1, D15 |
| `test_a_free_text_message_during_a_pause_does_not_approve` | THE FOOTGUN: a message with no explicit intent typed during a pause does NOT approve — it refines and re-pauses (`awaiting_input`, `awaiting_approval` True, same `pending_plan_id`), never silently executing. | unit | D15 |
| `test_suggest_changes_returns_a_revised_plan_card` | `intent="suggest_changes"` re-pauses with the REVISED plan card (a different step count than the original). | unit | D15 |
| `test_cancel_discards_the_plan_and_returns_to_idle` | `intent="cancel"` returns state "idle", no plan, no `pending_plan_id`, `awaiting_approval` False. | unit | D15 |
| `test_plan_card_exposes_the_version` | The plan card's `plan.version` field is present and starts at 1. | unit | D15 |
| `test_a_garbage_intent_is_rejected_not_coerced` | An unrecognised `intent` string (e.g. `"execute_now_please"`) is a 422 at the pydantic boundary — never coerced toward approval. | unit | D15 |
| `test_unsafe_conversation_id_is_rejected` | A path-traversal `conversation_id` (e.g. `../../etc/passwd`) is rejected 422 at the boundary, never reaching the store. | unit | |
| `test_overlong_conversation_id_is_rejected` | A `conversation_id` beyond the 128-char cap is rejected 422 (an unbounded all-alnum id would otherwise blow the OS path limit at write time). | unit | |
| `test_stream_of_a_fast_turn_shows_activity_then_a_result` | `POST /api/chat/stream` on a fast-routed message yields a `thinking` progress SSE frame first (so the UI isn't blank even on the single-call path), then a final `result` frame with state "idle" and no plan. | unit | D14-c |
| `test_stream_of_a_deep_turn_emits_progress_then_result` | A deep-routed stream yields at least one `progress` frame (starting with `plan_proposed`) followed by a final `result` frame with `awaiting_approval` True and a populated plan. | unit | D14-c |
| `test_stream_rejects_an_unsafe_conversation_id` | `POST /api/chat/stream` with a path-traversal `conversation_id` is rejected 422 at the same boundary as the non-streaming endpoint, before the turn runs. | unit | D14-c |
| `test_a_failed_plan_reload_degrades_instead_of_500` | A plan-store read failure after a successful deep-agent turn degrades to 200 with no plan card (not `awaiting_approval`) instead of a 500 — the turn already ran and must not be lost. | unit | |
| `test_to_pipeline_attachments_enriches_metadata` | `_to_pipeline_attachments` derives `size_bytes` and `sha256` from the actual attachment content (not a client-supplied value) and carries `processor_used="text"`. | unit | Phase 5 |
| `test_a_text_attachment_is_accepted_and_answered` | `POST /api/chat` with a text attachment routes to react and returns a normal response — no honest-refusal message. | unit | Phase 5 |
| `test_too_many_attachments_is_rejected` | More than 10 attachments on `ChatRequest` is a 422 at the Pydantic boundary. | unit | Phase 5 |

---

## tests/unit/web/test_conversations.py

9 tests. Module under test: `chatbot.web.conversations` (Phase 5 — new file,
conversation persistence + reopen)

`ConversationService` behind `GET /api/conversations` and
`GET /api/conversations/{id}`, exercised through a `TestClient` over
`create_app(conversation_service=...)`. Fully offline — a `ConversationStore` +
`PlanStore` seeded directly over `tmp_path`; a pure read projection, never
writes.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_empty_store_lists_nothing` | `GET /api/conversations` on an empty store returns `{"conversations": []}`. | unit | |
| `test_list_orders_by_recency_with_preview_and_count` | Two saved conversations are returned newest-first (by file mtime), each with the first user message as `preview` and the correct `message_count`. | unit | |
| `test_preview_falls_back_when_no_user_message` | A conversation with only an assistant turn (no user message) shows `preview` as `"New conversation"` rather than empty. | unit | |
| `test_list_skips_a_malformed_file_instead_of_500` | A valid-JSON-but-wrong-shape conversation file alongside a good one is skipped (logged), not a 500 — the good conversation still lists. | unit | regression |
| `test_get_returns_the_full_history` | `GET /api/conversations/{id}` on an idle conversation returns the full `{role, content}` history, `state`, `plan: null`, `awaiting_approval: false`. | unit | |
| `test_get_resolves_the_plan_for_a_paused_conversation` | A conversation `AWAITING_INPUT` with a `pending_plan_id` resolves the matching `StoredPlan` into a plan card (`awaiting_approval: true`), the same shape `POST /api/chat` returns live (Decision D15). | unit | D15 |
| `test_get_corrupt_conversation_degrades_to_404` | A malformed conversation file degrades to 404 rather than a raw 500. | unit | regression |
| `test_get_unknown_conversation_is_404` | An id with no persisted file returns 404 (a brand-new, unsent conversation). | unit | |
| `test_get_invalid_id_is_422` | An id that fails `validate_identifier` (e.g. contains a dot) is rejected 422 at the boundary before reaching the store. | unit | Security |

---

## tests/unit/web/test_server.py

2 tests. Module under test: `chatbot.web.server` (showcase preparation — new
file). `build_web_app` is the production uvicorn entrypoint; these tests
monkeypatch `build_pipeline` so nothing real is spawned.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_offline_by_default_does_not_go_live` | With `live_external_tools=False`, `build_pipeline` is called with `live_external_tools=False` and the PAT loader (`load_pat_from_dotenv`) is never called. | unit | |
| `test_live_flag_is_passed_through_and_loads_the_pat` | With `live_external_tools=True`, `build_pipeline` is called with `live_external_tools=True` and the PAT loader runs before it. | unit | |

---

## tests/unit/web/test_skills.py

13 tests. Module under test: `chatbot.web.skills` (Phase 5 — new file,
authoring UI)

The `SkillService`/router behind `GET/POST/DELETE /api/skills` and
`POST /api/skills/import`, exercised through a `TestClient` over
`create_app(skill_service=...)`. Fully offline — the optional description
generator is a plain injected callback, not a real LLM call.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_add_lists_and_remove` | Authoring a skill via `POST /api/skills`, listing it via `GET`, then removing it via `DELETE` round-trips name/description/body correctly at each step. | unit | |
| `test_add_without_description_uses_the_generator` | Omitting `description` on add calls the injected `describe` callback and stores its result. | unit | D13 |
| `test_add_without_description_or_generator_is_blank` | With no `describe` callback wired, an omitted description stores as `""` rather than erroring. | unit | D13 |
| `test_invalid_name_is_422` | An unsafe skill name (e.g. containing a space and `!`) is rejected 422. | unit | Security |
| `test_remove_unknown_returns_false` | Deleting a name that doesn't exist returns `{"removed": False}`, not an error. | unit | |
| `test_import_multiple_files` | Importing two well-formed `.md` files in one batch adds both, visible in a subsequent list. | unit | |
| `test_import_generates_a_missing_description` | A file with no `description` frontmatter gets one from the injected `describe` callback during import. | unit | D13 |
| `test_import_rejects_a_duplicate_name_within_the_batch` | Two files in the same import batch sharing a skill name is rejected 409, naming the clash; nothing is written (atomic). | unit | |
| `test_import_rejects_a_name_that_already_exists` | A batch containing one non-conflicting file and one clashing with an existing stored skill is rejected 409 as a whole — the non-conflicting file is NOT written either (atomic). | unit | |
| `test_import_rejects_more_than_five_files` | A batch of 6 files is rejected 422 at the Pydantic boundary. | unit | |
| `test_import_rejects_a_malformed_file` | A file with no YAML frontmatter is rejected 422, naming the bad filename. | unit | |
| `test_emoji_description_round_trips` | A description containing a non-BMP emoji character survives write → re-parse → JSON response without corrupting into lone surrogates (regression for the `ensure_ascii=False` fix). | unit | D13 |
| `test_import_is_atomic_when_description_generation_fails` | When `describe()` raises partway through a batch (first file has no description, second does), the whole import aborts with nothing written — the prepare-then-write ordering guarantees atomicity even on an LLM failure. | unit | D13, regression |

---

## tests/unit/skills/test_fragment.py

6 tests. Module under test: `chatbot.skills.fragment`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_loads_name_version_and_body` | `load_fragment` parses a well-formed .md file and returns a SkillFragment with the correct name, version, and stripped body. | unit | |
| `test_body_is_stripped_of_surrounding_whitespace` | Leading and trailing whitespace around the body is stripped. | unit | |
| `test_raises_when_frontmatter_is_missing` | A file with no YAML frontmatter block raises ValueError. | unit | |
| `test_raises_when_name_is_missing` | A frontmatter block missing the `name` key raises ValueError. | unit | |
| `test_raises_when_version_is_missing` | A frontmatter block missing the `version` key raises ValueError. | unit | |
| `test_raises_when_name_is_an_unsafe_path_segment` | A traversal-style name (e.g. `../escape`) is rejected at the parse boundary so it can't become an unsafe filename or trace token. | unit | Security |

---

## tests/unit/skills/test_composer.py

7 tests. Module under test: `chatbot.skills.composer`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_composes_bodies_in_fixed_strategy_org_user_order` | Bodies are concatenated in fixed strategy→org→user order, separated by blank lines. | unit | |
| `test_populates_refs_and_composition_order_per_tier` | `SkillsResolved` contains per-tier SkillRef tuples and a `composition_order` tuple naming each skill by tier prefix. | unit | |
| `test_resolved_hash_matches_hash_of_composed_prompt` | `resolved_system_prompt_hash` equals `hash_text(composed_prompt)`. | unit | |
| `test_no_conflicts_when_names_are_distinct` | No conflicts are recorded when all skill names are distinct across tiers. | unit | |
| `test_strategy_wins_when_a_user_skill_collides_by_name` | When a user skill shares a name with a strategy skill, the strategy fragment stays, the user one is dropped from the composed prompt and from `user_skills` refs, and one conflict is recorded. | unit | PRD §11 |
| `test_intra_tier_collision_keeps_first_and_records_conflict` | Two fragments with the same name in one tier: the first wins, the second is dropped from the prompt and refs, and one conflict is recorded. | unit | |
| `test_empty_tiers_compose_to_empty_prompt_and_no_refs` | Three empty tiers compose to an empty string prompt, empty `composition_order`, and a hash of the empty string. | unit | |

---

## tests/unit/skills/test_store.py

7 tests. Module under test: `chatbot.skills.store_interface`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_returns_empty_when_user_has_no_directory` | `get_user_skills` returns an empty tuple for a user whose directory does not exist. | unit | |
| `test_returns_empty_when_user_directory_is_empty` | An existing but empty user directory returns an empty tuple. | unit | |
| `test_loads_all_user_fragments_sorted_by_filename` | All .md files in the user directory are loaded and sorted by filename for deterministic composition order. | unit | |
| `test_ignores_non_markdown_files` | Non-.md files in the user directory are ignored. | unit | |
| `test_users_are_isolated_by_id` | Skills for one user_id are never returned for a different user_id. | unit | |
| `test_user_id_that_escapes_the_root_reads_nothing` | A traversal-style user_id (e.g. `../secret`) is treated as no skills rather than reading outside the store root. | unit | Security |
| `test_empty_user_id_reads_nothing` | An empty user_id is treated as no skills and does not resolve to the store root. | unit | Security |

---

## tests/unit/skills/test_registry.py

4 tests. Module under test: `chatbot.skills.registry`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_resolves_strategy_and_org_with_empty_user_tier` | `resolve` assembles strategy and org skills correctly; the user tier is empty when no user skills exist. | unit | |
| `test_includes_user_skills_from_the_store` | A user skill present in the store appears in the composition and in `composition_order` as `user:<name>`. | unit | |
| `test_unknown_strategy_has_no_strategy_skills` | A strategy name with no matching skills directory contributes an empty strategy tier; org skills still compose. | unit | |
| `test_default_paths_resolve_the_shipped_fast_and_org_skills` | `SkillRegistry.with_defaults()` resolves the package-shipped `direct-answer` (strategy) and `communication-standard` (org) fragments without any fixture wiring. | unit | |

---

## tests/unit/skills/test_ingest.py

15 tests. Module under test: `chatbot.skills.ingest`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_copies_a_valid_skill_into_the_users_store` | `add_user_skill` copies a valid .md file into `<store_root>/<user_id>/<skill-name>.md` and returns the parsed SkillFragment. | unit | |
| `test_ingested_skill_is_read_back_by_the_store` | After ingestion, `LocalSkillStore.get_user_skills` returns the ingested fragment (read path is unchanged). | unit | |
| `test_ingested_skill_is_composed_by_the_registry` | End-to-end Stage 2 property: an ingested skill appears in `composition_order` as `user:<name>` via the unchanged Stage 1 read path. | unit | |
| `test_re_adding_a_skill_updates_it` | Ingesting a skill whose name already exists overwrites the stored file (re-adding updates in place). | unit | |
| `test_rejects_a_malformed_skill_file` | A source file with no valid frontmatter raises ValueError before any write occurs. | unit | |
| `test_rejects_a_missing_source_file` | A source path that does not exist raises FileNotFoundError. | unit | |
| `test_rejects_a_user_id_that_escapes_the_root` | A traversal-style user_id (e.g. `../escape`) raises ValueError; nothing is written. | unit | Security |
| `test_rejects_an_empty_user_id` | An empty user_id raises ValueError; nothing is written. | unit | Security |
| `test_rejects_a_skill_whose_name_escapes_the_user_dir` | A fragment whose frontmatter `name` is a traversal path is rejected before any write; nothing lands outside the user dir. | unit | Security |
| `test_remove_deletes_an_existing_skill` | After `add_user_skill` then `remove_user_skill(name=...)`, returns True and the stored `<user_id>/<name>.md` file is gone. | unit | |
| `test_remove_returns_false_when_skill_is_absent` | `remove_user_skill` on a non-existent name returns False and leaves any unrelated existing skill untouched. | unit | |
| `test_remove_makes_the_read_path_stop_seeing_the_skill` | End-to-end: after removal the unchanged read path (`SkillRegistry.resolve`) no longer composes the user skill (not in `composition_order`; `user_skills == ()`). | unit | write-path/read-path separation |
| `test_remove_rejects_a_user_id_that_escapes_the_root` | `remove_user_skill` with user_id `"../escape"` raises ValueError. | unit | user_skill_dir containment guard |
| `test_remove_rejects_an_empty_user_id` | `remove_user_skill` with empty user_id raises ValueError. | unit | user_skill_dir containment guard |
| `test_remove_rejects_an_unsafe_skill_name` | `remove_user_skill` rejects a traversal-style `name` (caller input) before it becomes a path segment; nothing is deleted. | unit | Security |

---

## tests/unit/skills/test_authoring.py

7 tests. Module under test: `chatbot.skills.fragment` (`parse_fragment`),
`chatbot.skills.ingest` (`add_user_skill_content`), and
`chatbot.skills.describe` (`generate_description`) (Phase 5 — new file,
D13 + authoring write path)

The in-memory write-path additions the web skill-authoring UI backs onto:
parsing a fragment from a string (no file on disk), writing content straight
to the user-skill store, and the agent-written description generator (over
`FakeLLMClient` — offline).

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_parse_fragment_reads_description` | `parse_fragment` reads the optional `description` frontmatter field alongside name/version/body. | unit | D13 |
| `test_parse_fragment_defaults_description_to_empty` | A fragment with no `description` key parses with `description == ""`. | unit | D13 |
| `test_parse_fragment_caps_description_at_200_chars` | A 500-char description is capped to 200 chars at parse time. | unit | D13 |
| `test_add_user_skill_content_round_trips` | `add_user_skill_content` writes in-memory content that `LocalSkillStore.get_user_skills` then reads back correctly, including its description. | unit | |
| `test_add_user_skill_content_rejects_a_bad_name` | Content whose frontmatter `name` is a traversal path (e.g. `../escape`) raises `ValueError` before any write. | unit | Security |
| `test_generate_description_collapses_whitespace_to_one_line` | `generate_description` collapses a multi-line LLM response into one single-line sentence. | unit | D13 |
| `test_generate_description_caps_at_200_chars` | A long LLM response is capped to 200 chars. | unit | D13 |

---

## tests/unit/tracing/test_hashing.py

7 tests. Module under test: `chatbot.tracing.hashing`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_hash_text_returns_sha256_prefixed_64_hex` | `hash_text` returns a string in the format `sha256:<64 hex chars>`. | unit | |
| `test_hash_text_is_deterministic_for_same_input` | Same input always produces the same hash. | unit | |
| `test_hash_text_differs_for_different_input` | Different inputs produce different hashes. | unit | |
| `test_hash_bytes_matches_known_sha256_of_empty_input` | `hash_bytes(b"")` matches the known SHA-256 of the empty string. | unit | |
| `test_hash_json_is_independent_of_key_order` | `hash_json` produces the same digest regardless of key insertion order. | unit | |
| `test_hash_json_differs_for_different_content` | Different JSON objects produce different hashes. | unit | |
| `test_hash_json_handles_nested_structures` | `hash_json` handles nested dicts, lists, and None without error. | unit | |

---

## tests/unit/tracing/test_schema.py

6 tests. Module under test: `chatbot.tracing.schema`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_schema_constants_have_expected_values` | `SCHEMA_VERSION`, `WS1_VERSION`, and `HASH_ALGORITHM` match their expected literal values. | unit | |
| `test_trace_is_frozen` | The `Trace` dataclass is frozen; attribute assignment raises `FrozenInstanceError`. | unit | |
| `test_to_dict_emits_all_top_level_blocks_in_schema_order` | `to_dict` produces keys in exactly the order defined by `TRACE_SCHEMA.md`. | unit | Invariant 6 |
| `test_to_dict_keeps_explicit_nulls_rather_than_omitting` | Unused blocks are explicitly `None`, not omitted. | unit | Invariant 7 |
| `test_actions_taken_defaults_to_empty` | `actions_taken` serialises as `[]`. | unit | WS1 boundary |
| `test_nested_dataclasses_serialise_to_plain_dicts` | Nested frozen dataclasses convert to plain dicts/lists (not dataclass objects) in `to_dict`. | unit | |

---

## tests/unit/tracing/test_store.py

7 tests. Module under test: `chatbot.tracing.store`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_write_creates_trace_file_named_by_trace_id` | `write` creates `<trace_id>.json` inside the traces directory. | unit | |
| `test_written_trace_round_trips_to_the_original_dict` | The JSON on disk matches `trace.to_dict()` exactly. | unit | |
| `test_write_persists_blob_at_its_referenced_path` | Blobs are written under `blobs/<trace_id>/<name>.json`. | unit | |
| `test_write_creates_missing_directories` | `write` creates nested parent directories if they do not exist. | unit | |
| `test_write_is_write_once_and_refuses_to_overwrite` | Writing the same trace ID twice raises `FileExistsError`. | unit | Invariant 1 |
| `test_blobs_dir_is_a_subfolder_of_traces_dir` | `blobs_dir` is `traces_dir / "blobs"`, keeping refs relative. | unit | |
| `test_write_rejects_an_unsafe_trace_id` | A trace ID containing `../` is rejected with ValueError (path traversal defence). | unit | Security |

---

## tests/unit/tracing/test_trace.py

40+ tests catalogued below (file total as of block 4b: 58 — blocks 4a's
write-gate, `record_action`, execution-event-guard, and ref-counter tests are
not yet catalogued here; pending a Phase-4 backfill pass). Module under test:
`chatbot.tracing.trace`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_now_iso_returns_zulu_millisecond_timestamp` | `now_iso` returns an ISO 8601 string ending in `Z` with a `T` separator. | unit | |
| `test_start_assigns_identity_and_hashes_input` | `TraceBuilder.start` sets schema version, conversation ID, turn number, input text, and input hash. | unit | |
| `test_start_generates_a_unique_trace_id_when_not_provided` | Two calls to `start` without an explicit trace ID produce different IDs. | unit | |
| `test_start_accepts_an_explicit_trace_id` | An explicit `trace_id` argument is honoured. | unit | |
| `test_add_blob_returns_namespaced_ref_and_stores_content` | `add_blob` returns a `blobs/<trace_id>/<name>.json` ref and stores the content. | unit | |
| `test_blobs_property_returns_a_copy_not_internal_state` | `builder.blobs` returns a defensive copy; mutating it does not affect the builder. | unit | |
| `test_finalise_computes_duration_from_clock` | `finalise` computes `duration_ms` from the difference between start and completed timestamps. | unit | |
| `test_finalise_stamps_integrity_hash` | The finalised trace has an integrity block with sha256 algorithm and a valid hash. | unit | |
| `test_integrity_hash_excludes_the_integrity_block_itself` | Two traces differing only in `written_at` share the same `trace_hash`. | unit | |
| `test_finalise_detects_tampering_via_changed_content` | Different input text produces a different `trace_hash`. | unit | |
| `test_actions_taken_is_empty_without_opening_the_write_gate` | Without opening the write gate, `actions_taken` is still `[]` on finalise — Decision K reframed the old "always empty" invariant as tier-scoped: fast/react never open the gate, so the read-only proof still holds for them by construction. Renamed at block 4a from `test_actions_taken_is_always_empty_after_finalise` (which asserted there was no write path at all — no longer true after Decision K). | unit | WS1 boundary, Invariant 2, Decision K |
| `test_recorded_blocks_appear_in_the_finalised_trace` | Setting routing, validation, and outcome via the builder surfaces them in the finalised Trace. | unit | |
| `test_environment_defaults_to_current_ws1_version` | The default environment block has the current `WS1_VERSION`. | unit | |
| `test_finalised_trace_round_trips_through_to_dict` | `finalise().to_dict()` returns a dict whose `trace_id` and integrity hash match the Trace object. | unit | |
| `test_finalise_returns_a_frozen_trace_instance` | `finalise` returns an instance of the frozen `Trace` dataclass. | unit | |
| `test_duration_is_none_when_timestamps_are_unparseable` | A non-ISO clock produces `duration_ms=None` instead of raising. | unit | |
| `test_builder_records_every_block_into_the_finalised_trace` | Full deep-agent-shaped recording surface (skills, plan, agent invocations, LLM calls, tool calls, execution events, external data access, cost, environment) all appear in the finalised trace. | unit | |
| `test_record_llm_call_with_blob_assigns_sequential_refs` | `record_llm_call_with_blob` assigns refs llm-1, llm-2, ... sequentially. | unit | D3 |
| `test_record_llm_call_with_blob_stores_blob_when_content_provided` | When `output_content` is given, the blob is stored at `blobs/<trace_id>/llm-N-output.json`. | unit | D3 |
| `test_record_llm_call_with_blob_sets_output_ref_to_none_when_no_content` | When `output_content` is None, `output_ref` is None and no blob is added. | unit | D3 |
| `test_record_llm_call_with_blob_returns_the_assigned_ref` | The return value is the string ref (e.g., "llm-1"). | unit | D3 |
| `test_record_llm_call_with_blob_appears_in_finalised_trace` | An LLM call recorded via the convenience method appears in `trace.llm_calls` with all fields set. | unit | D3 |
| `test_add_cost_on_empty_builder_sets_the_cost` | `add_cost` on a builder with no prior cost sets the initial cost correctly. | unit | D6, Phase 3 |
| `test_add_cost_sums_totals_and_usd_across_calls` | Multiple `add_cost` calls accumulate total_input_tokens, total_output_tokens, and estimated_cost_usd additively. | unit | D6, Phase 3 |
| `test_add_cost_merges_repeated_model_into_one_breakdown_entry` | Two `add_cost` calls for the same model produce one breakdown entry with summed token counts. | unit | D6, Phase 3 |
| `test_add_cost_keeps_distinct_models_as_separate_entries` | Two `add_cost` calls for different models produce two separate breakdown entries. | unit | D6, Phase 3 |
| `test_add_cost_accumulates_on_top_of_a_zero_baseline` | An empty cost baseline is correctly treated as a zero starting point. | unit | D6, Phase 3 |
| `test_add_cost_chains_three_or_more_calls` | Three or more `add_cost` calls accumulate correctly without truncation. | unit | D6, Phase 3 |
| `test_add_cost_adopts_the_incoming_pricing_table_version_over_a_none_baseline` | When the baseline has no pricing_table_version, the incoming version is adopted. | unit | D6, Phase 3 |
| `test_add_cost_raises_on_a_genuine_pricing_table_version_mismatch` | Two `add_cost` calls with different non-None pricing_table_version values raise ValueError. | unit | D6, Phase 3 |
| `test_add_cost_returns_a_distinct_cost_object_not_an_input` | The returned Cost is a new object; neither input Cost object is mutated. | unit | Immutability, D6 |
| `test_record_tool_call_rejects_write_access_mode` | `record_tool_call` raises ValueError when `access_mode=="write"` — the write-guard invariant. | unit | D4 partial, 3c |
| `test_record_tool_call_does_not_record_a_rejected_write_call` | After a rejected write call the tool_calls list remains empty. | unit | D4 partial, 3c |
| `test_record_tool_call_rejects_write_case_insensitively` | The write guard is case-insensitive ("Write", "WRITE" also rejected). | unit | D4 partial, 3c |
| `test_record_tool_call_accepts_read_access_mode` | `access_mode=="read"` is accepted and the call is recorded. | unit | 3c |
| `test_record_tool_call_accepts_execute_and_generate_access_modes` | `access_mode=="execute"` and `access_mode=="generate"` are both accepted. | unit | 3c |
| `test_record_external_data_access_rejects_write` | `record_external_data_access` raises ValueError when `access_mode=="write"`. | unit | D4 partial, 3c |
| `test_record_external_data_access_accepts_read` | `access_mode=="read"` is accepted and the access is recorded. | unit | 3c |
| `test_validate_cross_refs_flags_a_dangling_action_tool_call_ref` | `validate_cross_refs()` flags an `ActionTaken.tool_call_ref` that does not resolve to any recorded `ToolCall`. | unit | block 4b, Decision K |
| `test_validate_cross_refs_accepts_a_linked_or_toolless_action` | `validate_cross_refs()` accepts an `ActionTaken` whose `tool_call_ref` resolves to a real `ToolCall`, and one whose `tool_call_ref` is `None` (a legal future lead-direct write with no tool call). | unit | block 4b, Decision K |

---

## tests/integration/test_github_mcp_integration.py

1 test. Type: integration. (block 4b — new file; strengthened Phase 5
close-out for D16)

Marked `integration`, skipped unless Docker is running AND
`GITHUB_PERSONAL_ACCESS_TOKEN` is set — the default suite stays offline. READ-ONLY
(never creates an issue; the write tool's live exercise belongs to the flagship
journey against an approved target repo, D12). PASSED live at build time, and
again this session against the D16 fix.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_real_github_read_of_a_public_file` | `build_github_mcp_client()` + `GitHubReadTool` read `octocat/Hello-World`'s `README` through the real, locally-spawned `github-mcp-server`: the handshake completes as a side effect of the first call (`server_version` goes from `None` to set), and the response contains the actual body text ("Hello World") — not merely a non-empty string, which would have passed even on the pre-D16 bug (the status line is also non-empty). | integration | Decision K.1, D16 regression guard |

---

## tests/unit/validation/test_input.py

5 tests. Module under test: `chatbot.validation.input`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_non_empty_text_passes` | Non-empty text with no attachments passes input validation. | unit | |
| `test_empty_text_without_attachments_fails_and_halts` | Whitespace-only text with no attachments fails and halts. | unit | |
| `test_empty_text_with_an_attachment_is_well_formed` | Empty text is acceptable when at least one attachment is present. | unit | |
| `test_oversized_attachment_fails_and_halts` | An attachment exceeding the size limit fails and halts with a descriptive finding. | unit | |
| `test_checks_do_not_include_type_gating` | No `attachment_type_allowed` check exists (per PRD 12.1, no type gate in WS1). | unit | PRD 12.1 |

---

## tests/e2e/test_spine.py

2 tests. Type: e2e / acceptance.

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_spine_answers_a_simple_message_and_emits_a_complete_trace` | Full end-to-end: a message flows through the pipeline, returns the canned LLM answer, writes a complete well-formed trace (all required fields present, integrity hash valid, one llm_call with model_source, non-zero cost with pricing_table_version, **two** model_breakdown entries in cost — Haiku classifier + Sonnet strategy (Phase 3 update), populated three-tier skills_resolved block with direct-answer and communication-standard, system_prompt_hash on the llm_call equals skills_resolved.resolved_system_prompt_hash, route validation checkpoint passes), persists a blob, and leaves the conversation IDLE. Asserts the WS1 boundary invariant (`actions_taken == []`). | acceptance | Phase 1+2+3 gate |
| `test_spine_writes_a_trace_even_when_input_is_rejected` | A rejected input (empty message) still writes a failure trace with `actions_taken == []`. | acceptance | Trace-on-failure, WS1 boundary |

---

## tests/e2e/test_react_journey.py

1 test. Type: e2e / acceptance. (Phase 3 — new file)

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_react_journey_classifies_runs_a_tool_and_emits_one_trace` | Full end-to-end react journey: a tool-needing message is classified to react by the fake Haiku classifier; the ReAct loop calls the Jira stub tool; the complete trace records route="react" with method="classifier" and classifier_model=HAIKU_MODEL_ID; two llm_calls (tool request + final answer) both attributed to strategy:react; skills_resolved.strategy_skills and org_skills populated, user_skills empty (D10 on-demand not always-on); one tool_call for jira_search_issues (access_mode=read); one external_data_access for system="jira"; cost breakdown includes both Haiku and react-model entries (D6); `actions_taken == []`; conversation persists IDLE after the turn. | acceptance | Phase 3 gate, Decision J, D10, D6 |

---

## Summary by area

| Area | Files | Tests | Key invariants covered |
|------|-------|-------|----------------------|
| Core -- Conversation | test_conversation.py | 5 | Immutability of Conversation record |
| Core -- ConversationAgent | test_conversation_agent.py | 7 | Single writer of state (PRD 6) |
| Core -- ConversationStore | test_conversation_store.py | 5 | Persistence round-trip, path traversal defence (recency-listing/atomic-save/malformed-record hardening added Phase 5, exercised indirectly via test_conversations.py — see coverage note) |
| Core -- Dispatcher | test_dispatcher.py | 2 | Strategy resolution by name |
| Core -- Live tools | test_live_tools.py | 7 | Config-driven registration at the server level (Phase 5): build_live_tools assembles read/action tools per config/mcp.yaml server against the _SERVER_TOOLSETS registry, fails fast on an unregistered server, requires env per server; github_toolset's own read/action shape; offline-safe DockerSandbox construction (count 4→7 at the config-driven-MCP-registration pass) |
| Core -- Pipeline | test_pipeline.py | 19 | Trace on every request, trace on failure, next_state (D1), route validation, classifier cost accumulation (D6), clarification + real deep-agent plan/execute dispatch (block 4e), explicit-ApprovalIntent approval + the no-intent footgun guard (D15) |
| Core -- Registries | test_registries.py | 6 | Register/get/list, duplicate rejection |
| Core -- Classifier | test_classifier.py | 21 | Two-question Haiku rubric, JSON parsing, sentinel on malformed output, token cost threading (D6); config-driven shape grounding (`build_rubric`) — coverage/blank fail-fast, canonical order, empty-mapping baseline, injected-rubric default |
| Core -- Router | test_router.py | 9 | State-gated routing, AWAITING_INPUT continuation (D1), deterministic attachment pre-check (J), low-confidence clarification (J), deep recorded but not dispatched |
| Core -- Router config | test_router_config.py | 8 | `config/router.yaml` per-route shape loader: folded-scalar normalisation, immutable copy, named errors for missing/non-mapping/null/non-string-key config |
| Core -- State | test_state.py | 8 cases | Phase-to-state projection, recoverable vs terminal failure |
| Models -- Resolver | test_resolver.py | 6 | Three-level resolution (agent/strategy/system), fail-fast, from_file |
| Models -- Pricing | test_pricing.py | 4 | Per-million-token math, model breakdown, fail-fast, from_file |
| Models -- Client tools | test_client_tools.py | 6 | SDK response normalisation for tool-use, text/tool_use extraction, deep-copy isolation |
| Skills -- Fragment | test_fragment.py | 6 | .md frontmatter parsing, missing/malformed key rejection, unsafe name rejection |
| Skills -- Composer | test_composer.py | 7 | Fixed-order composition, per-tier SkillRefs, hash-equals-composed, name-collision (strategy wins), intra-tier collision |
| Skills -- Store | test_store.py (skills) | 7 | Empty user handling, sorted load, non-.md ignored, user isolation, traversal + empty id → no skills |
| Skills -- Registry | test_registry.py | 4 | Three-tier assembly, with_defaults loads shipped fragments |
| Skills -- Ingest | test_ingest.py | 15 | Write-path copies + validates, read-path unchanged, update-in-place, traversal + empty id rejected, name-containment guard; remove_user_skill write-path/read-path separation + unsafe name rejection |
| Strategies -- Fast | test_fast.py | 7 | Real LLM call, llm_call + cost recording, skills populated in 2b, price-by-resolver-id, composed system prompt + hash |
| Strategies -- React | test_react.py | 15 | ReAct loop (reason→act→observe), tool recording, external_data_access, hard step cap (real counter), partial answer on cap, multi-tool batching, skill tool on-demand (D10), error observations, capacity error, thinking/tool_call progress emission (D14-c) |
| Strategies -- React loop (reuse) | test_react_loop.py | 19 | Builder-owned tool/exec refs (collision-free across specialists), LoopResult contract, step_id threading, ExecutionTool branch + PRD §8.2 outcome classification, gated write seam (Decision K): refuse-on-closed-gate, linked ActionTaken on success, describe_action-raise fallback, execution+write dual-claim refused |
| Strategies -- Deep agent specialists | test_specialists.py | 15 | run_specialist records correct-by-construction AgentInvocation from LoopResult refs (P4-A); agent-override model resolution (P4-C); step_id threading; cross-ref-clean; ref-disjoint across two specialists sharing one trace; honest non-completed/error outcomes; researcher/reviewer structural read-scoping; writer toolless single-shot + extract_files parser (Decision K.1) |
| Strategies -- Deep agent planning helpers | test_planning.py | 16 cases (6 defs) | Strict JSON plan parsing/type-checking (11 parametrised malformed-input cases), content-hash stability (Decision K), human-facing plan presentation |
| Strategies -- Deep agent lead | test_deep_agent.py | 21 | Real lead (block 4e): one-call planning + pause, D10 always-on tiers on lead+specialist prompts, honest failure on unparseable/invalid plans, approve→execute→synthesise, dependency result threading, failed-required-step stop, missing/already-approved resume handling (Decision K, K.1); writer self-verifies in the sandbox (K.1 revision); full progress-milestone sequence + swallowed-callback-error safety (D14-c); multi-turn plan-refinement dialogue via explicit ApprovalIntent — footgun regression, suggest_changes revise-in-place + re-pause, unparseable-revision keeps current plan, ask discussion, cancel-to-idle-no-llm-call, stepless-plan-halt (Decision D15) |
| Strategies -- Deep agent plan store | test_plan_store.py | 8 | Flat-JSON round-trip incl. steps/hash/version (block 4e), frozen dataclass, path-traversal rejection, corrupt-file error, pre-4e forward-compat load |
| Tools -- SkillTool | test_skill_tool.py | 10 | On-demand user-skill listing + body fetch, fresh read per call (Decision E), schema optional name, type validation |
| Tools -- JiraStub | test_jira_stub.py | 6 | Canned read tool, schema requires jql, stable issue shape, JiraError from an injected source becomes a correctable observation, stub flag reflects source provenance |
| Tools -- JiraSource | test_jira_source.py | 5 | Shared canned Jira data (Decision D14 "one source, two consumers"); agent-tool shape vs board shape; injected-source read |
| Tools -- Real Jira | test_jira_real.py | 14 | RealJiraSource (Jira Cloud REST via httpx, offline via MockTransport): board/search parsing, missing-field defaults, error normalisation (HTTP/transport/bad-shape) to JiraError without leaking the token, malformed-entry skipping, build_jira_source's https-only + fully-configured-only real/stub selection (showcase preparation) |
| Tools -- MCP client | test_mcp_client.py | 14 | Sync facade over the official `mcp` SDK (Phase 5 swap): lazy server_version, auto-init call_tool, tool-error without raise, self-heal on dead session, bad-command McpError, close+reuse rehandshake, drain-queue shutdown; extract_text_content unchanged; extract_resource_text + JSON-serialisable result dicts (D16) |
| Tools -- MCP config | test_mcp_config.py | 10 | Config-driven server connection specs (config/mcp.yaml, Phase 5): server_names, build_server_params shape + full-env passthrough, unknown-server error, require_env names-only-the-var + passes-when-set, missing 'servers', non-mapping document, missing 'command', null-fields-degrade-to-empty, non-list required_env errors |
| Tools -- GitHub MCP factory | test_github_mcp.py | 2 | build_github_mcp_client sources its spec from an injected McpConfig (Phase 5): requires the PAT via require_env, constructs lazily with no Docker spawn |
| Tools -- GitHub read | test_github_read_tool.py | 11 | READ ExternalDataTool over get_file_contents; schema, validation, MCP-error mapping, describe_access; D16 file-body fix — directory-vs-file-vs-binary classification, truncation, genuinely-empty-file |
| Tools -- GitHub write | test_github_write_tool.py | 7 | WRITE ActionTool over create_issue; schema, validation, MCP-error mapping, describe_action (Decision K) |
| Tools -- GitHub flagship writes | test_github_flagship_write_tools.py | 17 cases (14 defs) | Branch/push/PR ActionTools completing the D12 gated write path; push_files path-guard + protected-branch refusal before any MCP call (flagship groundwork) |
| Tracing -- Hashing | test_hashing.py | 7 | SHA-256 determinism, key-order independence |
| Tracing -- Schema | test_schema.py | 6 | Frozen dataclass, schema-order keys, explicit nulls |
| Tracing -- Store | test_store.py (tracing) | 7 | Write-once, blob persistence, path traversal defence |
| Tracing -- Builder | test_trace.py | 40+ (58 actual — see file section) | Integrity hash, actions_taken tier-scoped boundary (Decision K), full recording surface, D3 convenience method, add_cost accumulation (D6), write-guard (D4 partial, access_mode=="write" raises unless gate open), cross-ref validation for linked ActionTaken (block 4b) |
| Validation -- Input | test_input.py | 5 | Well-formed check, size cap, no type gate |
| Validation -- Route | test_route.py | 3 | Attachment+fast halts, attachment+react passes (PRD 12.1, PRD 13) |
| Validation -- Plan | test_plan.py | 16 | Structural plan checkpoint: non-empty, registered agents, unique ids, valid/acyclic dependencies, all findings reported together (block 4e); lead-steps-review-gated rule — direct/transitive/parallel-branch/optional-reviewer/cycle-safe cases (flagship groundwork, PRD §13) |
| Validation -- Paths | test_paths.py | 31 cases (3 defs) | Repo-relative path guard for GitHub push_files: safe paths accepted, absolute/traversal/backslash/control+format-char paths rejected with a reason, overlong path capped (flagship groundwork, PRD §13) |
| E2E -- Spine | test_spine.py | 2 | Full pipeline acceptance, WS1 boundary invariant, Phase 2 llm_call + cost + skills; Phase 3 two-model cost breakdown |
| E2E -- React Journey | test_react_journey.py | 1 | Full react acceptance: classifier routes, loop runs tool, trace complete, D10 user_skills empty, D6 two-model cost, actions_taken == [] |
| Web -- Jira board | test_jira_board.py | 7 | Read-only `GET /api/jira/board`: status-column grouping, fixed column order, issue payload shape, empty columns present, no pipeline/LLM/trace involvement, a JiraError from a real source becomes a 502, default-source fallback |
| Web -- Chat | test_chat.py | 18 | `POST /api/chat` over the pipeline: fast turn (idle, no plan), deep turn (awaiting_input + plan card), plan-step field shape, explicit-intent approve resuming to idle, the free-text-during-a-pause footgun guard, suggest_changes returns a revised plan card, cancel to idle, plan-card version field, garbage-intent 422 (Decision D15), conversation-id boundary validation (traversal + length cap → 422), corrupt-plan-reload degrades instead of 500, text-attachment metadata/enrichment/count-cap (Phase 5); `POST /api/chat/stream` SSE: fast-turn progress-then-result, deep-turn progress-then-result, unsafe-id rejection (D14-c) |
| Web -- Conversations | test_conversations.py | 9 | Read-only `GET /api/conversations[/{id}]` projection (Phase 5, no DB): recency-ordered recents list with preview/count, malformed-file skipped not 500, full history + paused-plan-card resolution (D15), corrupt-file → 404, unknown-id → 404, invalid-id → 422 |
| Web -- Server | test_server.py | 2 | Production uvicorn entrypoint (`build_web_app`): `live_external_tools` passes through to `build_pipeline`; the PAT loader runs only on the live-tools path, never on the offline default (showcase preparation) |
| Web -- Skills | test_skills.py | 13 | `SkillService`/router behind `GET/POST/DELETE /api/skills` + `POST /api/skills/import` (Phase 5): add/list/remove round-trip, agent-generated description on omission (D13), unsafe-name 422, atomic multi-file import (in-batch and against-store name collisions both 409 before any write), >5-file 422, malformed-file 422, emoji/non-BMP description round-trip, import atomicity when description generation fails partway |
| Integration -- GitHub MCP | test_github_mcp_integration.py | 1 | Live, read-only smoke test against the real github-mcp-server (Decision K.1); skipped unless Docker + PAT present; strengthened to assert real body content (D16 regression guard) |
| **Total catalogued below** | **53 files** | **500+ rows** | See the coverage note at the top of this document — the verified actual suite total (via `pytest --collect-only`) is 582 offline (unit + e2e, excluding the 2 skipped live/opt-in cases; plus 5 integration; +4 Docker sandbox-integration when Docker is up), 584 total; the remaining gap is `test_trace.py`'s block-4a additions (58 actual tests, only 40 catalogued), `tests/unit/tools/test_sandbox.py` (block 4c — no section in this file at all yet), and `tests/e2e/test_flagship_journey.py` (flagship gating e2e — no section yet), not yet backfilled into this registry. |

---

## Directories with no tests yet

None currently. `tests/integration/` now holds live tests (block 4b's
`test_github_mcp_integration.py`, plus block 4c's Docker sandbox integration
tests) — all Docker/credential-gated and skipped by default.
