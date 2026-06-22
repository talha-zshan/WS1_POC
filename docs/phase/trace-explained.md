# Understanding the Trace

> **Who this is for:** anyone — technical or not — who wants to understand what
> WS1's "trace" is, why it exists, and how a single trace lets you reconstruct an
> entire run from beginning to end. No prior knowledge of the codebase needed.

---

## 1. What is a trace, in one sentence?

A **trace is the complete, tamper-evident record of one request** — everything
the system was told, every decision it made, everything it looked at or ran, and
exactly what it gave back — written to a single file the moment the request
finishes.

Think of it as the **black box flight recorder** for one interaction. After the
fact, someone who wasn't there can open that one file and replay the whole flight:
who flew, where it went, every decision the autopilot made, and where it landed —
without needing the plane.

---

## 2. Why does it exist?

WS1 is built for a **regulated bank**. When a system helps make decisions, the
bank must be able to answer, for *any* past request:

- **Who** asked, and were they allowed to?
- **What** exactly did they ask?
- **How** did the system decide to handle it, and why that way?
- **What instructions** was the AI given?
- **What did it look at** (data, systems, files)?
- **Did it change anything real?**
- **What did the person actually receive?**
- **Can we prove this record wasn't altered later?**

This need is called **MRV** — Model Risk / records that are *reconstructable*,
*attributable*, and *tamper-evident*. The trace is how WS1 delivers it. A plain
log says "something happened." A trace is **evidence**.

The guiding question behind every field is:

> *Can a reviewer reconstruct exactly what happened and why — from this record
> alone, without access to the running system?*

If a field doesn't help answer that, it isn't in the trace.

---

## 3. A real example

This is an actual trace, produced by running the spine:

```bash
.venv/bin/python scripts/run_spine.py "how many cm in 5 meters"
```

```json
{
  "schema_version": "1.0.0",
  "trace_id": "2788244d-2419-4fb2-9262-18e71e7426a7",
  "parent_trace_id": null,
  "conversation_id": "local-run",
  "turn_number": 1,
  "timing": {
    "started_at": "2026-06-22T23:01:30.033Z",
    "completed_at": "2026-06-22T23:01:30.034Z",
    "duration_ms": 1
  },
  "principal": {
    "user_id": "u-local",
    "org_id": "org-local",
    "team_id": "team-local",
    "roles": ["analyst"],
    "session_id": "sess-local"
  },
  "request": {
    "input_text": "how many cm in 5 meters",
    "input_hash": "sha256:10e17924834a46e1476845e9d089644a41e3548d72646311418bbe378a7693ab",
    "attachments": [],
    "channel": "api"
  },
  "routing": {
    "decision": "fast",
    "reason": "stub classifier routes all new requests to the fast strategy",
    "confidence": 1.0,
    "method": "stub",
    "classifier_model": null,
    "alternatives_considered": [],
    "deterministic_override": null,
    "low_confidence_action": null,
    "is_continuation": false,
    "pending_plan_id": null
  },
  "skills_resolved": null,
  "validation": [
    {
      "stage": "input",
      "result": "pass",
      "checks": ["well_formed", "attachment_size_ok"],
      "findings": [],
      "halted": false,
      "at": "2026-06-22T23:01:30.033Z",
      "note": null
    }
  ],
  "plan": null,
  "execution": { "agent_invocations": [] },
  "llm_calls": [],
  "tool_calls": [],
  "execution_events": [],
  "external_data_access": [],
  "actions_taken": [],
  "outcome": {
    "status": "success",
    "final_output_summary": "echo: how many cm in 5 meters",
    "final_output_ref": "blobs/2788244d-2419-4fb2-9262-18e71e7426a7/final.json",
    "human_facing_response_hash": "sha256:8c2dd96ebd86ad94b5869d3e7a5b373fa478ab11d4617ff4d1a2b10a28d6b173",
    "error": null
  },
  "cost": {
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "estimated_cost_usd": 0.0,
    "pricing_table_version": null,
    "model_breakdown": []
  },
  "environment": {
    "codebase_ref": null,
    "mcp_server_versions": {},
    "model_config_version": null,
    "skills_version": null,
    "ws1_version": "0.1.0"
  },
  "integrity": {
    "trace_hash": "sha256:612db1be6db7c9fbc84ebcfae7b98f97fd8dab63de1b2c19ed0fa05c3bfdbe89",
    "hash_algorithm": "sha256",
    "written_at": "2026-06-22T23:01:30.034Z"
  }
}
```

Alongside it, a **blob file** holds the full response content:

```json
// data/traces/blobs/2788244d-.../final.json
{ "response": "echo: how many cm in 5 meters" }
```

---

## 4. Reading the run from A to Z

Here is the entire run, reconstructed **only** by reading the trace above — which
is the whole point.

1. **This is one specific request.** `trace_id` is its unique fingerprint.
   `parent_trace_id` is empty, so it doesn't continue an earlier step. It belongs
   to conversation `local-run` and is `turn_number` 1 — the first message.

