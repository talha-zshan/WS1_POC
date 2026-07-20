# WS1 — Key Findings

> Written after reading the whole codebase end to end to author the handbook
> (`docs/handbook/`). These are the things I think are *actually* worth naming — the
> non-obvious properties that emerged, not a restatement of the design. Some are
> critical; a findings doc that only praises isn't one. Two lenses: **the system we
> built**, and **what building it this way reveals about building software with an AI
> agent** (Claude Code) — the evaluation lens.

---

## Part 1 — Findings about the system

### F1. The flexibility was a *byproduct* of the audit requirement, not a goal

The adaptability you noticed — swap the Anthropic SDK for another provider, expose the
whole thing as an MCP server or a webhook — was never designed for. It fell out of a
*different* constraint: a bank's model-risk reviewer needs to own every LLM call and
every trace. Owning the trace forced the two narrow seams (`pipeline.process` in,
`LLMClient` out), forbade a framework (which would hide orchestration), and made WS1 run
its *own* MCP client instead of the SDK connector (`mcp_client.py:1`). Each of those was
an audit decision. The payoff — that surfaces and providers are now adapters on a seam
rather than surgery in the core — was incidental.

**Why it matters:** the most reusable property of the system came from taking the
*hardest* constraint seriously, not from trying to be flexible. Optimize for the
non-negotiable and generality often comes free; optimize for generality directly and you
usually get an abstraction nobody needed.

### F2. The entire write-safety story reduces to one auditable line

"Can this AI change production?" is the question that kills agentic adoption in a
regulated shop. WS1's answer is that a reviewer can verify the whole write-safety posture
by reading a *handful* of lines: `open_write_gate()` is called in exactly **one** place
in the codebase (`strategies/deep_agent/strategy.py:287`), reached only after a
content-hash-verified plan approval, and the builder refuses to record any write with the
gate closed (three guards, `trace.py:355/385/393`). Everything else — fast, react, an
unapproved plan — is provably read-only, with an acceptance test on `actions_taken == []`.

**Why it matters:** the design choice wasn't "make writes safe," it was "make write-safety
*reviewable*." Don't distribute a dangerous capability and try to constrain it everywhere;
funnel it through one gate and make that gate the whole audit surface. That is a
transferable pattern for any high-stakes agent capability.

### F3. WS1 never trusts the model to obey — it makes disobedience structurally impossible

The recurring move across the codebase is to convert "we instructed the model not to" into
"the model physically cannot":

- The ReAct step cap is a real `range(step_limit)` counter, not a prompt (`loop.py`).
- A researcher's tools are fixed at construction; `require_read_only` *raises at build
  time* if a write/execute tool is in its set (`agents/base.py:73`).
- The writer can hold *only* the sandbox (`require_execute_only`), so
  generated-then-executed code cannot reach a real system.
- Model-supplied paths pass a textual guard (`check_relative_path`) that rejects even
  invisible Unicode that could spoof a PR diff (`validation/paths.py`).

**Why it matters:** this is the line between "aligned by instruction" and "aligned by
construction." For anything you actually cannot afford the model to get wrong, the finding
is blunt — a prompt is not a control; a code path is.

### F4. It runs entirely offline with a fake model — which is also proof the seams are real

Because the one SDK touchpoint sits behind the `LLMClient` Protocol, the *entire*
orchestration — routing, planning, delegation, the gated write path, tracing — executes
deterministically against a `FakeLLMClient` with no network call, at ~95% coverage.
Testing an LLM agent this thoroughly is unusual. And it's self-reinforcing: the fact that
a fake proves the whole system means the seams aren't decorative — a seam you can
substitute is a seam that's actually load-bearing.

**Why it matters:** "can I run this offline with a stub model" is a sharp test of whether
an agent architecture has real boundaries or just aspirational ones. WS1 passes it, and
that's a stronger statement about the design than any diagram.

### F5. Execute and write live in different agents — a clean answer to a hard problem

"Let the agent verify its own generated code, but never let generated code touch prod" is
a genuinely awkward requirement. WS1's K.1 revision solves it structurally: the **writer**
runs code in the sandbox but cannot write externally; the **lead** performs the GitHub
writes but never runs code (`live_tools.py:42`, the deliberate split). Self-verification
and external action are separated by *which agent holds which tool*, which is also what
keeps the review-gate sound.

**Why it matters:** capability separation across agents (not just across tools) is an
underused safety primitive. The interesting agentic-safety boundaries are often "who is
allowed to hold this," not "what is this allowed to do."

### F6. (Critical) Structural safety has a ceiling — and WS1's two residual risks mark it exactly

The structural approach (F2, F3) is cheap and strong for *shape*: an approved,
review-gated plan runs; a write can't happen twice; a researcher can't write. But the two
accepted residual risks show precisely where structure stops paying off:

1. The plan-hash checks that the *approved plan* runs — not that the approved step *text*
   matches the concrete write *parameters* chosen at execution time.
2. The review-gate guarantees a reviewer step *ran* — not that its *verdict* was "approve."

Both are semantic, not structural. Closing them needs content-level binding or a
model-in-the-loop check — the exact thing structure can't give you cheaply.

**Why it matters:** honest finding — "make it structural" is the right instinct until you
need *meaning* (does the text match the action; did the reviewer actually agree). Know
where your structural guarantees end, and don't let their strength on shape lull you into
thinking they cover content.

---

## Part 2 — Findings if WS1 is read as an evaluation of building *with* Claude Code

If the real subject is "what does building a non-trivial system across many agent sessions
teach us," the artifacts left behind are the evidence. Here the findings are about the
*process*, and they're the ones I'd most want to carry to the next agent-built project.

