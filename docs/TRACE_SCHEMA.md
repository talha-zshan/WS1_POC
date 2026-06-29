# WS1 — Trace Schema

> **This document is authoritative.** It must be agreed and frozen before any
> strategy code is written. Every component emits into this structure. If a
> field here is wrong or missing, fix it here first, then in the code.
>
> **One trace per request.** Written once, at the end of the request, to
> `data/traces/<trace_id>.json`. Never mutated after writing.
>
> **Guiding question:** Can a model-risk reviewer reconstruct exactly what
> happened and why — inputs, decisions, instructions, actions, outcome — from
> this record alone, without access to the running system? Every field must
> earn its place against that question.

---

> **Amendment (2026-06-29) — Decision K + P4-B, applied atomically at block 4a with human sign-off recorded in CLAUDE.md §6:** `access_mode: "write"` is now legal in WS1 for the deep agent under a human-approved plan (gated by the TraceBuilder write-gate); `AgentInvocation.llm_call_refs` changed from singular `llm_call_ref: str | None` to plural `llm_call_refs: tuple[str, ...] = ()`. Schema shape version stays `1.0.0` (additive amendment).

---

## 1. Design principles

These principles explain *why* the schema is shaped the way it is. Preserve them.

1. **Reconstructable.** A reviewer reading the trace can replay the decision path end to end.
2. **Attributable.** Every decision records what made it and on what basis.
3. **Tamper-evident.** Hashes throughout turn "logs" into "evidence." A final hash covers the whole record.
4. **Complete on failure.** A failed request produces a trace as complete as a successful one. Failures are the most important traces for MRV.
5. **No silent gaps.** If a stage was skipped, the trace says so explicitly rather than omitting the field.
6. **Index, not dump.** Full prompt/response/tool-output content lives in referenced blob files. The trace itself is a readable audit *index* that points to them via hashes and refs. This keeps it legible and separates the audit index from bulk data.
7. **Provable boundaries.** Separate blocks for different risk categories (e.g. `execution_events` vs `actions_taken`) so that "this system ran code but changed nothing real" is *machine-checkable*, not merely claimed.

---

## 2. Access modes (used throughout the schema)

Four mutually exclusive modes. This vocabulary spans WS1 (advisory) and WS2 (acting).

| Mode | Meaning | Worst case | WS1 uses it? |
|------|---------|-----------|--------------|
| `read` | Observes external state (Jira, Confluence, repo, files, external API). Changes nothing. | The system saw data it shouldn't have. | **Yes** |
| `execute` | Runs code in an isolated, network-less sandbox to gather information. Changes nothing in any real system. | Code misbehaved inside the sealed sandbox. | **Yes** |
| `generate` | Invokes a model or content-generation capability via a tool. Produces output but changes nothing in any external system. | Generated content diverges from intent or violates policy. | **Yes** |
| `write` | Changes a real system (commit, create ticket, open PR). | The system changed the wrong thing in a real system. | **Yes (gated) — deep agent only, under a human-approved plan; the TraceBuilder write-gate enforces this. Fast and ReAct paths: never.** |

`execute` is deliberately distinct from `write`: nothing in a real system changes (the sandbox repo is a disposable copy), so it is not a write; but arbitrary code runs, which a read never does, so it is not a read. A reviewer evaluates each differently.

---

## 3. Full trace structure

