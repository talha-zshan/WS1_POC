"""Unit tests for the skill composer (chatbot.skills.composer)."""
from __future__ import annotations

from chatbot.skills.composer import compose
from chatbot.skills.fragment import SkillFragment
from chatbot.tracing.hashing import hash_text


def _frag(name: str, body: str, version: str = "1.0.0") -> SkillFragment:
    return SkillFragment(name=name, version=version, body=body)


def test_composes_bodies_in_fixed_strategy_org_user_order() -> None:
    strategy = (_frag("s", "STRATEGY"),)
    org = (_frag("o", "ORG"),)
    user = (_frag("u", "USER"),)

    composed, _ = compose(strategy, org, user)

    assert composed == "STRATEGY\n\nORG\n\nUSER"


def test_populates_refs_and_composition_order_per_tier() -> None:
    _, resolved = compose(
        (_frag("s", "S", version="2.0.0"),),
        (_frag("o", "O"),),
        (_frag("u", "U"),),
    )

    assert [r.name for r in resolved.strategy_skills] == ["s"]
    assert resolved.strategy_skills[0].version == "2.0.0"
    assert [r.name for r in resolved.org_skills] == ["o"]
    assert [r.name for r in resolved.user_skills] == ["u"]
    assert resolved.composition_order == ("strategy:s", "org:o", "user:u")


def test_resolved_hash_matches_hash_of_composed_prompt() -> None:
    composed, resolved = compose(
        (_frag("s", "S"),), (_frag("o", "O"),), ()
    )
    assert resolved.resolved_system_prompt_hash == hash_text(composed)


def test_no_conflicts_when_names_are_distinct() -> None:
    _, resolved = compose(
        (_frag("a", "A"),), (_frag("b", "B"),), (_frag("c", "C"),)
    )
    assert resolved.conflicts_detected == ()


def test_strategy_wins_when_a_user_skill_collides_by_name() -> None:
    # A user skill shares a name with a strategy skill: the strategy fragment
    # stays, the user one is dropped from the prompt and from user_skills refs,
    # and one conflict is recorded (PRD §11).
    strategy = (_frag("shared", "STRATEGY BODY"),)
    user = (_frag("shared", "USER BODY"),)

    composed, resolved = compose(strategy, (), user)

    assert composed == "STRATEGY BODY"
    assert [r.name for r in resolved.strategy_skills] == ["shared"]
    assert resolved.user_skills == ()
    assert len(resolved.conflicts_detected) == 1
    assert "shared" in resolved.conflicts_detected[0]


def test_intra_tier_collision_keeps_first_and_records_conflict() -> None:
    # Two fragments with the same name in one tier: the first wins, the second
    # is dropped from the prompt and refs, and the drop is recorded.
    org = (_frag("dup", "FIRST"), _frag("dup", "SECOND"))

    composed, resolved = compose((), org, ())

    assert composed == "FIRST"
    assert [r.name for r in resolved.org_skills] == ["dup"]
    assert len(resolved.conflicts_detected) == 1


def test_empty_tiers_compose_to_empty_prompt_and_no_refs() -> None:
    composed, resolved = compose((), (), ())
    assert composed == ""
    assert resolved.composition_order == ()
    assert resolved.strategy_skills == ()
    assert resolved.org_skills == ()
    assert resolved.user_skills == ()
    assert resolved.resolved_system_prompt_hash == hash_text("")
