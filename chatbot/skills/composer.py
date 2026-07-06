"""Skill composer — assembles the system prompt in a fixed tier order (PRD §11).

The three tiers compose in one deterministic order: **strategy → org → user**.
Bodies are concatenated with a blank-line separator and hashed, so the exact
instruction set the model received is reproducible from the trace's
``resolved_system_prompt_hash``.

Name-collision rule: a higher tier wins. If two fragments share a name, the one
from the earlier tier (strategy beats org beats user) is kept; the loser is
dropped from both the composed prompt and its tier's ``SkillRef`` list, and the
drop is recorded in ``conflicts_detected``. This keeps the audit honest — the
trace shows exactly what survived and what was suppressed.
"""
from __future__ import annotations

from chatbot.skills.fragment import SkillFragment
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import SkillRef, SkillsResolved

_TIER_ORDER = ("strategy", "org", "user")
_SEPARATOR = "\n\n"


def compose(
    strategy_skills: tuple[SkillFragment, ...],
    org_skills: tuple[SkillFragment, ...],
    user_skills: tuple[SkillFragment, ...],
) -> tuple[str, SkillsResolved]:
    """Compose the three tiers into ``(system_prompt, SkillsResolved)``."""
    tiers = {
        "strategy": strategy_skills,
        "org": org_skills,
        "user": user_skills,
    }

    kept: dict[str, list[SkillFragment]] = {tier: [] for tier in _TIER_ORDER}
    claimed_by: dict[str, str] = {}
    conflicts: list[str] = []

    for tier in _TIER_ORDER:
        for fragment in tiers[tier]:
            winner = claimed_by.get(fragment.name)
            if winner is not None:
                conflicts.append(
                    f"{tier}:{fragment.name} dropped "
                    f"(collides with {winner}:{fragment.name})"
                )
                continue
            claimed_by[fragment.name] = tier
            kept[tier].append(fragment)

    ordered = [fragment for tier in _TIER_ORDER for fragment in kept[tier]]
    composed = _SEPARATOR.join(fragment.body for fragment in ordered)
    composition_order = tuple(
        f"{tier}:{fragment.name}" for tier in _TIER_ORDER for fragment in kept[tier]
    )

    resolved = SkillsResolved(
        strategy_skills=_refs(kept["strategy"]),
        org_skills=_refs(kept["org"]),
        user_skills=_refs(kept["user"]),
        composition_order=composition_order,
        resolved_system_prompt_hash=hash_text(composed),
        conflicts_detected=tuple(conflicts),
    )
    return composed, resolved


def _refs(fragments: list[SkillFragment]) -> tuple[SkillRef, ...]:
    return tuple(SkillRef(name=f.name, version=f.version) for f in fragments)