```json
{
  "schema_version": "1.0.0",
  "trace_id": "uuid-v4",
  "parent_trace_id": null,
  "conversation_id": "uuid-v4",
  "turn_number": 1,

  "timing": {
    "started_at": "2026-06-17T09:14:22.041Z",
    "completed_at": "2026-06-17T09:14:27.882Z",
    "duration_ms": 5841
  },

  "principal": {
    "user_id": "u-44213",
    "org_id": "org-009",
    "team_id": "team-payments",
    "roles": ["analyst"],
    "session_id": "sess-7781"
  },

  "request": {
    "input_text": "Summarise the open Jira tickets for project FOO and draft a Confluence update",
    "input_hash": "sha256:9f2c...",
    "attachments": [
      {
        "name": "context.pdf",
        "media_type": "application/pdf",
        "size_bytes": 184022,
        "sha256": "a13b...",
        "stored_ref": "uploads/sess-7781/context.pdf",
        "processor_used": "pdf_text_extract"
      }
    ],
    "channel": "api"
  },

  "routing": {
    "decision": "deep_agent",
    "reason": "Multi-step task with dependent steps: read tickets, then draft a document from them",
    "confidence": 0.88,
    "method": "llm_classifier",
    "classifier_model": "claude-haiku-4-5-20251001",
    "alternatives_considered": [
      { "route": "react", "confidence": 0.41 },
      { "route": "fast", "confidence": 0.03 }
    ],
    "deterministic_override": null,
    "low_confidence_action": null,
    "is_continuation": false,
    "pending_plan_id": null
  },

  "skills_resolved": {
    "strategy_skills": [
      { "name": "planning", "version": "1.0.0" },
      { "name": "coordination", "version": "1.0.0" }
    ],
    "org_skills": [
      { "name": "bank-coding-standards", "version": "2.1.0" },
      { "name": "data-handling-policy", "version": "1.4.0" }
    ],
    "user_skills": [
      { "name": "payments-conventions", "version": "0.3.0" }
    ],
    "composition_order": [
      "strategy:planning",
      "strategy:coordination",
      "org:bank-coding-standards",
      "org:data-handling-policy",
      "user:payments-conventions"
    ],
    "resolved_system_prompt_hash": "sha256:7d11...",
    "conflicts_detected": []
  },

  "validation": [
    {
      "stage": "input",
      "result": "pass",
      "checks": ["well_formed", "attachment_type_allowed", "attachment_size_ok"],
      "findings": [],
      "halted": false,
      "at": "2026-06-17T09:14:22.118Z"
    },
    {
      "stage": "route",
      "result": "pass",
      "checks": ["route_consistent_with_input"],
      "findings": [],
      "halted": false,
      "at": "2026-06-17T09:14:23.402Z"
    },
    {
      "stage": "plan",
      "result": "pass",
      "checks": ["all_steps_reference_registered_agent", "all_tools_available", "no_cycles", "plan_non_empty"],
      "findings": [],
      "halted": false,
      "at": "2026-06-17T09:14:24.910Z"
    },
    {
      "stage": "action",
      "result": "not_applicable",
      "checks": [],
      "findings": [],
      "halted": false,
      "note": "WS1 takes no write actions",
      "at": null
    }
  ],

  "plan": {
    "plan_id": "plan-5521",
    "plan_origin": "free_planned",
    "workflow_id": null,
    "current_plan_hash": "sha256:b8e0...",
    "status": "complete",
    "phase": "complete",
    "created_at_turn": 1,
    "confirmed_at_turn": 3,
    "revisions": [
      { "version": 1, "plan_hash": "sha256:a001...", "created_at_turn": 1, "origin": "generated" },
      { "version": 2, "plan_hash": "sha256:a002...", "created_at_turn": 2, "origin": "revised", "change": "removed pricing step" },
      { "version": 3, "plan_hash": "sha256:b8e0...", "created_at_turn": 3, "origin": "revised", "change": "added confluence draft step" }
    ],
    "approved_version": 3,
    "steps": [
      {
        "id": 1,
        "agent": "researcher",
        "task": "Fetch open tickets for project FOO via Jira",
        "required": true,
        "depends_on": [],
        "status": "complete",
        "result_ref": "blobs/<trace_id>/step-1.json"
      },
      {
        "id": 2,
        "agent": "writer",
        "task": "Draft Confluence update from ticket summary",
        "required": true,
        "depends_on": [1],
        "status": "complete",
        "result_ref": "blobs/<trace_id>/step-2.json"
      }
    ]
  },

  "execution": {
    "agent_invocations": [
      {
        "agent": "lead",
        "purpose": "plan_generation",
        "step_id": null,
        "started_at": "2026-06-17T09:14:23.500Z",
        "ended_at": "2026-06-17T09:14:24.880Z",
        "outcome": "success",
        "llm_call_refs": ["llm-1"],
        "tool_call_refs": [],
        "execution_event_refs": []
      },
      {
        "agent": "researcher",
        "purpose": "step_execution",
        "step_id": 1,
        "started_at": "2026-06-17T09:14:24.950Z",
        "ended_at": "2026-06-17T09:14:26.100Z",
        "outcome": "success",
        "llm_call_refs": ["llm-2", "llm-3"],
        "tool_call_refs": ["tool-1"],
        "execution_event_refs": []
      },
      {
        "agent": "lead",
        "purpose": "synthesis",
        "step_id": null,
        "started_at": "2026-06-17T09:14:27.000Z",
        "ended_at": "2026-06-17T09:14:27.800Z",
        "outcome": "success",
        "llm_call_refs": ["llm-4"],
        "tool_call_refs": [],
        "execution_event_refs": []
      }
    ]
  },

  "llm_calls": [
    {
      "ref": "llm-1",
      "agent": "lead",
      "model": "claude-opus-4-8",
      "model_source": "strategy",
      "system_prompt_hash": "sha256:7d11...",
      "input_messages_hash": "sha256:c0ff...",
      "stop_reason": "end_turn",
      "tokens": { "input": 1820, "output": 410 },
      "latency_ms": 1380,
      "temperature": 0.0,
      "output_summary": "Produced 2-step plan",
      "output_ref": "blobs/<trace_id>/llm-1.json"
    }
  ],

  "tool_calls": [
    {
      "ref": "tool-1",
      "tool": "jira.search_issues",
      "tool_type": "mcp",
      "source": "jira",
      "access_mode": "read",
      "input_params": { "project": "FOO", "status": "open" },
      "input_validated": true,
      "schema_version": "jira-mcp-1.2",
      "result_status": "success",
      "result_summary": "7 issues returned",
      "result_ref": "blobs/<trace_id>/tool-1.json",
      "error": null,
      "latency_ms": 640,
      "hooks_fired": ["pre_tool:log", "post_tool:log"],
      "invoked_by_agent": "researcher",
      "step_id": 1,
      "at": "2026-06-17T09:14:25.200Z"
    }
  ],

  "execution_events": [
    {
      "ref": "exec-1",
      "invoked_by_agent": "test_runner",
      "step_id": 3,
      "iteration": 1,
      "sandbox_id": "sbx-7781",
      "sandbox_image": "python-3.12-test",
      "resource_limits": { "cpu": "1", "memory_mb": 512, "timeout_ms": 30000, "network": "none" },
      "command": "pytest tests/",
      "exit_code": 1,
      "outcome": "completed_with_failures",
      "stdout_hash": "sha256:...",
      "stderr_hash": "sha256:...",
      "output_ref": "blobs/<trace_id>/exec-1.json",
      "duration_ms": 4120,
      "access_mode": "execute",
      "at": "2026-06-17T09:14:25.900Z"
    }
  ],

  "external_data_access": [
    {
      "system": "jira",
      "access_mode": "read",
      "scope": "project:FOO",
      "records_accessed": 7,
      "data_classification": "internal",
      "at": "2026-06-17T09:14:25.200Z"
    }
  ],

  "actions_taken": [],

  "outcome": {
    "status": "success",
    "final_output_summary": "Delivered ticket summary and drafted Confluence update (not published)",
    "final_output_ref": "blobs/<trace_id>/final.json",
    "human_facing_response_hash": "sha256:dd29...",
    "error": null
  },

  "cost": {
    "total_input_tokens": 4120,
    "total_output_tokens": 1190,
    "estimated_cost_usd": 0.0413,
    "pricing_table_version": "2026-06",
    "model_breakdown": [
      { "model": "claude-opus-4-8", "input_tokens": 3900, "output_tokens": 1100 },
      { "model": "claude-haiku-4-5-20251001", "input_tokens": 220, "output_tokens": 90 }
    ]
  },

  "environment": {
    "codebase_ref": null,
    "mcp_server_versions": { "jira": "1.2", "confluence": "1.1" },
    "model_config_version": "sha256:cfg9...",
    "skills_version": "sha256:skl4...",
    "ws1_version": "0.1.0"
  },

  "integrity": {
    "trace_hash": "sha256:final-hash-over-all-fields-above",
    "hash_algorithm": "sha256",
    "written_at": "2026-06-17T09:14:27.890Z"
  }
}
```