### F7. The five-doc canonical set is an externalized memory architecture — and it's the single biggest reason a long, multi-session build stayed coherent

An agent is effectively stateless between sessions and context-bounded within one. WS1's
answer is a layered external memory where **each doc has exactly one job and a defined
read-trigger**:

- `PRD.md` — intent (*what/why*), rarely changes.
- `TRACE_SCHEMA.md` — the frozen contract.
- `ARCHITECTURE.md` — the built system, kept current.
- `PHASE_PLAN.md` — the build log + decision log.
- `CLAUDE.md` — session context; explicitly says "read this first, then only the PRD
  sections for what you're building this session."

That last instruction is the crux: it tells the agent *what to load when*, so context is
spent on the right slice instead of re-reading everything. This is not documentation for
humans — it's a working memory system for a stateless actor.

**Why it matters:** the highest-leverage investment in agent-assisted building isn't a
better prompt, it's a disciplined memory/doc layer with single-responsibility files and
explicit load rules. It's what let session N build coherently on session N-1's decisions.

### F8. The decision log is the anti-drift mechanism, and it works because the decisions are load-bearing

D1–D14 and A–K.1 aren't an archive — they're referenced *while building* ("use the
default, flag it"; "resolved 2026-…"; the K.1 revision entry rewriting an earlier
choice). Every decision records issue → what-was-decided → why. Across resets, this is
what stops an agent from silently re-deciding or contradicting itself — the single failure
mode most likely to make a long AI build incoherent.

**Why it matters:** for AI-assisted work specifically, a decision log isn't good hygiene,
it's load-bearing infrastructure. Without externalized "why," each fresh session is one
plausible-but-different reinterpretation away from drift.

### F9. Freezing the contract first channels the agent's generativity

The trace schema was frozen as *build step 1*, before any strategy code, and amendments
(P4-B) required explicit human sign-off. The effect on an agent is specific: given a
frozen interface to build *against*, its generativity goes into *filling the interface*
rather than *inventing structure ad hoc*. The most dangerous thing a capable code-writer
does — quietly reshape the data model as it goes — is taken off the table.

**Why it matters:** the counter-intuitive lesson is that constraining the agent *earlier*
(freeze the hardest-to-change thing first) produces more, not less, useful output. A frozen
spec is a channel, not a cage.

### F10. Phase gates plus "never self-promote" kept the human at the right cadence

The build ran in small phases, each ending with review + green tests + an *explicit human
confirmation* before advancing — and a hard rule that "Claude Code never self-promotes to
the next phase." This is the correct division of labor: the agent runs fast within a
bounded scope, and the human stays in the loop precisely at scope boundaries, not on every
line.

**Why it matters:** the failure mode of an eager agent is running ahead of verified
ground. Phase gates make each phase build on something *checked*, not hoped-for, and put
the human decision exactly where judgment is actually needed.

### F11. Invariants-as-tests turn "the agent might break it" into "the agent can't break it silently"

The `actions_taken == []` rule has an acceptance test. So when the gated write was added
(Decision K), the agent couldn't quietly relax the invariant — it had to *consciously and
visibly* rewrite ~4 guards and re-scope the assertion tier-by-tier, all recorded. The test
was a tripwire on the one property that mattered most.

**Why it matters:** if you want to trust agent-written code that touches a critical
guarantee, encode the guarantee as a test *first*. It converts a silent regression into a
loud, reviewable decision. This is arguably the single most important habit for trusting
an AI on a codebase with real invariants.

### F12. (Critical) Doc-as-memory only works while the freshness discipline holds — and WS1 already shows the failure mode

The same discipline that makes F7 powerful also creates a liability: a lot of authored
prose that can fall behind the code. WS1 already has a stale artifact — the `site/` HTML
explainer stops at `12-roadmap-phase4`, describing the deep agent, gated writes, and web
UI as *future roadmap* when they're built and green. That's precisely why you asked for a
fresh handbook. The memory layer is an asset only as long as it's maintained; the moment a
doc drifts, it becomes confidently-wrong context — worse than no doc.

**Why it matters:** honest finding — the doc-heavy approach has a standing tax, and "which
doc is authoritative, and is it current" is a real operational question, not a solved one.
The mitigation WS1 got right (each doc names its own freshness/status and its
relationship to the others) is necessary but not sufficient; something drifted anyway.

---

## Synthesis — the one finding under all of them

The thing I keep landing on is that **the discipline that produced a good *system* and the
discipline that produced a good *build* are the same discipline** — because they're the
same problem wearing two hats.

Making the deployed model safe and making the agent-that-writes-the-code trustworthy both
came down to: **own your seams, record your decisions, and make your guarantees structural
rather than trusted.**

- *Own your seams* — one LLM boundary, one write gate (F2, F4) — is the same instinct as
  *one canonical doc per concern with explicit load rules* (F7).
- *Record your decisions* so the deployed system is auditable from its trace (F1) is the
  same instinct as a *decision log* so the build is coherent across resets (F8).
- *Make it structural, not trusted* — caps as counters, scope at construction (F3) — is the
  same instinct as *freeze the contract first* and *invariants-as-tests* (F9, F11).

And both hats have the same ceiling (F6, F12): structure and records handle *shape* and
*continuity* beautifully, but the moment you need *meaning* — does the write match what was
approved; is this doc still true — you're back to needing a judgment in the loop, human or
model. WS1's real lesson isn't that structure replaces trust. It's that structure buys you
a small, legible surface where trust still has to live — and shrinking that surface, in the
system *and* in the build, is most of the game.

---

*Companion to the [handbook](handbook/README.md). Grounded in the same source reading;
opinions are mine, offered for argument, not as settled doctrine.*
