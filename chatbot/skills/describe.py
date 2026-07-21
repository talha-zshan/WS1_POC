"""Agent-written skill descriptions (D13) — the authoring-time backfill.

When a user authors a skill without a description, the write path calls this to
generate a short discovery blurb from the body, so the store is standardized with
a trustworthy, agent-quality index rather than a scraped first line. One cheap LLM
call; the result is capped and stored in the fragment's frontmatter.

This runs on the authoring path (OUTSIDE the request pipeline / trace), like the
rest of skill ingestion — an accepted POC residual: the call is not itself traced.
"""
from __future__ import annotations

from chatbot.models.client import LLMClient
from chatbot.skills.fragment import _MAX_DESCRIPTION_CHARS

_SYSTEM = (
    "You write a single concise sentence describing what a user 'skill' "
    "(a reusable instruction fragment) is for and when an assistant should use "
    "it. Output ONLY that sentence — no preamble, no quotes — and keep it under "
    f"{_MAX_DESCRIPTION_CHARS} characters."
)


def generate_description(
    llm: LLMClient, *, model_id: str, name: str, body: str
) -> str:
    """Generate a <=200-char discovery blurb for a skill from its body.

    Returns the trimmed, capped sentence. Any content is collapsed to one line so
    it is a safe single-line frontmatter value.
    """
    result = llm.complete(
        model=model_id,
        system=_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": f"Skill name: {name}\n\nSkill body:\n{body}",
            }
        ],
        max_tokens=120,
    )
    single_line = " ".join(result.text.split())
    return single_line[:_MAX_DESCRIPTION_CHARS]
