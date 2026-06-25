# WS1 Tests Registry

> Canonical list of every test in the WS1 suite, built from the actual test
> files. 157 tests, 98% coverage. Updated when tests are added, deleted, or
> change what behaviour they verify.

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

- `FakeLLMClient` -- deterministic, offline LLM client; supports `model_override`
  to simulate the API echoing a dated model id. Records calls for assertions.
- `build_fast_strategy` -- wires a FastStrategy with FakeLLMClient + real
  config-driven ModelResolver, Pricing, and SkillRegistry (shipped strategy+org
  skills, empty user store).
- `build_skill_registry` -- builds a SkillRegistry over the shipped dev-controlled
  skill fragments with an empty LocalSkillStore; used by factory tests that need a
  registry without also constructing a full strategy.
- `make_principal` -- builds a Principal fixture.
- `make_trace_builder` -- builds a standalone TraceBuilder for unit-testing
  strategies in isolation.
- `CANNED_ANSWER` -- the deterministic response string.

---

## tests/conftest.py

Shared fixtures only (no tests). Provides:

- `principal` -- a reusable `Principal` fixture.
- `make_pipeline` -- factory that builds a pipeline rooted at a temp dir
  and returns `(pipeline, root)`. Uses `FakeLLMClient` (offline).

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

## tests/unit/core/test_pipeline.py

13 tests. Module under test: `chatbot.core.pipeline`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_happy_path_returns_response_and_marks_conversation_idle` | A normal request returns the strategy response (canned LLM answer) and leaves the conversation IDLE with 2 history entries. | unit | |
| `test_pipeline_honours_strategy_next_state` | The pipeline transitions to whatever `next_state` the strategy returns (not hardcoded IDLE). | unit | D1 |
| `test_strategy_result_defaults_to_idle` | `StrategyResult.next_state` defaults to IDLE so existing strategies need no changes. | unit | D1 |
| `test_every_request_writes_exactly_one_trace` | One request produces exactly one trace JSON file, named by trace ID. | unit | Invariant 1 |
| `test_validation_failure_still_writes_a_trace` | A blank-input request writes a trace with status "failure", halted validation, and empty actions_taken. | unit | Trace-on-failure |
| `test_attachment_routed_to_fast_is_halted_by_route_validation` | An attachment routed to fast (via the stub router) is halted by route validation with an honest failure; no LLM call is made. | unit | PRD 12.1, PRD 13 |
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

## tests/unit/core/test_router.py

3 tests. Module under test: `chatbot.core.router`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_idle_request_is_classified_to_fast_by_the_stub` | An IDLE conversation is accepted and routed to "fast" with method "stub". | unit | Phase 1 stub |
| `test_busy_conversation_is_rejected_without_classifying` | A BUSY conversation is rejected without invoking the classifier. | unit | |
| `test_awaiting_input_routes_back_to_the_waiting_strategy` | An AWAITING_INPUT conversation is routed back to its active strategy as a continuation. | unit | D1 |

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

## tests/unit/validation/test_route.py

3 tests. Module under test: `chatbot.validation.route`

| Test name | What it checks | Type | Notes |
|-----------|---------------|------|-------|
| `test_fast_without_attachment_passes` | A fast-routed request with no attachments passes route validation. | unit | PRD 13 |
| `test_attachment_routed_to_fast_fails_and_halts` | An attachment routed to fast fails and halts (must go to react). | unit | PRD 12.1, PRD 13 |
| `test_attachment_routed_to_react_passes` | An attachment routed to react passes route validation. | unit | PRD 13 |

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