2. **It happened at a known time and was fast.** `timing` says it started and
   finished at 23:01:30 UTC and took `1` millisecond.

3. **We know who asked.** `principal`: user `u-local`, in org `org-local`, team
   `team-local`, with the role `analyst`. In a real deployment this answers
   "was this person authorised to do this?"

4. **We know exactly what they asked.** `request.input_text` is
   *"how many cm in 5 meters"*. The `input_hash` is a fingerprint of that exact
   text — if anyone later claimed the question was different, the hash would not
   match. No files were attached. It arrived via the `api` channel.

5. **We see how the system decided to handle it, and why.** `routing.decision` is
   `fast`, with a plain-English `reason`. `method: "stub"` is honest about *how*
   that decision was made (in this spine phase it's a placeholder that always
   chooses `fast`; later it becomes a real classifier, and this block will then
   show the model used and the alternatives it weighed). `is_continuation: false`
   confirms it was treated as a fresh request, not a reply to a paused task.

6. **We see the safety checks.** `validation` shows one checkpoint, `input`, which
   `pass`ed: the request was `well_formed` and any attachments were within size
   limits. `halted: false` means nothing stopped the request here. If a check had
   failed, it would say so explicitly and `halted` would be `true`.

7. **We see what the AI was told and did — here, nothing yet.** `skills_resolved`
   (the instructions given to the model), `llm_calls` (model calls), and `plan`
   (multi-step plans) are empty/`null`. This spine version uses a trivial
   strategy with **no AI call**, and the trace says so plainly rather than hiding
   the gap. In later phases these blocks fill with the exact instructions, model,
   and prompts used.

8. **We see what it touched in the outside world — nothing.** `tool_calls`,
   `external_data_access`, and `execution_events` (sandboxed code runs) are all
   empty. It read no systems and ran no code.

9. **We can prove it changed nothing real.** `actions_taken` is `[]` — empty. This
   is a dedicated, *always-empty* block in WS1. An empty box here is a
   machine-checkable promise: **this system took no action on any real system.**
   (When a future version is allowed to act, this is the only place that gets
   populated — so the boundary is provable, not just claimed.)

10. **We know exactly what the person received.** `outcome.status` is `success`.
    The full reply lives in a referenced blob (`final_output_ref`), and
    `human_facing_response_hash` is a fingerprint of *exactly* what the user saw —
    so you can prove the displayed answer matches the record. The reply was
    *"echo: how many cm in 5 meters"*.

11. **We know what it cost** (`cost` — zero here, since no model was called) and
    **the exact version of the system and config** that produced it
    (`environment` — e.g. `ws1_version: 0.1.0`). This is the lineage anchor.

12. **We can prove the record wasn't tampered with.** `integrity.trace_hash` is a
    single fingerprint computed over *every other field above*. Change any
    character anywhere in the trace and recomputing this hash would no longer
    match. This is what turns the file from a "log" into "evidence."

From those twelve points, a reviewer who never saw the system can state with
confidence: *this analyst asked this exact question at this time; the system chose
the fast path for this stated reason; it passed input validation; it called no AI,
read no data, ran no code, and changed nothing real; it returned this exact answer;
and here is the proof none of this was altered afterwards.* That is A to Z, from
one file.

---

## 5. Why it is designed this way

| Design choice | Plain-language reason |
|---------------|------------------------|
| **One file per request, written once at the end** | One self-contained story per interaction; never edited after the fact. |
| **Written even when the request fails** | Failures are the *most* important records. A failed request produces a trace as complete as a successful one — never a silent gap. |
| **Hashes everywhere (input, response, whole trace)** | Fingerprints turn the record into tamper-evident evidence. If the content changes, the fingerprint stops matching. |
| **"Index, not dump"** | The trace stays short and readable, like a table of contents. Bulky content (full prompts, responses, tool output) lives in separate **blob** files the trace *points to* by reference and hash. |
| **Separate boxes for different risks** | Reading data, running code, and changing real systems each get their own block. Keeping `actions_taken` separate and always-empty makes "it changed nothing" *checkable by a machine*. |
| **No silent gaps** | If a stage didn't happen, the trace says so with an explicit `null` or empty list — it never just leaves a field out. An empty box is information, not an oversight. |
| **Plain-English reasons next to decisions** | "The system inferred something" is weak. "It chose `fast` for *this* stated reason" is strong. Every consequential decision carries its rationale. |

---

## 6. The two ideas worth remembering

- **Reconstructable + attributable + tamper-evident.** You can replay the run,
  see who and what was responsible, and prove the record is intact.
- **The empty `actions_taken` box is a feature.** In WS1, that box is *always*
  empty, and that emptiness is the proof that the system is advisory — it suggests,
  a human acts. The trace makes that boundary visible and verifiable on every
  single request.

---

*Authoritative field-by-field definitions live in
[`../TRACE_SCHEMA.md`](../TRACE_SCHEMA.md). Implementation notes are in
[`../TRACING.md`](../TRACING.md). What the spine does overall is in
[`phase1.md`](./phase1.md).*
