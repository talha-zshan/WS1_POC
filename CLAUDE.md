# WS1 — Session Context (CLAUDE.md)

> **Read this file first, every session.** It is under 2 minutes.
> Then read the PHASE_PLAN.md section for the CURRENT PHASE only (link in §1).
> Do not read all build docs at every session — that wastes context.
> Only read other docs when §3 below says to.

---

## 1. Current state

```
PHASE:          1 — The spine
STATUS:         BUILT — full spine done & green; awaiting human verification
WORKING ON:     nothing — spine complete: tracing, state, conversation + store,
                conversation agent, router (stub → "fast"), dispatcher, pipeline
                (owns trace, written on every path), input validation, fast
                strategy (echo placeholder), build_pipeline factory.
                87 tests, 100% cov on chatbot/, mypy strict + ruff clean.
NEXT STEP:      human runs/verifies the spine end to end. On confirmation →
                mark Phase 1 COMPLETE and move to Phase 2 (fast path).
BLOCKED ON:     human end-to-end verification of the spine
NOTE:           TRACE_SCHEMA.md is FROZEN (2026-06-22). Do not modify
                without explicit human decision.
PHASE DETAIL:   → read PHASE_PLAN.md § "Phase 1 — The spine"
```

---

## 2. Phases at a glance

```
0  freeze & scaffold     COMPLETE
1  the spine             NOT_STARTED   <- CURRENT
2  fast path             NOT_STARTED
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

## 6. End-of-session update instructions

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
