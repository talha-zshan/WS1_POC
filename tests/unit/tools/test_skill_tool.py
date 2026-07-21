"""Unit tests for SkillTool — the on-demand user-skill tool (D10).

react/deep pull user skills on demand via this READ tool, backed by the shared
registry's ``user_skills(user_id)`` accessor. Called with no name it lists the
user's skills; called with a name it returns that skill's full body.
"""
from __future__ import annotations

from chatbot.skills.fragment import SkillFragment
from chatbot.skills.registry import SkillRegistry
from chatbot.tools.interface import AccessMode
from chatbot.tools.skill_tool import SkillTool


class _FakeStore:
    """A SkillStore returning its current fragments for any user_id.

    ``fragments`` is mutable so a test can change it between calls and prove the
    tool re-reads the store rather than caching.
    """

    def __init__(self, fragments: tuple[SkillFragment, ...]) -> None:
        self.fragments = fragments

    def get_user_skills(self, user_id: str) -> tuple[SkillFragment, ...]:
        return self.fragments


def _registry(*fragments: SkillFragment) -> SkillRegistry:
    return SkillRegistry.with_defaults(store=_FakeStore(fragments))


def _tool(*fragments: SkillFragment, user_id: str = "u-1") -> SkillTool:
    return SkillTool(registry=_registry(*fragments), user_id=user_id)


def test_skill_tool_is_a_read_tool() -> None:
    tool = _tool()
    assert tool.name == "user_skills"
    assert tool.access_mode is AccessMode.READ
    assert isinstance(tool.description, str) and tool.description


def test_input_schema_makes_name_optional() -> None:
    tool = _tool()
    schema = tool.input_schema
    assert schema["type"] == "object"
    assert "name" in schema["properties"]
    assert schema["required"] == []


def test_call_without_a_name_lists_skills_with_descriptions() -> None:
    tool = _tool(
        SkillFragment(
            name="brevity",
            version="1",
            body="Be concise.\nMore detail.",
            description="Keep answers short.",
        ),
        SkillFragment(
            name="tone",
            version="2",
            body="Friendly tone.",
            description="Use a warm, friendly tone.",
        ),
    )
    result = tool.call({})
    assert result == {
        "skills": [
            {
                "name": "brevity",
                "version": "1",
                "description": "Keep answers short.",
            },
            {
                "name": "tone",
                "version": "2",
                "description": "Use a warm, friendly tone.",
            },
        ]
    }


def test_call_with_an_empty_name_also_lists() -> None:
    tool = _tool(SkillFragment(name="brevity", version="1", body="Be concise."))
    assert "skills" in tool.call({"name": ""})


def test_call_with_a_name_returns_the_full_body() -> None:
    tool = _tool(
        SkillFragment(name="brevity", version="1", body="Be concise.\nAlways."),
    )
    assert tool.call({"name": "brevity"}) == {
        "name": "brevity",
        "version": "1",
        "body": "Be concise.\nAlways.",
    }


def test_call_with_an_unknown_name_returns_an_error_and_available_names() -> None:
    tool = _tool(SkillFragment(name="brevity", version="1", body="Be concise."))
    result = tool.call({"name": "missing"})
    assert "error" in result
    assert result["available"] == ["brevity"]


def test_call_with_no_skills_returns_an_empty_list() -> None:
    tool = _tool()  # store returns no fragments
    assert tool.call({}) == {"skills": []}


def test_call_reads_user_skills_fresh_each_time() -> None:
    # user skills are read fresh from the registry on every call (decision E):
    # a change to the store between calls must be reflected without re-creating
    # the tool.
    store = _FakeStore(())
    tool = SkillTool(registry=SkillRegistry.with_defaults(store=store), user_id="u-1")
    assert tool.call({}) == {"skills": []}

    store.fragments = (
        SkillFragment(
            name="brevity",
            version="1",
            body="Be concise.",
            description="Short answers.",
        ),
    )
    assert tool.call({}) == {
        "skills": [
            {"name": "brevity", "version": "1", "description": "Short answers."}
        ]
    }


def test_call_rejects_a_non_string_name() -> None:
    tool = _tool(SkillFragment(name="brevity", version="1", body="Be concise."))
    result = tool.call({"name": 7})
    assert "error" in result
    assert "string" in result["error"]


def test_a_skill_without_a_description_shows_a_placeholder() -> None:
    # a legacy fragment with no description -> a neutral placeholder, never a
    # scrape of the body's first line (D13).
    tool = _tool(SkillFragment(name="legacy", version="1", body="Some body text."))
    listed = tool.call({})["skills"][0]
    assert listed["description"] == "(no description)"