22 tests. Module under test: `chatbot.tracing.trace`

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
| `test_actions_taken_is_always_empty_after_finalise` | There is no `add_action` method; `actions_taken` is always `[]`. | unit | WS1 boundary, Invariant 2 |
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
| `test_spine_answers_a_simple_message_and_emits_a_complete_trace` | Full end-to-end: a message flows through the pipeline, returns the canned LLM answer, writes a complete well-formed trace (all required fields present, integrity hash valid, one llm_call with model_source, non-zero cost with pricing_table_version, populated three-tier skills_resolved block with direct-answer and communication-standard, system_prompt_hash on the llm_call equals skills_resolved.resolved_system_prompt_hash, route validation checkpoint passes), persists a blob, and leaves the conversation IDLE. Asserts the WS1 boundary invariant (`actions_taken == []`). | acceptance | Phase 1+2 gate |
| `test_spine_writes_a_trace_even_when_input_is_rejected` | A rejected input (empty message) still writes a failure trace with `actions_taken == []`. | acceptance | Trace-on-failure, WS1 boundary |

---

## Summary by area

| Area | Files | Tests | Key invariants covered |
|------|-------|-------|----------------------|
| Core -- Conversation | test_conversation.py | 5 | Immutability of Conversation record |
| Core -- ConversationAgent | test_conversation_agent.py | 7 | Single writer of state (PRD 6) |
| Core -- ConversationStore | test_conversation_store.py | 5 | Persistence round-trip, path traversal defence |
| Core -- Dispatcher | test_dispatcher.py | 2 | Strategy resolution by name |
| Core -- Pipeline | test_pipeline.py | 13 | Trace on every request, trace on failure, next_state (D1), route validation halts attachment+fast |
| Core -- Registries | test_registries.py | 6 | Register/get/list, duplicate rejection |
| Core -- Router | test_router.py | 3 | State-gated routing, AWAITING_INPUT continuation |
| Core -- State | test_state.py | 4 fn / 8 cases | Phase-to-state projection, recoverable vs terminal failure |
| Models -- Resolver | test_resolver.py | 6 | Three-level resolution (agent/strategy/system), fail-fast, from_file |
| Models -- Pricing | test_pricing.py | 4 | Per-million-token math, model breakdown, fail-fast, from_file |
| Skills -- Fragment | test_fragment.py | 6 | .md frontmatter parsing, missing/malformed key rejection, unsafe name rejection |
| Skills -- Composer | test_composer.py | 7 | Fixed-order composition, per-tier SkillRefs, hash-equals-composed, name-collision (strategy wins), intra-tier collision |
| Skills -- Store | test_store.py (skills) | 7 | Empty user handling, sorted load, non-.md ignored, user isolation, traversal + empty id → no skills |
| Skills -- Registry | test_registry.py | 4 | Three-tier assembly, with_defaults loads shipped fragments |
| Skills -- Ingest | test_ingest.py | 15 | Write-path copies + validates, read-path unchanged, update-in-place, traversal + empty id rejected, name-containment guard covers both user_id AND skill name; remove_user_skill write-path/read-path separation + unsafe name rejection |
| Strategies -- Fast | test_fast.py | 7 | Real LLM call, llm_call + cost recording, skills populated in 2b, price-by-resolver-id, composed system prompt + hash |
| Tracing -- Hashing | test_hashing.py | 7 | SHA-256 determinism, key-order independence |
| Tracing -- Schema | test_schema.py | 6 | Frozen dataclass, schema-order keys, explicit nulls |
| Tracing -- Store | test_store.py (tracing) | 7 | Write-once, blob persistence, path traversal defence |
| Tracing -- Builder | test_trace.py | 22 | Integrity hash, actions_taken boundary, full recording surface, D3 convenience method |
| Validation -- Input | test_input.py | 5 | Well-formed check, size cap, no type gate |
| Validation -- Route | test_route.py | 3 | Attachment+fast halts, attachment+react passes (PRD 12.1, PRD 13) |
| E2E -- Spine | test_spine.py | 2 | Full pipeline acceptance, WS1 boundary invariant, Phase 2 llm_call + cost + route checkpoint + 2b skills block |
| **Total** | **23 files** | **157 tests** | |

---

## Directories with no tests yet

- `tests/integration/` -- empty; integration tests will land in later phases.
