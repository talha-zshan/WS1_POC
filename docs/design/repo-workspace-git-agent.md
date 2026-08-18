# Repo-workspace + adaptive git agent — Phase 6

> **Status: SCHEDULED — Phase 6.** Promoted from PROPOSED / NOT SCHEDULED to
> Phase 6 on 2026-07-29 (user-directed re-plan; see PHASE_PLAN.md's decision
> log, "Phase 6 restructured" entry, and CLAUDE.md §2). Phase 6 is the next
> phase after Phase 5 — deep agent depth, which remains IN_PROGRESS and
> CURRENT; this promotion does not change that (not a phase promotion of
> Phase 5, and not self-promoted — the human directed it). Multi-provider LLM
> support, the previous occupant of the Phase 6 slot, MOVED to Phase 7 and
> then, the same day, was RENUMBERED to Phase 8 (TBD / deprioritized,
> design preserved throughout — see PHASE_PLAN.md's decision log, "new
> Phase 7 created — failure recovery" entry) when a new Phase 7 "Failure
> recovery" was created as a pass over this phase's capabilities. This
> promotion is a SCHEDULING change
> only — the design content below (the seven core concepts, the K.1
> relationship, the two OPEN decisions, the staged-adoption/capability
> framing) is UNCHANGED.
>
> **ENTRY GATE CLEARED 2026-08-17.** Both §12 decisions are resolved by the
> human: D-git-2 (the frozen scoped-network TRACE_SCHEMA amendment) is
> SIGNED OFF, and D-git-1 is RESOLVED BY REMOVAL — see §12 for both, and
> PHASE_PLAN.md's decision log for the full reasoning. The D-git-1 removal
> AMENDED this document's design content: §6, §7 and §9 changed, and §16's
> build order was rewritten to match the recorded 6a-6g plan. The frozen
> TRACE_SCHEMA.md itself is still untouched — that amendment lands
> atomically at build block 6b, the same convention as Decisions P4-B and K.
> This document is the phase's design detail — PHASE_PLAN.md's Phase 6
> section points here rather than duplicating it.

**Working title:** Repo-workspace + adaptive git agent.

**Read this doc as capabilities, not workflows.** The deep route is a
GENERAL PLANNER (the lead) over a set of COMPOSABLE capabilities. This
design adds capabilities and lets the lead compose them per request;
it is not designed "for" any particular scenario. Any named example in this
doc (the Jira-to-Bitbucket scenario in §1, or any other) is ONE
illustrative, NON-EXHAUSTIVE traversal of the capability space — never a
supported-list, never a taxonomy the design is structured around.

**Build sequencing:** the design has two independent BUILD stages. **Stage
0** (§3) is the lighter, workspace-free baseline capability (two small
API-only changes) and can ship on its own; Stage 1 is NOT a prerequisite
for it. **Stage 1** (§4 onward) is the full workspace + git capability
design. §3 records the DECISION on how they relate: the workspace is the
default ENVIRONMENT for code work, provisioned by the executor per the
lead's plan (§4, §8); whether git and a remote push are additionally
engaged is a separate, per-plan, capability question — not a live "which
stage" choice. The lead plans and delegates; it does not itself run git or
own the workspace resource (§8 has the full three-actor split: lead / git
agent / executor).

---

## 1. Motivation / context

Today the deep agent is a general free-planner over a CLOSED, API-shaped
toolset (GitHub read + three gated GitHub writes via WS1's own MCP client,
Jira read, the Docker sandbox, skills). The planner itself is already
generic and provider-agnostic — it just names agents and hands them tools;
it never knows whether a tool talks to GitHub or Bitbucket. The genericity
ceiling is the tool interface's access-mode audit contracts, not the route.
Bitbucket and GitHub are interchangeable here — both are git.

### Composable capabilities, not fixed workflows

This is the center of the design and applies to everything below it. The
deep route's value is FLEXIBILITY and ADAPTABILITY: give the lead a set of
independent, composable capabilities, let it compose whatever subset a
request needs, and let workflows EMERGE from that composition. The design
is not structured around, and must not be read as limited to, any
particular sequence of steps. The capabilities this phase is concerned with
are:

```
- cross-system read / research           (existing)
- code generation                        (existing)
- sandbox verification                   (existing, network="none")
- a persistent workspace                 (NEW, §4 — a general multi-file
                                          build/verify environment)
- git operations (clone/commit/push)     (NEW, §6 — a CONDITIONAL capability
                                          that USES the workspace, engaged
                                          only when a plan calls for it)
- gated external writes                  (existing, Decision K)
```

The lead composes whatever subset a request needs; the runtime provisions
exactly what the plan references — this is already how the offline default
works today (no live tools referenced -> nothing spawned) and this phase
extends the same principle to the workspace and git.

**Goal of this phase:** add the workspace and git-operations capabilities
above, so the lead can PLAN steps against a real repo — steps that have the
executor provision the workspace, and, when a plan calls for it, DELEGATE
clone/edit/verify/commit/push to the specialists that actually perform them
(NOT delete, NOT force-push) — rather than the lead performing any of that
work itself (§8).

**Illustrative example — one non-exhaustive traversal of the capability
space:** a Jira ticket ("add test X") carries a link to a Bitbucket repo.
The lead reasons the work needs that repo and plans accordingly: the
executor provisions the workspace; the git agent clones it (git engaged
because an existing repo is involved); the writer edits and it (or the
reviewer) verifies against the real tree; the git agent commits and pushes
a new branch (git plus the gated-write capability engaged because there is
a remote deliverable), with ADAPTIVE conflict/error handling (§6, §9); and
the lead itself opens the PR — the one bookend action that is a forge-API
call, not a git operation, so it stays with the lead rather than the git
agent (§8). This is one example among many possible compositions (e.g. a
greenfield multi-file build that provisions the workspace but never
touches git; a research-only plan that touches neither) — it is not a
supported-list and the design must not be read as scoped to it.

---

## 2. Two orthogonal tracks

This design covers Track B only. Track A is related but out of scope here.

```
Track A — provider BREADTH
  Bitbucket / Confluence / Jira-write are just new hand-written wrapper
  classes + a config/mcp.yaml entry + a _SERVER_TOOLSETS line — API-shaped,
  discrete gated ActionTool writes, ZERO structural change. Related but
  SEPARATE from this phase.

Track B — the workspace + git capabilities (THIS PHASE)
  A persistent workspace (a general multi-file build/verify environment,
  §4, owned by the executor) plus a git-operations capability that
  conditionally operates on it (clone/commit/push, executed by the git
  agent, §6) — composable primitives the lead can PLAN FOR and DELEGATE TO
  for whatever a plan needs, not a fixed pipeline the lead runs itself.
  Built in two independent stages: Stage 0 (§3, the lighter workspace-free
  baseline) + Stage 1 (§4 onward, the full workspace + git design).
```

---

## 3. Capability default: the workspace over ad hoc API edits

The core motivation for this phase (§1) is that the writer currently
generates code BLIND to the existing codebase. That specific problem
decomposes into three things — understanding, editing, verifying — and only
VERIFICATION against the real tree is irreducibly dependent on a persistent
multi-file environment (the workspace, §4). That observation is what
originally raised the question of a cheaper increment ("Stage 0") that
solves most of "blind writing" without provisioning a workspace at all. The
decision below resolves how the workspace capability and the lighter,
workspace-free capability actually relate — as a capability default, not a
workflow branch.

### Decision — the workspace is the default environment for code work (RESOLVED 2026-07-29)

**Issue:** an earlier framing pitted a cheap, API-only edit path against the
full workspace as a live, per-task choice — use the cheap path for
"simple" edits, escalate to the workspace for "heavy" ones.

**Decided:** per-task, size-based selection between the two is REJECTED.
The persistent workspace (§4) is the DEFAULT environment for real code work
on the deep route — the lead plans for it and the executor provisions it
(§4, §8) — not an optional escalation reserved for tasks judged large
enough to need it.

**Reason:**
- work size is unknowable until you start it (a dev cannot know how big a
  change is before doing it), so a size-based rubric between the two is
  unanswerable in practice.
- an unreliable classifier is worse than none: it adds a
  planning-misjudgment surface (and a human-review burden at the approval
  gate) for a saving that cannot be reliably captured.
- bias to the capable environment: the workspace is a functional SUPERSET
  of the API-only edit path (a checkout does everything `push_files` does,
  plus real-tree verification). So defaulting to it costs only setup time
  (e.g. clone time, when cloning is involved) and buys never shipping an
  unverified change — that is the trade we want.

**This is a capability default, not a workflow gate.** Whether the
workspace is provisioned at all, whether it is populated by cloning an
existing repo, and whether the result is pushed anywhere are three
SEPARATE, independent questions the lead answers per plan — not one binary
switch:
- provision the workspace -> whenever a plan needs a persistent multi-file
  build/verify environment. This is now the default for real code work,
  whether or not an existing repo is involved.
- populate it via clone -> ONLY when an existing repo is involved (the git
  capability conditionally engaged).
- push -> ONLY when there is a remote deliverable (git plus the gated-write
  capability conditionally engaged).
- some plans need none of this — e.g. a research-only plan, or a genuinely
  trivial single-file greenfield deliverable that needs neither multi-file
  editing nor verification.

So "the workspace is the default" does NOT mean "every deep code task
clones a repo" — clone and push remain conditional operations layered on
top of the workspace, triggered by what the plan actually needs (§1). The
workspace is useful even with NO git at all, as a general persistent
multi-file build/verify environment (e.g. a greenfield multi-file build) —
which is exactly why it is kept DECOUPLED from git operations (§4, §6):
repo-edit and greenfield-build plans both use the same workspace primitive
and differ only in whether git is engaged.

**Implication for the lighter, workspace-free capability:**
- the cheap WRITE path (regenerate-a-whole-file + `push_files`) is RETIRED
  as a per-task alternative for plans that already provision a workspace —
  WS1 will not maintain two write mechanisms for the same job. It survives
  only for plans that need no persistent multi-file environment at all
  (item 2 below narrows to that scope).
- the D16 read-tool fix (item 1 below) is RETAINED on its own merit —
  reading real repo contents is useful to the researcher, reviewer, and
  writer regardless of which environment capability a given plan ends up
  using. It graduates into baseline system capability, independent of this
  decision.

**Consequences:** D-git-2 (the frozen TRACE_SCHEMA amendment, §12) becomes
unavoidable for any plan that engages the git capability — there is no
lighter git-adjacent alternative to route around it once a plan needs to
clone or push against an existing repo (framing updated in §12; the item's
substance and OPEN status are unchanged). Large-repo clone latency becomes
the one real cost to watch when clone IS engaged (mitigable later via
shallow / sparse clone — an optimization, not a blocker). Human
plan-approval (D15) remains the backstop, unchanged.

### What remains of the lighter, workspace-free capability (Stage 0)

1. **Fix D16** — make the GitHub/Bitbucket READ tool return file BODIES
   (contents), not just metadata/SHAs as today. Pure API/tool change. D16
   is already a tracked item (CLAUDE.md §7) — currently flagged low
   priority, active Phase 5 scope per the 2026-07-22 re-scope — so this
   partially overlaps existing scope rather than adding a new item.
   RETAINED per the decision above, unconditionally.
2. **Give the writer read tools.** Today the writer has ONLY
   `execution_tools` (the sandbox) — no repo read access at all
   (`_specialist_for`'s writer branch: `build_writer(tools=self._execution_tools)`).
   Handing it the READ toolset lets it read the actual code it is
   extending. RETAINED, but its role narrows: when a plan provisions the
   workspace, the writer instead reads from the mounted checkout (§11);
   this API-level grant now matters chiefly for plans that never provision
   a workspace (e.g. a lightweight greenfield deliverable), where the
   writer still benefits from reading neighbouring repo files for context.

### Why the workspace is worth defaulting to

- **Real-tree VERIFICATION** — running the actual test suite with real
  dependencies against a real checkout. The sandbox is `network="none"`
  with no checkout, so it only verifies code runs STANDALONE, not that it
  INTEGRATES. This is the irreducible reason for the workspace — the
  single strongest justification for the decision above.
- **Ergonomic large / multi-file / diff-based editing** — whole-file
  regeneration is fragile at scale; a real working tree + patch
  application is where that stops being fragile.
- **Efficient deep whole-repo exploration** — grep/trace over a local tree
  beats one-file-at-a-time API fetches for large/unfamiliar repos
  (efficiency, not possibility).

### The researcher/writer division this implies

- **Researcher** = task + cross-system comprehension (read the ticket ->
  which repo -> what's wanted -> high-level orientation), including
  determining whether an existing repo needs cloning at all — one of the
  conditional, per-plan questions above, not a fixed step every plan takes.
- **Writer** = CODE comprehension, because for code, understanding and
  editing are inseparable (a dev reads as they write, discovers mid-edit
  they need another file). Which mode the writer runs in follows from
  whichever capabilities the plan engaged, not from a per-task size
  judgment: when the workspace is provisioned it is "mounted in a real
  checkout — reads/greps/edits and verifies against the real suite" (§11);
  when it is not, it is "reads via the retained API read tools, regenerates
  whole files, verifies standalone" (the retained Stage-0 baseline above).
  The writer stops being sandbox-only in either mode.

---

## 4. Core concept 1 — the shared repo-workspace primitive

A general persistent multi-file environment — the genuinely new primitive.
Git operations (§6) are one CONDITIONAL capability layered on top of it,
engaged only when a plan calls for them; they are not the primitive's only
reason to exist (§3).

- A persistent working tree that outlives a single step and is SHARED
  across steps within a plan — e.g., when git is engaged: clone -> writer
  edits -> reviewer reads -> git commits/pushes. That sequence is one
  illustrative use, not the primitive's definition.
- The current specialists are stateless and isolated (task text in, result
  text out, share nothing) — that is what makes them safely serializable. A
  working tree cannot be passed as a text result, so it becomes shared
  mutable state. That breaks the isolated-stateless model for repo work;
  this workspace primitive is the deliberate resolution.
- **Ownership:** the EXECUTOR owns the workspace resource lifecycle, NOT the
  lead/LLM. Provision empty -> populate (by clone, if a plan step calls for
  it) -> steps mount -> GUARANTEED teardown in a `finally`, even on step
  failure, cancel, or crash (it may hold repo content AND the credentials
  used to clone; a half-run plan must not leak it). Cleanup must not depend
  on an LLM remembering to do it.
- **Git auth = SSH key (RESOLVED 2026-08-17).** The git agent authenticates
  to the remote with an SSH key mounted into the workspace container, using
  SSH remote URLs — the ordinary way a developer runs git. Chosen for the
  POC under Decision K's already-waived secret management. Consequences to
  build against: the key is one of the credentials §4's guaranteed teardown
  must not leak; host key verification needs a known_hosts entry for the
  forge host (do NOT disable it); and the key is scoped to the
  `git-remote` network profile (§13), so it is only reachable during the
  bookends. NOTE the resulting SPLIT: the git agent authenticates by SSH
  KEY, while the lead's forge-API actions (opening the PR, §8) authenticate
  by TOKEN — two separate credentials for the same provider, by design,
  because they speak two different protocols.
- Modeled as a serial execution SESSION / context manager: conceptually
  `with workspace_session() as ws: <run the DAG steps against ws>`. When
  git is engaged, the git bookends are the session's open/close.
- EPHEMERAL to ONE plan execution — not durable cross-turn state like the
  plan store.

---

## 5. Core concept 2 — serial, not parallel

Git sits on the critical path at BOTH ends (clone must precede any edit;
push must follow review), so there is no real concurrency to exploit — a
"parallel git process" would sit suspended through the entire middle.

- Any steps sharing the workspace MUST run serially (no concurrent mutation
  of one tree). The executor enforces this.
- **Rejected alternative (recorded deliberately):** a long-lived / parallel
  / outside-the-DAG git process was considered and rejected. The
  parallelism is illusory (ordering is intrinsic to git's data
  dependencies, so pulling git out of the DAG just forces re-imposing the
  ordering by hand across a process boundary); it adds cross-boundary
  coordination (shared-volume locking or RPC file-apply between the writer
  and the tree); and it muddies the one-step-per-unit trace.
- One legitimate (optional, later) latency optimization: prefetch the clone
  during the research step IF the repo URL is known up front (e.g. straight
  from the Jira link, not needing an LLM to read it). Implement as an eager
  start (a `Future`), NOT as an architecture. Not required.

---

## 6. Core concept 3 — the git agent

A NEW specialist: an LLM ReAct loop over git tools. It is the agent that
actually EXECUTES clone/commit/push — the lead only plans for and delegates
to it (§8); the lead never calls git tools directly. Engaged only when the
lead's plan calls for the git capability (§1, §3) — not spawned for
workspace-only or read-only plans. TOOL-FIRST so its token cost
self-scales — if clone/commit/push succeed on the first try, the loop is
2-3 tool calls with almost no reasoning; it only spends tokens proportional
to the trouble it hits. (This answers the concern that invoking a git agent
at both bookends wastes tokens — it does not, for a tool-first agent. The
two bookend invocations also do NOT rebuild the same context: clone-time
context is "a URL"; push-time context is "a diff + a commit message" —
genuinely new information that did not exist at clone time, so a
persistent warm agent would not save those tokens anyway.)

- **Roster:** `PLAN_AGENT_ROSTER` gains `"git"`; `_specialist_for` gains a
  git branch; a `build_git_agent(tools, workspace, step_limit)` builder,
  like the other specialists.
- Runs INSIDE the executor-owned workspace session AND a NEW execution
  context: a persistent checkout + HOST-SCOPED network (allowlisted to the
  ONE git remote host, not the open internet). This is distinct from the
  writer's sandbox (ephemeral, `network="none"`).
- Invoked at the two bookends, when the lead's plan delegates to it; it
  RE-ATTACHES to the workspace each time. Stateless between invocations —
  the SESSION persists, not the agent.
- **System-prompt posture:** you are a git mechanic; run the ops; on a real
  content conflict, `merge --abort`/`reset` to leave the tree clean and
  report failure HONESTLY; never force-push, never delete, never touch a
  protected branch.
  **AMENDED 2026-08-17 (D-git-1 resolved by removal, §12):** this posture
  previously also read "on a rejected push, `fetch` + `pull --rebase` and
  retry ONCE". That line is REMOVED. With new-branch-only push ENFORCED
  (§9), a push creating a branch absent from the remote cannot be rejected
  as non-fast-forward, so the rebase-retry had no case left to serve except
  the one it must NOT serve — silently reconciling divergence that the
  human merge gate (D12) already owns. The git agent is correspondingly
  simpler: clone, commit, push, and fail honestly if any of them fails.

---

## 7. Core concept 4 — the three-class git capability taxonomy

This drives gating, network scoping, and the trace schema amendment (§12).
It classifies git OPERATIONS by access mode, not tasks by workflow.

| Class | Ops | Gated? | Network? |
|---|---|---|---|
| local read | status, diff, log | NOT gated | NO network |
| local write, working tree only | checkout, create-branch, add, commit | NOT gated | NO network |
| network read | clone, fetch, pull --rebase | NOT gated (pulls remote -> local, no remote mutation) | NEEDS network |
| network + external write | push | GATED (`AccessMode.WRITE`, opened only by Decision K's plan-approval write gate) | NEEDS network |

Key consequences: ONLY push is a gated write — consistent with "only the
thing that mutates the remote is gated," the same line the existing
`github_push_files`/`create_pull_request` tools already follow. Two
categories need network. Everything else is local and free.

**Note (2026-08-17, D-git-1):** `fetch` and `pull --rebase` KEEP their
network-read classification above even though §6's posture no longer
mandates a rebase-retry. Classifying them costs nothing, and leaving them
in place means the toolset does not need reshaping if a later phase has a
legitimate use for them.

---

## 8. Core concept 5 — the lead's role ("sets the stage" — orchestration, not execution)

Three distinct actors do this work — the lead does not perform git
operations itself:

1. **Lead (LLM):** PLANS the bookend steps, DELEGATES the git ones to the
   git agent, supplies the generative content the git agent needs (the
   commit message, the PR body), and SYNTHESIZES. It does NOT run git.
2. **Git agent (LLM specialist, §6):** EXECUTES the git operations — clone,
   commit, push — adaptively (the conflict handling, §9).
3. **Executor (deterministic code, §4):** owns the workspace RESOURCE
   lifecycle and the guaranteed teardown.

The lead's arc is four-hat: PLAN + DELEGATE the stage-setting -> delegate
the work -> PLAN + DELEGATE the stage-striking -> synthesize. "Sets the
stage" is an orchestration metaphor — the lead's PLAN BRACKETS the run with
setup/teardown steps; it does not mean the lead performs them.

- The lead PLANS the git bookend steps, when a plan engages the git
  capability at all, and DELEGATES their execution to the git agent — the
  lead never calls git tools directly. Consistent with the existing plan
  contract that reserves "lead" steps for actions on external systems; here
  that contract splits cleanly along what plain git can and cannot do:
  - **git agent -> the git-protocol actions:** clone, commit, push, on the
    working tree.
  - **lead -> the forge-API actions:** opening the PR/MR, posting comments,
    transitioning the ticket — actions plain git cannot perform, which is
    why they stay with the lead instead of being delegated to the git
    agent. This is also why the lead is not idle at the bookends even
    though it delegates the git protocol work: it keeps the API-shaped
    external actions (matching its existing role elsewhere in the plan
    contract) while the git agent takes the git-protocol ones.
- The executor — not the lead — owns the workspace resource lifecycle and
  the guaranteed teardown: provision, mount, and finally-teardown are all
  executor responsibilities (§4). The lead's plan brackets the run with
  these setup/teardown steps; the executor is the one that actually opens
  and closes them.
- **Boundary guard (explicit):** stage-setting means PLANNING AND
  DELEGATING the shared-environment and external-action moments ONLY,
  never performing them directly. The work done inside the environment —
  editing code, running tests, reviewing the diff, gathering facts — stays
  delegated to writer/reviewer/researcher; the git-protocol operations at
  the bookends stay delegated to the git agent. The failure mode to avoid
  is the lead ballooning into a do-everything god-agent (running git
  itself, or editing code itself), which would collapse the multi-agent
  decomposition. Neither the lead nor the git agent is a god agent here —
  the split is simply "what git can do" (git agent) versus "what only the
  forge API can do" (lead).

---

## 9. Core concept 6 — safety bounds

- No delete, no force-push, new-branch-only push. Everything additive and
  reversible-by-deletion.
  **AMENDED 2026-08-17 (D-git-1, §12):** new-branch-only must be genuinely
  ENFORCED, not merely intended. This bullet previously said "reuse the
  existing `_PROTECTED_PUSH_BRANCHES` guard" — but that guard
  (`chatbot/tools/github_write_tool.py:316`) only blocks `main`/`master`,
  so it permits pushing to an existing feature branch and does NOT
  implement new-branch-only. Block 6f tightens it: genuinely-new-branch
  only, unique generated branch names, and honest failure on a branch-name
  COLLISION (the one remaining case where a new-branch push can still be
  rejected — a re-run of the same plan, or a deterministic name) rather
  than rebasing around it.
- Conflict handling: DO NOT auto-resolve content conflicts. An agent
  editing conflict markers can silently produce a wrong merge -> abort
  cleanly and fail honestly. Matches the Phase 4/5
  honest-failure-over-silent-recovery posture.
  **AMENDED 2026-08-17 (D-git-1, §12):** this bullet previously paired the
  above with a SAFE subset — "remote advanced WITHOUT overlapping your
  changes -> `fetch` + `pull --rebase` + retry once". That safe subset is
  REMOVED along with §6's matching posture line. Under enforced
  new-branch-only push there is no rejection to recover from; where the
  base HAS moved incompatibly, the pull request surfaces the conflict to
  the human merge gate D12 already established, which is a better place to
  resolve it than inside an agent loop.

---

## 10. Core concept 7 — plan validation

Mirror the existing rule "any lead step must have a required reviewer in
its dependency chain": ANY git PUSH step must have a reviewer upstream — an
external repo write is never taken unreviewed. One-line addition to
`validate_plan`.

---

## 11. Relationship to the K.1 writer/lead split

Record this in the decision log as a conscious evolution, not a violation.

The K.1 split (writer executes but never writes externally; lead writes
externally but runs no code) is CONSCIOUSLY EXTENDED here: the git agent is
the ONE agent with a combined profile (networked writes to a remote). It is
fully gated (Decision K), scoped (host-allowlisted network, new-branch-only,
no delete/force), and additive. The audit story becomes "there is exactly
one gated, scoped, additive agent that owns networked repo work" — a
deliberate evolution, not a regression.

The writer still runs in its ephemeral `network="none"` sandbox, but for
repo work it may now run IN the shared workspace (the mounted checkout) to
edit and verify against the REAL tree rather than from partial reads, when
a plan provisions the workspace. (This is the workspace-mounted writer
mode — see §3's researcher/writer division for how it relates to the
retained API-read-tools mode of the same specialist.)

---

## 12. Open decisions — RESOLVED 2026-08-17 (entry gate cleared)

> These follow the same convention as WS1's other frozen-schema /
> gate-affecting resolutions (see CLAUDE.md §6, Decisions P4-B, K, K.1):
> not to be decided by an agent unilaterally at build time. Both applied
> only when a plan engages the git capability — Stage 0 (§3) required no
> sign-off beyond the existing D16 item, and plans that never engage git
> never triggered either. **Both are now resolved by the human**, clearing
> Phase 6's entry gate (see the top status banner). Full reasoning for each
> is in PHASE_PLAN.md's decision log, 2026-08-17 entries; summarised below.

**RESOLVED BY REMOVAL — D-git-1, "reviewed == pushed" weakened by
rebase-at-push (2026-08-17).**
Issue as originally posed: the reviewer approves diff D against base B0,
but if the git agent rebases onto B1 at push time, what LANDS is not
exactly what was reviewed. The two options offered were (a) re-run the
reviewer after ANY rebase before allowing the push, or (b) accept as a POC
residual and RECORD the rebase in the trace.
**Decided: NEITHER. The question dissolves.** New-branch-only push is
already decided — Decision D12 (CLAUDE.md §6) and §9 of this document — and
a push that CREATES a branch absent from the remote cannot be rejected as
non-fast-forward. The remote advancing on the base branch is therefore
irrelevant to whether that push succeeds; no rejection means no rebase, and
what lands is exactly the diff the reviewer approved against the base it
was reviewed against. "reviewed == pushed" HOLDS rather than being
weakened-and-accepted. What made this look unavoidable was that the guard
did not enforce the decision that already existed (§9); the fix is to
enforce it (block 6f), not to compensate downstream.
Where the base HAS moved incompatibly, the pull request surfaces the
conflict to the human who was already the merge gate under D12 — resolved
in a UI built for exactly that, optionally handed to another session. The
rebase machinery was solving a problem the human merge gate already owns.
Consequent amendments applied to this document: §6 (posture line removed),
§9 (safe subset removed; new-branch-only recorded as enforced), §7
(fetch/pull keep their classification, unmandated).
**RE-OPEN TRIGGER:** if a future phase ever allows pushing to an EXISTING
branch — Phase 7's failure-recovery re-pushing after a fix is the plausible
one — this question returns and must be re-decided.

**SIGNED OFF — D-git-2, FROZEN TRACE_SCHEMA amendment for "execute with
scoped network" (2026-08-17).** Explicit human sign-off, the same bar as
Decisions P4-B and K. The amendment is NOT applied at sign-off time — it
lands ATOMICALLY at build block 6b, exactly as P4-B's and K's frozen-file
changes did.
IMPLEMENTATION NOTE recorded at sign-off: the amendment is materially
SMALLER than the issue statement below implies. `ResourceLimits.network` is
ALREADY a plain `str` field (`chatbot/tracing/schema.py:215`), so there is
NO dataclass shape change. The sites that actually hard-code `"none"` are
`docs/TRACE_SCHEMA.md:431` (invariant 4), its prose at `:376`, the
capability table at `:42`, the constructor guard at
`chatbot/tools/sandbox.py:145`, and CLAUDE.md §7's D4 item-2. This is why
the build plan can safely pull the amendment forward to block 6b.
Original issue statement, retained for the record: unavoidable — clone/pull/push need network, but
`execution_events` currently hard-codes `network="none"` (the D4 item-2
invariant, CLAUDE.md §7). Needs the same explicit human sign-off as the
P4-B / Decision K frozen amendments. Must define the trace representation
for a scoped-network execution op (e.g. a `network` field carrying the host
allowlist instead of only `"none"`), while KEEPING the "ran code but
changed nothing real" boundary machine-checkable — clone/pull are
network-read-no-mutation; only push is the linked `ActionTaken`.
**Framing update (§3 decision):** since the workspace is now the default
environment for code work, and git is a conditional capability layered on
it that a plan engages whenever an existing repo needs cloning or a remote
deliverable needs pushing, this amendment is no longer avoidable by routing
existing-repo work through a lighter, git-free alternative — it is a
mandatory entry toll for the git capability specifically, whenever a plan
engages it (not for every deep task; plans that never engage git never
trigger it). This changes the framing only; the amendment's substance and
its OPEN status are unchanged and still require explicit human sign-off
before build.

---

## 13. The network boundary — RESOLVED 2026-08-17

Original question: where exactly the network boundary sits during the
MIDDLE verify step. The workspace persists the whole time, but network
should be TRANSIENT/scoped — open only for the git bookends, ideally
`network="none"` for the writer's middle verify. BUT if verifying the
change needs to fetch dependencies (e.g. `pip install`, `uv sync`), that
middle step needs SOME scoped network (a package registry allowlist).

**Decided:** "persistent workspace, transient scoped network", with three
named profiles and a SPLIT middle.

| Profile | Scope | Applies to |
|---|---|---|
| `"none"` | no network | default; the writer's edit work, the reviewer's reads, and the TEST step — unchanged from today's sandbox |
| `git-remote` | the ONE forge host | the git agent's bookends only (clone / fetch / push) |
| `package-registry` | the dependency registries | the INSTALL step only |

**The split:** the middle verify becomes TWO `execution_events` rather than
one — an INSTALL step running only the package manager under
`package-registry`, then a TEST step running the repo's own code under
`"none"`.

**Why:** the workspace exists for real-tree verification (§3), which needs
real dependencies, which must be fetched. But granting the whole middle
registry network would put arbitrary repo code and network reach in the
same execution — precisely what today's `network: none` invariant buys
(TRACE_SCHEMA.md:376: the limits and `network: none` "are what make a
security reviewer comfortable"). Splitting keeps those two things from ever
coinciding. Two events with different scopes also read honestly in the
trace: an auditor sees exactly which step had reach.

**Residual, recorded honestly:** this is a REDUCTION, not an elimination.
Package installs execute arbitrary code themselves (`setup.py`, npm
`postinstall`), so "only the package manager runs with network" is not a
hard guarantee — a materially smaller blast radius, not a sealed one.

**Constrains block 6b:** the trace representation must carry the ALLOWLIST
in the `network` field from day one, so narrowing or adding a profile later
is a config change and not a second frozen-schema amendment.

---

## 14. Concrete change surface (for later planning)

```
NEW
  the workspace session       executor-owned context manager, guaranteed
                               teardown; provisioned whenever a plan needs
                               a persistent multi-file environment
  the git toolset              the ops in §7, carrying the three access
                               classes; engaged only when a plan calls for
                               the git capability
  build_git_agent               specialist builder
  the scoped-network
    execution context          a container with a host-allowlisted network
                               + a persistent volume

MODIFIED
  PLAN_AGENT_ROSTER            + "git"
  _specialist_for              + git branch (engaged when a plan's
                               composition calls for git); writer branch
                               also gains read tools (retained Stage-0
                               baseline, §3 — used when no workspace is
                               provisioned)
  _execute_steps                wrap the run in the workspace session when
                               one is provisioned, guarantee serial access
                               + teardown, thread/mount the workspace
                               handle
  validate_plan                 + reviewer-before-push rule
  the planning
    _TEAM_AND_JSON_CONTRACT
    prompt                      describe the workspace and git as
                               composable capabilities the lead may plan
                               for and delegate to (git-protocol ops to the
                               git agent, forge-API ops to itself), not a
                               fixed sequence and not something the lead
                               executes directly, per §1/§3/§8
  TRACE_SCHEMA                  the scoped-network amendment (OPEN D-git-2)
                               — mandatory whenever a plan engages git
                               (§3, §12)
  the GitHub/Bitbucket read
    tool                        return file bodies, not just metadata/SHAs
                               (retained baseline, fixes D16, §3)

UNCHANGED
  the offline default           no workspace, no network spawned when live
                               tools are off, or when a plan simply doesn't
                               reference these capabilities
  fast / react
  the existing GitHub API
    write tools (create_branch/
    push_files/PR)              remain, scoped to plans that provision no
                               workspace at all (§3 decision) — no longer a
                               per-task alternative to the workspace for
                               plans that do; Track A can coexist
  the gate mechanism             push still gated by Decision K
```

---

## 15. Non-goals / scope boundaries

- NOT auto-resolving true content conflicts (fail honestly).
- NOT concurrent/parallel git.
- NOT durable cross-turn workspaces.
- NOT a fixed workflow or taxonomy of supported scenarios — see §1;
  capabilities are composed per plan, and the design must not be read as
  scoped to any named example in this doc.
- Provider breadth (Track A) is a separate track.

Note: the retained Stage-0 changes (§3) — the D16 read-tool fix and the
writer's read-tool grant — are deliberately NOT bundled into the Stage 1
build below; they are a separate, independent, much cheaper increment that
can still ship first as a build-order head start. This is a SEQUENCING
choice only, not a per-task capability choice: per §3's decision, the
workspace is the default environment for plans that need one, and the
retained API write path (`create_branch`/`push_files`/PR) is scoped to
plans that provision no workspace at all — not offered as a lighter
alternative once a plan does.

---

## 16. Suggested build order (where the risk is)

This order covers **Stage 1** (the workspace + git capabilities), which per
§3's decision is now the default environment for real code work — provisioned
by the executor per the lead's plan (§4, §8), not an optional escalation.
The retained Stage-0 changes (§3: the D16 read-tool
fix + the writer's read-tool grant) are independent and cheaper, and remain
a candidate to ship first as a build-order head start — that is a
sequencing choice, not a substitute for the steps below.

**SUPERSEDED 2026-08-17** by the recorded 6a-6g build plan in
PHASE_PLAN.md's Phase 6 section — read that as authoritative; it is not
duplicated here. The original suggestion was:

```
1. Decide the network boundary (§13).
2. Build the workspace session + lifecycle (guaranteed teardown) — the
   riskiest part.
3. The git toolset (three access classes, §7).
4. The git agent on top (§6).
5. The TRACE_SCHEMA scoped-network amendment (§12, D-git-2) + the
   reviewer-before-push validation rule (§10).
```

Two differences in the recorded plan, both deliberate:
- **the schema amendment moves from fifth to second (block 6b).** The git
  toolset and git agent both emit execution events; building them against
  an invariant known to be about to change means writing the tests twice.
- **the network boundary (§13, item 1 above) is now RESOLVED** —
  2026-08-17, three scoped profiles with the middle verify split into an
  install step and a test step. See §13, which is no longer an open edge.
