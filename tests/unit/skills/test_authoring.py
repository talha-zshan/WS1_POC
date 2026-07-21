"""Unit tests for the skill authoring path (D13): content ingest, parse, describe.

Covers the write-path additions that back the web skill-authoring UI: parsing a
fragment from an in-memory string, ingesting content without a file, and the
agent-written description generator (over a fake LLM — offline).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from chatbot.skills.describe import generate_description
from chatbot.skills.fragment import parse_fragment
from chatbot.skills.ingest import add_user_skill_content
from chatbot.skills.store_interface import LocalSkillStore
from tests.helpers import FakeLLMClient

_MD = (
    '---\nname: brevity\nversion: "1"\ndescription: "Keep answers short."\n'
    "---\nBe concise.\n"
)


def test_parse_fragment_reads_description() -> None:
    fragment = parse_fragment(_MD, source="<test>")
    assert fragment.name == "brevity"
    assert fragment.description == "Keep answers short."
    assert fragment.body == "Be concise."


def test_parse_fragment_defaults_description_to_empty() -> None:
    fragment = parse_fragment('---\nname: x\nversion: "1"\n---\nbody\n', source="<t>")
    assert fragment.description == ""


def test_parse_fragment_caps_description_at_200_chars() -> None:
    long = "d" * 500
    fragment = parse_fragment(
        f'---\nname: x\nversion: "1"\ndescription: "{long}"\n---\nb\n', source="<t>"
    )
    assert len(fragment.description) == 200


def test_add_user_skill_content_round_trips(tmp_path: Path) -> None:
    add_user_skill_content(content=_MD, user_id="u-1", store_root=tmp_path)
    skills = LocalSkillStore(tmp_path).get_user_skills("u-1")
    assert [s.name for s in skills] == ["brevity"]
    assert skills[0].description == "Keep answers short."


def test_add_user_skill_content_rejects_a_bad_name(tmp_path: Path) -> None:
    bad = '---\nname: "../escape"\nversion: "1"\n---\nb\n'
    with pytest.raises(ValueError):
        add_user_skill_content(content=bad, user_id="u-1", store_root=tmp_path)


def test_generate_description_collapses_whitespace_to_one_line() -> None:
    llm = FakeLLMClient(text="  A concise\n  description of the skill.  ")
    out = generate_description(llm, model_id="m", name="x", body="do stuff")
    assert out == "A concise description of the skill."


def test_generate_description_caps_at_200_chars() -> None:
    llm = FakeLLMClient(text="d" * 500)
    out = generate_description(llm, model_id="m", name="x", body="b")
    assert len(out) == 200
