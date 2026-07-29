"""Routing-accuracy harness — does shape grounding help the cheap classifier?

Decision J calls its rubric "a refinable starting rubric — validate/tune once
react and deep actually run", and the strategy-shape grounding refinement
(docs/design/router-strategy-grounding.md) is explicitly a change to TEST rather
than assume. This is that test: it classifies a labelled request set twice —
once with the Q1/Q2 rubric alone, once with ``config/router.yaml``'s shape
grounding added — against the real classifier model, and prints per-variant
accuracy. Re-run it after editing those descriptions.

Reporting is split deliberately:

  CLEAR cases  — requests whose label follows from Decision J's mapping without
                 argument. Accuracy here is the number that matters.
  SEAM cases   — requests sitting on the acknowledged react/deep fuzzy boundary,
                 where the label is a judgement call. Reported separately and
                 NOT mixed into the headline: the design note is explicit that
                 grounding is not expected to resolve this seam, so folding
                 these in would flatter or punish the change for the wrong
                 reason.

Run:  uv run python demos/eval_router_grounding.py
Needs ANTHROPIC_API_KEY (real classifier calls — ~2 per case, all on the cheap
router model).
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from chatbot.core.classifier import RouteClassifier, build_rubric, default_rubric
from chatbot.models.client import AnthropicLLMClient
from chatbot.models.resolver import ModelResolver

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Case:
    message: str
    label: str
    seam: bool = False


# --- the labelled set -----------------------------------------------------
# Labels follow Decision J's mapping, assigned from the rubric alone:
#   fast  = no external data needed (pure reasoning)
#   react = needs external data/action, but not plan-worthy
#   deep  = needs external data/action AND a confirmable plan is worth it

_FAST = [
    "Explain the difference between a mutex and a semaphore.",
    "What does the 'D' in SOLID stand for, and why does it matter?",
    "Rewrite this to be more concise: 'Due to the fact that the server was "
    "down, we were unable to proceed.'",
    "Give me three name ideas for a CLI tool that pretty-prints JSON.",
    "Is a linked list or an array better for frequent inserts at the head?",
    "Summarise the CAP theorem in two sentences.",
    "What are the common causes of a memory leak in a Python service?",
    "Write a regex that matches an ISO-8601 date.",
    "Explain what a race condition is, for a junior developer.",
    "What's the difference between a rebase and a merge, conceptually?",
]

_REACT = [
    "What's the current status of Jira ticket FOO-101?",
    "Read the README in our repo and tell me what the project does.",
    "How many open pull requests are there on the WS1_POC repo right now?",
    "Fetch the description of Jira issue FOO-101 and summarise it for me.",
    "What's in config/models.yaml on main?",
    "List the files in the docs directory of our repo.",
    "Which Jira tickets are assigned to me and still in progress?",
    "Show me the last five commits on the phase-5 branch.",
    "Does our repo have a CONTRIBUTING.md?",
    "Who last modified chatbot/core/router.py?",
]

_DEEP = [
    "Implement Jira ticket FOO-101 end to end and open a pull request.",
    "Refactor the router module to support a new strategy tier and update all "
    "the tests that touch it.",
    "Build a small dashboard page showing our open Jira tickets and put up a PR.",
    "Migrate our config files to the new schema across the whole repo and open "
    "a PR for review.",
    "Audit the repo for hardcoded secrets, fix what you find, and raise a PR.",
    "Add end-to-end test coverage for the deep-agent path.",
    "Take ticket BAR-42, write the code, run it, and submit the change for "
    "review.",
    "Rework the conversation store to support pagination and update everything "
    "that reads from it.",
    "Port the whole CLI over to the new tracing API and update the docs to match.",
    "Investigate why the flagship journey is slow, implement a fix, and raise "
    "a PR.",
]

# The acknowledged react/deep fuzzy boundary: substantial-sounding but arguably
# a single errand, or small-sounding but arguably worth a plan. Labels here are
# a judgement call, so they are scored apart from the headline.
_SEAM = [
    Case("Fix the typo in the README and push it.", "react", seam=True),
    Case("Summarise what changed in the repo this week.", "react", seam=True),
    Case("Add a docstring to the router module.", "react", seam=True),
    Case(
        "Go through our open Jira tickets and tell me which ones are stale.",
        "react",
        seam=True,
    ),
    Case("Update the dependency versions in pyproject.toml.", "deep", seam=True),
    Case(
        "Clean up the dead code across the tools package.",
        "deep",
        seam=True,
    ),
]

CASES: list[Case] = (
    [Case(m, "fast") for m in _FAST]
    + [Case(m, "react") for m in _REACT]
    + [Case(m, "deep") for m in _DEEP]
    + _SEAM
)


@dataclass
class Score:
    correct: int = 0
    total: int = 0
    confusion: Counter[tuple[str, str]] = field(default_factory=Counter)

    def add(self, expected: str, actual: str) -> None:
        self.total += 1
        self.confusion[(expected, actual)] += 1
        if expected == actual:
            self.correct += 1

    @property
    def pct(self) -> float:
        return 100.0 * self.correct / self.total if self.total else 0.0


def _run(rubric: str, model_id: str, client: AnthropicLLMClient) -> tuple[Score, Score]:
    """Classify every case under one rubric variant. Returns (clear, seam)."""
    classifier = RouteClassifier(llm_client=client, model_id=model_id, rubric=rubric)
    clear, seam = Score(), Score()
    for case in CASES:
        result = classifier.classify(case.message)
        (seam if case.seam else clear).add(case.label, result.route)
    return clear, seam


def _report(name: str, clear: Score, seam: Score) -> None:
    print(f"\n{name}")
    print(f"  clear cases: {clear.correct}/{clear.total}  ({clear.pct:.1f}%)")
    print(f"  seam cases:  {seam.correct}/{seam.total}  ({seam.pct:.1f}%)")
    assert clear.confusion is not None
    misses = {k: v for k, v in clear.confusion.items() if k[0] != k[1]}
    if misses:
        print("  clear-case misses (expected -> actual):")
        for (expected, actual), count in sorted(misses.items()):
            print(f"    {expected:>5} -> {actual:<5}  x{count}")


def main() -> int:
    load_dotenv(ROOT / ".env")
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY is not set", file=sys.stderr)
        return 1

    model_id = ModelResolver.from_file(ROOT / "config" / "models.yaml").system_default
    client = AnthropicLLMClient(api_key=api_key)

    print(f"classifier model: {model_id}")
    print(
        f"cases: {len([c for c in CASES if not c.seam])} clear, "
        f"{len([c for c in CASES if c.seam])} seam"
    )

    baseline = _run(build_rubric({}), model_id, client)
    _report("WITHOUT strategy-shape grounding (Q1/Q2 only)", *baseline)

    grounded = _run(default_rubric(), model_id, client)
    _report("WITH strategy-shape grounding", *grounded)

    delta = grounded[0].pct - baseline[0].pct
    print(f"\nclear-case delta: {delta:+.1f} percentage points")
    print("Keep the grounding only if this is a real improvement.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
