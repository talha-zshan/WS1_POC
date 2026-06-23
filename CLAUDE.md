# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          2 — Fast path
STATUS:         NOT_STARTED (Phase 1 complete & confirmed; gating decisions resolved)
WORKING ON:     nothing — Phase 2 is unblocked and ready to start (do not start
                until told to move on)
NEXT STEP:      build the fast path: skills (3 tiers + composer + source-agnostic
                store), model resolver (3-level), real fast strategy (one LLM
                call, composed prompt, no tools), route validation.
BLOCKED ON:     nothing — D1/D3 implemented, D2 accepted as-is, D4 deferred
                (see §6 Resolved decisions and §7 Come back to)
NOTE:           TRACE_SCHEMA.md is FROZEN (2026-06-22). Do not modify
                without explicit human decision.
PHASE DETAIL:   → read PHASE_PLAN.md § "Phase 2 — Fast path"
```

---

## 2. Phases at a glance

```
0  freeze & scaffold     COMPLETE
1  the spine             COMPLETE
2  fast path             NOT_STARTED   <- CURRENT
3  react path            NOT_STARTED
4  deep agent core       NOT_STARTED
5  deep agent depth      NOT_STARTED
6  journeys & polish     NOT_STARTED
```

---

## 3. What to read — two session types

### First session of a NEW phase
Read the PHASE-START READ list in that phase's section in PHASE_PLAN.md.
It is broader than a normal session — it orients you on the territory before
you build into it.

### Continuation session (already in a phase)
**Always:** this file + the current phase section in PHASE_PLAN.md (§1 pointer).
**Then only the PRD sections covering what you are building this session:**

```
building / touching:             read these PRD sections:
  pipeline + conversation agent   §3, §6, §7
  router                          §6, §4.1, §13
  fast strategy                   §4.2, §10, §11, §12
  react strategy                  §4.3, §12, §12.1
  deep agent — planning           §5, §6, §7
  deep agent — execution          §5, §8, §9.3
  deep agent — codified workflow  §5.4
  skills                          §11, §11.1, §11.2, §11.3
  tools / MCP                     §12, §9.4
  validation                      §13
  tracing                         TRACE_SCHEMA.md + PRD §15
  models                          §10
  storage                         §14, §3.7
  sandbox                         §9.2
  e2e journeys                    §17.1
```

**ARCHITECTURE.md** — read at every phase start (it's short). Update only when a
component ends up genuinely different from what's described, or to fill in
"(pending)" sections as things land. Changes will be rare — the architecture
is settled; this doc describes it.

---

## 4. Critical rules — never violate

```
raw SDK only             no LangChain or agent framework (PRD §3.6)
freeze trace schema      before writing any strategy code (build step 1)
actions_taken = []       always empty in WS1 — there is an acceptance test
source-agnostic store    store.get_user_skills(user_id) — never hardcode
                         a repo path (PRD §11.2)
hard cap in CODE         fix-and-verify cap is a real counter, not a prompt
                         (PRD §9.3)
trace on failure         written even on unhandled failure — top-level handler
                         (PRD §15)
single writer of state   conversation state: conversation agent only (PRD §6)
lead owns plan store     only the lead reads/writes plans (PRD §7)
documentation            never written by the main session or any Opus agent.
                         always delegated to doc-keeper, no exceptions.

git discipline        conventional commits after every completed step.
                      push to origin after every phase milestone.
                      branch per phase: phase-0, phase-1, etc.

