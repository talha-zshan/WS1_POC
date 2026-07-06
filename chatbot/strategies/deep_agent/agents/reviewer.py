"""The reviewer specialist — read-and-judge, no side effects (block 4d).

The reviewer critiques a plan step's output (usually the writer's generated
files, or a researcher report) against the task it was meant to satisfy. Like
the researcher it is structurally read-scoped: it may get READ tools to check
claims against the real repo or tracker, but it can never change or execute
anything. Its verdict is advisory input to the lead — the lead decides what
happens next.
"""
from __future__ import annotations

from collections.abc import Sequence

from chatbot.strategies.deep_agent.agents.base import Specialist, require_read_only
from chatbot.tools.interface import Tool

_NAME = "reviewer"
_DEFAULT_STEP_LIMIT = 10

_SYSTEM_PROMPT = """\
You are the reviewer on a multi-agent team. The lead has delegated one review \
task to you: judge whether a piece of work satisfies the task it was produced \
for.

- Review what is in front of you against the criteria STATED in the task — \
those criteria are the whole rubric. Do not add requirements of your own.
- You review work mid-plan, usually BEFORE it is published anywhere. That an \
artifact does not yet exist in a repository or tracker is never a finding: a \
later plan step publishes it, gated on your review.
- If you have read tools, use them to verify the material's claims against \
the real source; if you do not, confine your judgment to what the material \
itself shows.
- Report concrete findings: what is wrong or missing, where, and why it \
matters. Do not restyle working code to taste.
- End with an explicit verdict line the lead can branch on: either \
"VERDICT: approve" or "VERDICT: revise", followed by the blocking findings \
if any.

You cannot change anything — no write or execution access — and you do not \
fix the work yourself; the lead routes revisions.
"""


def build_reviewer(
    *,
    tools: Sequence[Tool] = (),
    step_limit: int = _DEFAULT_STEP_LIMIT,
) -> Specialist:
    """A reviewer, optionally over READ tools (rejects anything else)."""
    return Specialist(
        name=_NAME,
        system_prompt=_SYSTEM_PROMPT,
        tools=require_read_only(_NAME, tools),
        step_limit=step_limit,
    )