---

## 4. Field reference — what each block is for

**`schema_version`** — ties the trace to a schema version so old traces stay interpretable when the schema evolves.

**`trace_id` / `parent_trace_id` / `conversation_id` / `turn_number`** — identity and stitching. Deep agent spans multiple turns (plan, revise, confirm, execute), each its own trace. These fields let a reviewer reconstruct the whole multi-turn flow. `parent_trace_id` links a continuation turn to the one before it.

**`timing`** — when it ran and how long it took.

**`principal`** — who initiated it, in which org and team, with what roles. `team_id` ties into team-level skills and team-enabled tools. Answers "was this user authorised to do this via this system."

**`request`** — the raw input plus its hash (tamper-evidence). `attachments` records each uploaded file by name, type, size, hash, where it's stored, and which processor handled it. Raw content is never inline — only the hash and a `stored_ref`.

**`routing`** — why the request took the path it did. Records the decision, human-readable reason, confidence, the classifier model used, and the alternatives with their scores. `deterministic_override` records if a hard rule forced the route. `low_confidence_action` records what happened if confidence was below threshold (e.g. `asked_for_clarification`). `is_continuation` + `pending_plan_id` are how a turn-2+ message is recognised as resuming a paused deep agent rather than a fresh request.

**`skills_resolved`** — the exact instructions the model received. Records which skills from each tier (strategy/org/user) were active, the order they were composed in, and a hash of the final composed system prompt. `conflicts_detected` flags any skill conflicts. This is the block that answers "what was the model told to do."

