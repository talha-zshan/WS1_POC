"""React strategy — reason + tools, driven by the ReAct loop (PRD §4.3).

Unlike fast (one pure-reasoning call), react can call tools. Its system prompt is
the always-on tiers only — strategy + org (``resolve_always_on``); the user's
skills are NOT injected. Instead react gets a skill tool and pulls user skills on
demand (D10), so each use is recorded as a tool call. The external tools it may
call (e.g. the Jira stub) come from an injected tool registry.

The loop and its hard step cap live in ``loop.py``; this strategy just resolves
the model, composes the prompt, assembles the tools, and hands off.
"""
from __future__ import annotations

import logging
from typing import Any

from chatbot.core.registries import ToolRegistry
from chatbot.models.client import LLMClient
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.skills.registry import SkillRegistry
from chatbot.strategies.base import StrategyContext, StrategyResult
from chatbot.strategies.react.loop import run_react_loop
from chatbot.tools.interface import Tool
from chatbot.tools.skill_tool import SkillTool

logger = logging.getLogger(__name__)

_AGENT = "react"
_DEFAULT_STEP_LIMIT = 10


def _attachment_messages(
    attachments: tuple[dict[str, Any], ...],
) -> list[dict[str, str]]:
    """Fold text attachments into their own conversation messages.

    A text attachment's content becomes a user message so it reaches the model
    and is recorded in the llm_call input (audit-honest — no system-prompt-hash
    drift). A non-text / empty attachment degrades to a note rather than failing
    the whole request.
    """
    messages: list[dict[str, str]] = []
    for attachment in attachments:
        name = str(attachment.get("name", "attachment"))
        text = attachment.get("text")
        if isinstance(text, str) and text:
            messages.append(
                {"role": "user", "content": f"Attached file {name}:\n\n{text}"}
            )
        else:
            messages.append(
                {"role": "user", "content": f"[attachment {name}: no readable text]"}
            )
    return messages


class ReactStrategy:
    def __init__(
        self,
        *,
        llm_client: LLMClient,
        model_resolver: ModelResolver,
        pricing: Pricing,
        skill_registry: SkillRegistry,
        tool_registry: ToolRegistry,
        step_limit: int = _DEFAULT_STEP_LIMIT,
    ) -> None:
        self._llm = llm_client
        self._resolver = model_resolver
        self._pricing = pricing
        self._skills = skill_registry
        self._tools = tool_registry
        self._step_limit = step_limit

    @property
    def name(self) -> str:
        return _AGENT

    def execute(self, context: StrategyContext) -> StrategyResult:
        model = self._resolver.resolve(self.name)
        system_prompt, skills_resolved = self._skills.resolve_always_on(self.name)
        context.trace.set_skills_resolved(skills_resolved)

        # Attachments route here (§12.1); text content is folded into the
        # conversation so the model can actually use the file.
        messages = list(context.conversation_history)
        messages.extend(_attachment_messages(context.attachments))

        # react has no plan, so step_id stays None; it does not assemble
        # AgentInvocations, so it ignores the refs the loop returns and keeps
        # only the final text.
        loop_result = run_react_loop(
            llm=self._llm,
            model_id=model.model_id,
            model_source=model.source,
            pricing=self._pricing,
            system_prompt=system_prompt or None,
            system_prompt_hash=skills_resolved.resolved_system_prompt_hash,
            messages=messages,
            tools=self._assemble_tools(context.user_id),
            builder=context.trace,
            agent=_AGENT,
            step_limit=self._step_limit,
            on_progress=context.on_progress,
        )
        # A non-"completed" outcome (step cap, capacity, incomplete) is invisible
        # to the user beyond the canned message; surface it for operators.
        if loop_result.outcome != "completed":
            logger.warning(
                "react loop ended with outcome=%s for conversation %s",
                loop_result.outcome,
                context.conversation_id,
            )
        return StrategyResult(response=loop_result.text)

    def _assemble_tools(self, user_id: str) -> list[Tool]:
        """The skill tool (request-scoped to this user) plus the external tools."""
        tools: list[Tool] = [SkillTool(registry=self._skills, user_id=user_id)]
        tools.extend(
            tool
            for name in self._tools.list_names()
            if (tool := self._tools.get(name)) is not None
        )
        return tools
