"""Shared test doubles and factories for the WS1 suite.

Keeps the real Anthropic SDK out of unit/e2e tests: a ``FakeLLMClient`` returns
a deterministic ``LLMResult`` so the fast path runs offline. The real client is
exercised by the manual demo / a key-gated integration test, not here.
"""
from __future__ import annotations

import json
from collections import deque
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from chatbot.core.classifier import ROUTER_SYSTEM_PREFIX, RouteClassifier
from chatbot.core.registries import ToolRegistry
from chatbot.core.router import Router
from chatbot.models.client import LLMClient, LLMResult, LLMToolResult
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.skills.registry import SkillRegistry
from chatbot.strategies.deep_agent.plan_store import PlanStore
from chatbot.strategies.deep_agent.planning import (
    PLANNING_SYSTEM_PREFIX,
    REVISE_SYSTEM_PREFIX,
)
from chatbot.strategies.deep_agent.strategy import DeepAgentStrategy
from chatbot.strategies.fast.strategy import FastStrategy
from chatbot.strategies.react.strategy import ReactStrategy
from chatbot.tools.interface import Tool
from chatbot.tools.jira_stub import JiraSearchIssuesStub
from chatbot.tracing.schema import Principal
from chatbot.tracing.trace import TraceBuilder

CANNED_ANSWER = "5 meters is 500 centimeters."
# What the fake returns to the deep-agent lead's planning call when no explicit
# text is scripted: a minimal valid one-step plan, so a wired pipeline's deep
# path proposes/executes offline exactly like fast/react do.
DEFAULT_PLAN_JSON = json.dumps(
    {
        "summary": "Research the request and report the findings",
        "steps": [
            {
                "id": 1,
                "agent": "researcher",
                "task": "Gather the facts needed to answer the request",
                "required": True,
                "depends_on": [],
            }
        ],
    }
)
# What the fake returns to a plan-REVISION call (D15) when no text is scripted: a
# DIFFERENT valid plan (a second writer step), so a test can prove that a
# "suggest changes" turn actually revised the plan (new summary + extra step)
# rather than re-proposing the original.
REVISED_PLAN_JSON = json.dumps(
    {
        "summary": "Research the request, then write up the findings",
        "steps": [
            {
                "id": 1,
                "agent": "researcher",
                "task": "Gather the facts needed to answer the request",
                "required": True,
                "depends_on": [],
            },
            {
                "id": 2,
                "agent": "writer",
                "task": "Write up the findings for the user",
                "required": True,
                "depends_on": [1],
            },
        ],
    }
)
# Model ids sourced from config (never hardcoded) so a models.yaml change can't
# silently turn a stale-constant mismatch into a misleading cost-recording bug.
HAIKU_MODEL_ID = ModelResolver.from_file().system_default  # router classifier
REACT_MODEL_ID = ModelResolver.from_file().resolve("react").model_id