**`validation`** — every checkpoint (input, route, tool schema, plan, action), its result, its findings, and explicitly whether it `halted` execution. The `halted` flag distinguishes a stop-execution failure from a logged-and-continued finding. The `action` stage is `not_applicable` in WS1 (no writes).

**`plan`** (deep agent only; `null` otherwise) — the plan as ground truth. `plan_origin` is `free_planned` or `codified`; `workflow_id` names the workflow if codified. `phase` is the deep agent's internal phase (the single source of truth that conversation state is projected from). `revisions` records the full negotiation trail (v1 → v2 → v3) with what changed each time and a hash per version; `approved_version` + `current_plan_hash` prove which exact plan executed. Per-step `status` and `result_ref` record execution progress. This block is the core anti-hallucination and anti-drift guarantee.

**`execution.agent_invocations`** — the delegation trail. Which agent did what, when, linked to the LLM calls, tool calls, and execution events that back it. Lets a reviewer trace the multi-agent flow.

**`llm_calls`** — every model call: which agent made it, which model, `model_source` (`system_default` / `strategy` / `agent_override`), prompt and message hashes, stop reason, tokens, latency, temperature. Full content in the referenced blob.

**`tool_calls`** — every tool execution: tool name, `tool_type` (`mcp` / `external_api` / `builtin`), `source`, `access_mode` (`read`, `execute`, or `generate` for fast/react; `write` only for the deep agent under a human-approved plan — the TraceBuilder write-gate enforces this), validated params, result status/summary, hooks fired, which agent and step invoked it. Full result in the referenced blob.

**`execution_events`** — every sandboxed code execution: which agent, which step, which `iteration` (for capped fix-and-verify loops, each attempt is a separate event), the sandbox id/image, resource limits (note `network: none`), the command, exit code, `outcome` (`completed_with_failures` is a *success* of the step — it ran and reported; only `could_not_run` is a step failure), output hashes, duration. `access_mode` is always `execute`. The limits and `network: none` are what make a security reviewer comfortable.

