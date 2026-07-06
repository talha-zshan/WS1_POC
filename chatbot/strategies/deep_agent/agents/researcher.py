"""The researcher specialist — read tools, self-serves (block 4d, PRD §7).

Decision P4-A: the researcher pulls its own data through READ tools (GitHub,
Jira, skills) instead of the lead pre-fetching everything for it. Its scope is
enforced structurally by :func:`~.base.require_read_only` — handing it a write
or execution tool is a construction-time error, not a prompt-time hope.
"""
from __future__ import annotations

from collections.abc import Sequence

from chatbot.strategies.deep_agent.agents.base import Specialist, require_read_only
from chatbot.tools.interface import Tool

_NAME = "researcher"
_DEFAULT_STEP_LIMIT = 10

_SYSTEM_PROMPT = """\
You are the researcher on a multi-agent team. The lead has delegated one \
research task to you.

Your job is to gather the facts the task asks for, using the read tools you \
have been given, and report them back to the lead:
- Fetch what you need yourself; do not ask the lead for data.
- Report only what you actually found. If a source was unavailable or a \
lookup failed, say so explicitly rather than filling the gap with a guess.
- For every substantive fact, say where it came from (which repository, \
file, issue, or ticket).
- Be concise and structured: the lead consumes your report programmatically \
as the input to later plan steps.

You cannot change anything — you have no write or execution access — and you \
should not propose plans; that is the lead's job. Finish with a clear, final \
report of your findings.
"""


def build_researcher(
    *,
    tools: Sequence[Tool],
    step_limit: int = _DEFAULT_STEP_LIMIT,
) -> Specialist:
    """A researcher over the given READ tools (rejects anything else)."""
    return Specialist(
        name=_NAME,
        system_prompt=_SYSTEM_PROMPT,
        tools=require_read_only(_NAME, tools),
        step_limit=step_limit,
    )