build model         /model opus for all phases. Haiku only for the 
                    router classifier (that's a runtime config, not here).
```

---

## 5. Open decisions (do not invent — use the default, flag it)

```
which two MCPs          default: Jira, Confluence
ReAct step limit        default: 10
fix-and-verify cap      default: 5
low-confidence routing  default: ask for clarification
cost pricing source     default: versioned models.yaml companion
container runtime       confirm with platform team
Q1: user self-author?   policy — does not block POC build
```

---

## 6. Resolved decisions

> Decisions we have made and locked in. Each says what the issue was and what we
> decided. New resolved decisions go here (or, if narrowly phase-specific, the
> PHASE_PLAN.md decision log).

```
D1 — StrategyResult.next_state          RESOLVED 2026-06-23
  Issue:   the pipeline hardcoded the post-strategy conversation state to IDLE,
           so a strategy had no way to pause (AWAITING_INPUT) or stay BUSY.
  Decided: add a defaulted field next_state: ConversationState = IDLE to
           StrategyResult; the pipeline now transitions to result.next_state.
           Fast/ReAct are unchanged (default IDLE); the deep agent will return
           AWAITING_INPUT / BUSY in later phases. Implemented + tested.

D2 — frozen-dataclass mutable dict fields  RESOLVED 2026-06-23 (accept as-is)
  Issue:   ToolCall.input_params and Environment.mcp_server_versions are dict
           fields on frozen dataclasses; frozen=True does not freeze dict
           CONTENTS, so they can be mutated in memory.
  Decided: accept as-is, no hardening. to_dict() deep-copies on persist, so the
           written trace and integrity hash are safe; the system is
           single-threaded / single-conversation by design. No code change.

D3 — LLM-call builder ergonomics         RESOLVED 2026-06-23
  Issue:   recording an LLM call was fully manual (hand-pick the llm-N ref,
           add_blob, wire output_ref, record) — error-prone and about to be
           repeated by every strategy.
  Decided: add TraceBuilder.record_llm_call_with_blob(...) — auto-assigns
           sequential llm-N refs, stores the output blob, wires output_ref, and
           returns the ref. Landed BEFORE the fast strategy's first real call.
           Raw record_llm_call kept. Implemented + tested.
```

---

## 7. Come back to (deferred — decide later)

> Things we deliberately deferred to keep the POC moving. Each says what it is
> and what still needs deciding. Revisit at the noted trigger. New deferrals go
> here.

```
D4 — trace-invariant enforcement in code   DEFERRED 2026-06-23 (POC focus)
  What it is: TRACE_SCHEMA invariants are documented but NOT enforced in the
    dataclasses —
      (1) access_mode never "write" (ToolCall / ExecutionEvent /
          ExternalDataAccess),
      (2) ResourceLimits.network always "none" for execution_events,
      (3) AgentInvocation cross-refs (llm_call_ref / tool_call_refs /
          execution_event_refs) must point at refs that actually exist,
      (4) llm_call_ref singular vs plural — an agent can make multiple LLM
          calls; this may need to become llm_call_refs (tuple).
  Still to decide: whether to add __post_init__ guards for (1)-(3) (no
    schema-SHAPE change, safe) and whether (4) warrants amending the FROZEN
    TRACE_SCHEMA.md (requires explicit human sign-off).
  Revisit when: the deep agent (Phase 4) starts emitting agent invocations /
    tool calls / execution events — that is when these invariants first carry
    real weight. Nothing in Phases 2–3 emits them.
```

---

## 8. End-of-session update instructions

```
step 1 — PHASE_PLAN.md (always):
  • update this phase's status block (done, working, broken, next step)
  • add a session log entry
  • if an [OPEN] item was resolved, add it to the decision log

step 2 — ARCHITECTURE.md (only if a component differs from what's described
          or a pending section can now be filled in — otherwise skip):
  • update the relevant section

step 3 — PRD.md (only if a design decision changed — rare, deliberate):
  • update the relevant section and flag the change

step 4 — THIS FILE (always):
  • phase COMPLETE (human confirmed + said move on):
      update §1: new phase, NOT_STARTED, new next step, new PHASE DETAIL link
      update §2: mark old phase COMPLETE, new phase as CURRENT
  • phase NOT complete:
      update §1: new status + next step within the phase
      §2 unchanged

step 5 — commit everything
```

**The human confirms phase completion.** Claude Code never self-promotes to the
next phase. Only update to a new phase when explicitly told to move on.

---

*Snapshot only — no history here. Full record: PHASE_PLAN.md.*