**`external_data_access`** — a dedicated record of every time the system touched data outside itself, with a `data_classification`. Kept separate from `tool_calls` so the data-access story is legible without parsing every tool invocation. Reviewers look here first.

**`actions_taken`** — writes to real systems. Empty `[]` for fast and ReAct paths and any path where the deep agent does not hold an approved plan — those paths never write, and the empty block is a *machine-checkable proof* that they changed nothing real. The deep agent, under a human-approved plan, populates this block; each entry records exactly one external write. The always-empty property for fast/react is tier-scoped and remains testable in isolation (acceptance tests, gated by the write-gate).

Fast/ReAct: `"actions_taken": []`

Deep agent under an approved plan (example):

```json
"actions_taken": [
  {
    "system": "github",
    "operation": "create_pull_request",
    "target": "owner/repo#42",
    "result_status": "success",
    "result_ref": "blobs/<trace_id>/action-1.json",
    "error": null,
    "invoked_by_agent": "lead",
    "step_id": 3,
    "at": "2026-06-29T10:00:00.000Z",
    "reversible": true,
    "access_mode": "write",
    "tool_call_ref": "tool-5"
  }
]
```

Fields: `system` (target system name), `operation` (the specific write operation), `target` (system-specific identifier of what was changed), `result_status` (outcome string), `result_ref` (blob ref for the full result, or null), `error` (error message if failed, or null), `invoked_by_agent` (which agent performed the write), `step_id` (plan step that authorised the write, or null), `at` (ISO-8601 ms UTC), `reversible` (whether the write can be undone — blast-radius signal for reviewers), `access_mode` (always `"write"` — an action is a write by definition), `tool_call_ref` (links to the `tool_calls[]` entry that performed this write, if any; null when the lead writes without a tool intermediary).

**`outcome`** — success or failure, a summary, a ref to the full output, and a hash of exactly what the human saw. On failure the `error` is here and the rest of the trace explains how it got there.

**`cost`** — tokens and estimated cost, broken down by model, with the `pricing_table_version` used to compute it (pricing changes, so the table is versioned).

**`environment`** — lineage anchors. `codebase_ref` is the git SHA a repo was read/tested at (null if no repo involved); plus MCP, model-config, skills, and WS1 versions. This is the seam WS2 extends: when WS2 makes a PR, the lineage chain (read at SHA → proposed diff → PR against SHA) starts from these fields.

**`integrity`** — a hash over the whole record, making it tamper-evident. For a bank, this is the difference between "logs" and "evidence."

---

## 5. Deliberately excluded (and why)

- **Full prompt/response/tool-output text inline** — kept in referenced blobs so the trace stays a readable index. Hashes tie them together.
- **Raw PII inline** — the trace stores hashes and refs, not raw sensitive content. (Real PII handling is out of scope for the POC; the POC uses non-sensitive test data — see PRD §13.)
- **Chain-of-thought / internal reasoning** — not a first-class field. If captured, it belongs in a blob, not the audit index.
- **Performance micro-metrics** (GC, memory) — operational telemetry, not MRV evidence.

---

## 6. Invariants (must always hold — these are testable)

1. Every request writes exactly one trace, even on failure.
2. `actions_taken` is `[]` for fast and ReAct paths and any path where the deep agent does not hold an approved plan. The deep agent under an approved plan may populate it; the always-empty property for those tiers is enforced tier-by-tier (acceptance tests). The TraceBuilder write-gate is the enforcement point.
3. `access_mode` in `tool_calls` and `external_data_access` is never `write` except for the deep agent under a human-approved plan (gated by the TraceBuilder write-gate). Fast and ReAct paths: never `write`.
4. `execution_events[].access_mode` is always `execute`; every execution event has `network: none`.
5. If `plan` is present, `current_plan_hash` equals the hash of `revisions[approved_version - 1]`.
6. The `integrity.trace_hash` is computed last, over all other fields.
7. No field is omitted to indicate "didn't happen" — use explicit `null`, `[]`, or `not_applicable`.