class FakeLLMClient:
    """Deterministic LLM client. Records the last call for assertions."""

    def __init__(
        self,
        text: str | None = None,
        *,
        input_tokens: int = 12,
        output_tokens: int = 8,
        stop_reason: str = "end_turn",
        model_override: str | None = None,
        tool_turns: Sequence[LLMToolResult] | None = None,
        route: str = "fast",
        route_confidence: float = 0.95,
    ) -> None:
        # When text is given explicitly, complete() always returns it (the
        # classifier's own unit tests feed crafted JSON this way). When it is not
        # given, a classifier-rubric call returns the configured `route` as JSON
        # so the same fake doubles as the router classifier in a wired pipeline.
        self._text_was_set = text is not None
        self._text = text if text is not None else CANNED_ANSWER
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self._stop_reason = stop_reason
        # When complete() is called with the classifier rubric, return this route
        # as JSON instead of the canned text — so the same fake doubles for both
        # the strategy call and the routing call in a wired pipeline.
        self._route = route
        self._route_confidence = route_confidence
        # When set, simulate the API echoing a different id than requested
        # (e.g. a dated variant), to prove cost is priced by the resolver id.
        self._model_override = model_override
        # A scripted sequence of tool-enabled turns: each complete_with_tools
        # call pops the next. None -> a single answer with no tools. Once scripted
        # and drained, a further call raises (an over-calling loop must not pass
        # silently — that is exactly the react step-cap bug we want to catch).
        self._tool_turns: deque[LLMToolResult] | None = (
            deque(tool_turns) if tool_turns is not None else None
        )
        self.calls: list[dict[str, Any]] = []
        self.tool_calls: list[dict[str, Any]] = []

    def complete(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> LLMResult:
        self.calls.append(
            {"model": model, "messages": list(messages), "system": system}
        )
        text = self._text
        is_rubric = system is not None and system.startswith(ROUTER_SYSTEM_PREFIX)
        if is_rubric and not self._text_was_set:
            text = json.dumps(
                {
                    "route": self._route,
                    "confidence": self._route_confidence,
                    "reason": "fake-route",
                }
            )
        # A deep-agent planning call (recognised by its system prefix, like the
        # rubric above) gets a valid one-step plan unless text was scripted.
        is_planning = system is not None and system.startswith(
            PLANNING_SYSTEM_PREFIX
        )
        if is_planning and not self._text_was_set:
            text = DEFAULT_PLAN_JSON
        # A plan-revision call (D15) returns a DIFFERENT plan so tests can tell a
        # real revision from a re-proposal. Discuss calls have no special prefix
        # handling — they fall through to the canned answer, like synthesis.
        is_revising = system is not None and system.startswith(
            REVISE_SYSTEM_PREFIX
        )
        if is_revising and not self._text_was_set:
            text = REVISED_PLAN_JSON
        return LLMResult(
            text=text,
            model=self._model_override or model,
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
            stop_reason=self._stop_reason,
            latency_ms=1,
        )

    def complete_with_tools(
        self,
        *,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> LLMToolResult:
        self.tool_calls.append(
            {
                "model": model,
                "messages": list(messages),
                "tools": list(tools),
                "system": system,
            }
        )
        if self._tool_turns is not None:
            if not self._tool_turns:
                raise RuntimeError(
                    "FakeLLMClient: scripted tool_turns exhausted — "
                    "unexpected complete_with_tools call"
                )
            return self._tool_turns.popleft()
        return LLMToolResult(
            text=self._text,
            tool_uses=(),
            model=self._model_override or model,
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
            stop_reason=self._stop_reason,
            latency_ms=1,
        )


def build_skill_registry() -> SkillRegistry:
    """A registry over the shipped dev-controlled skill fragments.

    Uses ``with_defaults`` (the real strategy + org skill directories) with no
    user store, so the user tier is always empty — exactly what a factory test
    needs to compose the three tiers without wiring per-user files.
    """
    return SkillRegistry.with_defaults()


def build_fast_strategy(llm_client: LLMClient | None = None) -> FastStrategy:
    """A FastStrategy wired to a fake client + the real config-driven deps."""
    return FastStrategy(
        llm_client=llm_client or FakeLLMClient(),
        model_resolver=ModelResolver.from_file(),
        pricing=Pricing.from_file(),
        skill_registry=build_skill_registry(),
    )


def build_tool_registry() -> ToolRegistry:
    """A tool registry holding the POC's external tools (the Jira stub)."""
    registry = ToolRegistry()
    registry.register(JiraSearchIssuesStub())
    return registry


def build_react_strategy(
    llm_client: LLMClient | None = None,
    *,
    tool_registry: ToolRegistry | None = None,
    step_limit: int = 10,
) -> ReactStrategy:
    """A ReactStrategy wired to a fake client + real config-driven deps."""
    return ReactStrategy(
        llm_client=llm_client or FakeLLMClient(),
        model_resolver=ModelResolver.from_file(),
        pricing=Pricing.from_file(),
        skill_registry=build_skill_registry(),
        tool_registry=tool_registry or build_tool_registry(),
        step_limit=step_limit,
    )


def build_deep_agent_strategy(
    plans_dir: Path,
    llm_client: LLMClient | None = None,
    *,
    specialist_step_limit: int = 10,
    execution_tools: Sequence[Tool] = (),
) -> DeepAgentStrategy:
    """The real deep-agent lead wired to fakes + config-driven deps (block 4e).

    The default ``FakeLLMClient`` answers the planning call with
    ``DEFAULT_PLAN_JSON`` and everything else with canned text, so a wired
    pipeline's deep path runs fully offline.
    """
    tools = ToolRegistry()
    tools.register(JiraSearchIssuesStub())
    return DeepAgentStrategy(
        plan_store=PlanStore(plans_dir),
        llm_client=llm_client or FakeLLMClient(),
        model_resolver=ModelResolver.from_file(),
        pricing=Pricing.from_file(),
        skill_registry=build_skill_registry(),
        tool_registry=tools,
        execution_tools=execution_tools,
        specialist_step_limit=specialist_step_limit,
    )


def build_router(
    *,
    route: str = "fast",
    confidence: float = 0.95,
    low_confidence_threshold: float = 0.6,
) -> Router:
    """A Router whose classifier returns a fixed route (default fast), offline."""
    client = FakeLLMClient(route=route, route_confidence=confidence)
    return Router(
        classifier=RouteClassifier(llm_client=client, model_id=HAIKU_MODEL_ID),
        classifier_model_id=HAIKU_MODEL_ID,
        low_confidence_threshold=low_confidence_threshold,
    )


def make_principal() -> Principal:
    return Principal(
        user_id="u-1",
        org_id="org-1",
        team_id="team-1",
        roles=("analyst",),
        session_id="sess-1",
    )


def make_trace_builder(
    *, conversation_id: str = "c-1", input_text: str = "hi"
) -> TraceBuilder:
    """A standalone builder for unit-testing strategies in isolation."""
    return TraceBuilder.start(
        conversation_id=conversation_id,
        turn_number=1,
        input_text=input_text,
        principal=make_principal(),
    )


class FakeMcpClient:
    """Client-level double for the GitHub MCP tools (satisfies McpToolClient).

    Now that ``McpClient`` wraps the official ``mcp`` SDK, the tools only need the
    narrow ``call_tool(name, args) -> dict`` surface — so tests inject this fake
    (recording each call and returning a canned result) instead of scripting a
    JSON-RPC transport.
    """

    server_version: str | None = "9.9.9"

    def __init__(self, tool_result: dict[str, Any] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._tool_result = (
            tool_result
            if tool_result is not None
            else {"content": [], "isError": False}
        )

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((name, dict(arguments)))
        return self._tool_result
