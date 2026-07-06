"""End-to-end acceptance test for the Phase 1 spine.

A message flows through the whole pipeline and one complete, well-formed trace
comes out. This is the confidence-building check that the architecture works
before any real intelligence is added. Asserts the WS1 boundary invariant:
``actions_taken`` is always empty.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.pipeline import Pipeline
from chatbot.core.state import ConversationState
from chatbot.tracing.schema import Principal
from tests.helpers import CANNED_ANSWER

MakePipeline = Callable[..., tuple[Pipeline, Path]]


def test_spine_answers_a_simple_message_and_emits_a_complete_trace(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    # Arrange
    pipeline, root = make_pipeline()

    # Act — a deliberately trivial message; the spine just proves the path
    result = pipeline.process(
        conversation_id="conv-spine",
        message="how many cm in 5 meters",
        principal=principal,
    )

    # Assert — response came back through the fast strategy (fake LLM, offline)
    assert result.response == CANNED_ANSWER

    # A trace was written
    trace_path = root / "traces" / f"{result.trace_id}.json"
    assert trace_path.exists()
    trace = json.loads(trace_path.read_text())

    # It is complete and correct end to end
    assert trace["conversation_id"] == "conv-spine"
    assert trace["turn_number"] == 1
    assert trace["request"]["input_text"] == "how many cm in 5 meters"
    assert trace["routing"]["decision"] == "fast"
    assert trace["validation"][0]["result"] == "pass"
    assert trace["outcome"]["status"] == "success"
    assert trace["integrity"]["trace_hash"].startswith("sha256:")

    # Phase 2 fast path: one LLM call and a real cost were recorded
    assert len(trace["llm_calls"]) == 1
    assert trace["llm_calls"][0]["model_source"] == "strategy:fast"
    assert trace["cost"]["estimated_cost_usd"] > 0
    assert trace["cost"]["pricing_table_version"]
    # Phase 3: the Haiku classifier cost is accumulated alongside the fast
    # strategy's Sonnet cost — two model breakdowns in the one trace (F4/D6).
    assert len(trace["cost"]["model_breakdown"]) == 2

    # Milestone 2b: the three-tier skills_resolved block is populated and the
    # llm_call's system_prompt_hash matches the resolved system prompt hash.
    skills = trace["skills_resolved"]
    assert skills is not None
    resolved_names = [r["name"] for r in skills["strategy_skills"]] + [
        r["name"] for r in skills["org_skills"]
    ]
    assert "direct-answer" in resolved_names
    assert "communication-standard" in resolved_names
    assert (
        trace["llm_calls"][0]["system_prompt_hash"]
        == skills["resolved_system_prompt_hash"]
    )
    # the route checkpoint ran and passed (no attachment)
    assert any(
        v["stage"] == "route" and v["result"] == "pass" for v in trace["validation"]
    )

    # The WS1 boundary invariant: nothing was written to any real system
    assert trace["actions_taken"] == []

    # The blob holding the full response was persisted
    final_ref = trace["outcome"]["final_output_ref"]
    assert (root / "traces" / final_ref).exists()

    # Conversation was persisted and is back to IDLE for the next turn
    conversation = ConversationStore(root / "conversations").get("conv-spine")
    assert conversation is not None
    assert conversation.state is ConversationState.IDLE
    assert len(conversation.history) == 2


def test_spine_writes_a_trace_even_when_input_is_rejected(
    make_pipeline: MakePipeline, principal: Principal
) -> None:
    pipeline, root = make_pipeline()

    result = pipeline.process(
        conversation_id="conv-bad", message="", principal=principal
    )

    trace = json.loads((root / "traces" / f"{result.trace_id}.json").read_text())
    assert trace["outcome"]["status"] == "failure"
    assert trace["actions_taken"] == []
