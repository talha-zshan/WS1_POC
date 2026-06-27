"""SkillTool — on-demand user-skill access for react / deep agents (D10).

Fast injects user skills always-on. react and deep instead pull them on demand
through this tool, so "which user skills were used, and when" is recorded for
free in the trace's ``tool_calls`` block. The tool is READ-only and bound to one
``user_id``: user skills are user-scoped (decision E) and read fresh from the
shared registry on every call.

Called with no ``name`` it lists the user's skills (name, version, a one-line
preview); called with a ``name`` it returns that skill's full body. This two-step
shape lets the agent discover what is available, then read only what it needs.
"""
from __future__ import annotations

from typing import Any

from chatbot.skills.registry import SkillRegistry
from chatbot.tools.interface import AccessMode

_NAME = "user_skills"
_PREVIEW_MAX_CHARS = 120


def _preview(body: str) -> str:
    """The first non-empty line of a skill body, truncated for a catalog hint."""
    first_line = next(
        (line.strip() for line in body.splitlines() if line.strip()), ""
    )
    if len(first_line) <= _PREVIEW_MAX_CHARS:
        return first_line
    return first_line[:_PREVIEW_MAX_CHARS] + "..."


class SkillTool:
    def __init__(self, *, registry: SkillRegistry, user_id: str) -> None:
        self._registry = registry
        self._user_id = user_id

    @property
    def name(self) -> str:
        return _NAME

    @property
    def description(self) -> str:
        return (
            "Access the current user's personal skills. Call with no arguments "
            "to list the available skills (name, version, preview); call again "
            "with a skill 'name' to read that skill's full instructions. Use a "
            "skill when its instructions are relevant to the user's request."
        )

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.READ

    @property
    def tool_type(self) -> str:
        return "builtin"

    @property
    def source(self) -> str:
        return "user_skills"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": (
                        "Exact name of a skill to read in full. Omit to list "
                        "the available skills first."
                    ),
                }
            },
            "required": [],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        # Tools sit at the model-to-code boundary: validate the model's argument.
        name = params.get("name")
        if name is not None and not isinstance(name, str):
            return {"error": f"name must be a string, got {type(name).__name__}"}

        fragments = self._registry.user_skills(self._user_id)
        if not name:
            return {
                "skills": [
                    {
                        "name": f.name,
                        "version": f.version,
                        "preview": _preview(f.body),
                    }
                    for f in fragments
                ]
            }
        # single pass: return the match, or collect names for the not-found error
        available: list[str] = []
        for fragment in fragments:
            if fragment.name == name:
                return {
                    "name": fragment.name,
                    "version": fragment.version,
                    "body": fragment.body,
                }
            available.append(fragment.name)
        return {"error": f"no user skill named {name!r}", "available": available}
