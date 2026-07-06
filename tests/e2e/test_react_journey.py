"""End-to-end acceptance test for the Phase 3 react journey.

A tool-needing message flows through the WHOLE pipeline — the Haiku router
classifies it to react, the react strategy runs a real ReAct turn (ask for a
tool, observe, answer), and one complete trace comes out the other side. This is
the Phase 3 counterpart to the Phase 1 spine test: it proves the router +
react + tool loop + tracing all fit together, offline, on a fake LLM.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.pipeline import Pipeline
from chatbot.core.state import ConversationState
from chatbot.models.client import LLMToolResult, ToolUseBlock
from chatbot.tracing.schema import Principal
from tests.helpers import (
    HAIKU_MODEL_ID,
    REACT_MODEL_ID,
    FakeLLMClient,
    build_react_strategy,
)

MakePipeline = Callable[..., tuple[Pipeline, Path]]


def _turn(
    *,
    text: str = "",
    tool_uses: tuple[ToolUseBlock, ...] = (),
    stop_reason: str = "end_turn",
) -> LLMToolResult:
    return LLMToolResult(
        text=text,
        tool_uses=tool_uses,
        model=REACT_MODEL_ID,
        input_tokens=10,
        output_tokens=5,
        stop_reason=stop_reason,
        latency_ms=1,
    )


def test_react_journey_classifies_runs_a_tool_and_emits_one_trace(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # Arrange — a react strategy whose LLM asks for the Jira tool, then answers.
    react_client = FakeLLMClient(
        tool_turns=[
            _turn(
                tool_uses=(
                    ToolUseBlock(
                        id="t1",
                        name="jira_search_issues",
                        input={"jql": "key=FOO-101"},
                    ),
                ),
                stop_reason="tool_use",
            ),
            _turn(text="FOO-101 is open: login page returns 500."),
        ]
    )
    # the router classifier (a separate fake inside build_router) returns react.
    pipeline, root = make_pipeline(
        strategy=build_react_strategy(react_client), route="react"
    )

    # Act
    result = pipeline.process(
        conversation_id="conv-react",
        message="what is the status of FOO-101?",
        principal=principal,
    )

    # Assert — the answer came back through the tool loop
    assert "FOO-101" in result.response

    trace = json.loads(
        (root / "traces" / f"{result.trace_id}.json").read_text()
    )

    # routed to react by the classifier (not a deterministic override), and the
    # cheap Haiku model did the classifying (Decision J cheapness guarantee)
    assert trace["routing"]["decision"] == "react"
    assert trace["routing"]["method"] == "classifier"
    assert trace["routing"]["classifier_model"] == HAIKU_MODEL_ID
    assert trace["outcome"]["status"] == "success"

    # two LLM calls (ask for the tool, then answer) both attributed to react
    assert len(trace["llm_calls"]) == 2
    assert all(c["model_source"] == "strategy:react" for c in trace["llm_calls"])

    # the always-on skill tiers (react's own + org) were resolved and recorded;
    # user skills are NOT injected always-on for react — they are pulled on
    # demand via the skill tool (D10), so that tier stays empty here.
    skills = trace["skills_resolved"]
    assert skills is not None
    assert any(r["name"] == "react-loop" for r in skills["strategy_skills"])
    assert any(r["name"] == "communication-standard" for r in skills["org_skills"])
    assert skills["user_skills"] == []

    # the Jira tool fired, recorded as a read, and as an external data access
    assert [c["tool"] for c in trace["tool_calls"]] == ["jira_search_issues"]
    assert trace["tool_calls"][0]["access_mode"] == "read"
    assert [a["system"] for a in trace["external_data_access"]] == ["jira"]
    assert trace["external_data_access"][0]["access_mode"] == "read"

    # cost spans both the classifier (Haiku) and the react strategy model
    models = {b["model"] for b in trace["cost"]["model_breakdown"]}
    assert models == {HAIKU_MODEL_ID, REACT_MODEL_ID}

    # the WS1 boundary invariant: nothing was written to any real system
    assert trace["actions_taken"] == []
    assert trace["integrity"]["trace_hash"].startswith("sha256:")

    # the conversation is persisted and back to IDLE for the next turn
    conversation = ConversationStore(root / "conversations").get("conv-react")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    assert len(conversation.history) == 2
