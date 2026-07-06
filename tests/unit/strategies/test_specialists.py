"""Unit tests for the deep agent's tool-capable specialists (block 4d).

A specialist (Decision P4-A) is a scoped ReAct loop over the shared
``react/loop.py`` machinery — NOT a single-shot pure-reasoning call. The base
runner resolves the specialist's model through the agent-override level of
``models.yaml`` (P4-C: specialists run claude-sonnet-4-6), runs the loop, and
records an ``AgentInvocation`` built from the loop's returned refs — so the
delegation trail is correct by construction, never hand-assembled by the lead.

Scoping is structural: the researcher and reviewer builders refuse any tool
that is not READ-access (a specialist can never smuggle a write or an
execution past the lead), and the writer refuses any tool that is not
EXECUTE-access — it may run its own code in the sandbox to verify and debug
it (the K.1 revision), but its FINAL reply is still the deliverable, parsed
by ``extract_files``.
"""
from __future__ import annotations

import pytest

from chatbot.models.client import LLMToolResult, ToolUseBlock
from chatbot.models.pricing import Pricing
from chatbot.models.resolver import ModelResolver
from chatbot.strategies.deep_agent.agents.base import (
    Specialist,
    SpecialistResult,
    run_specialist,
)
from chatbot.strategies.deep_agent.agents.researcher import build_researcher
from chatbot.strategies.deep_agent.agents.reviewer import build_reviewer
from chatbot.strategies.deep_agent.agents.writer import build_writer, extract_files
from chatbot.tools.interface import AccessMode
from chatbot.tracing.trace import TraceBuilder
from tests.helpers import FakeLLMClient, make_trace_builder

_EXPECTED_RESEARCHER = ModelResolver.from_file().resolve("deep_agent", "researcher")


def _turn(
    *,
    text: str = "",
    tool_uses: tuple[ToolUseBlock, ...] = (),
    stop_reason: str = "end_turn",
) -> LLMToolResult:
    return LLMToolResult(
        text=text,
        tool_uses=tool_uses,
        model=_EXPECTED_RESEARCHER.model_id,
        input_tokens=10,
        output_tokens=5,
        stop_reason=stop_reason,
        latency_ms=1,
    )


class _ReadTool:
    """A minimal READ tool for scoping and loop tests."""

    name = "lookup"
    description = "looks something up"
    tool_type = "builtin"
    source = "test"
    access_mode = AccessMode.READ
    input_schema = {"type": "object", "properties": {}, "required": []}

    def call(self, params: dict[str, object]) -> dict[str, object]:
        return {"answer": "42"}


class _WriteTool(_ReadTool):
    name = "create_issue"
    access_mode = AccessMode.WRITE


class _ExecuteTool(_ReadTool):
    name = "run_code"
    access_mode = AccessMode.EXECUTE


def _specialist(**overrides: object) -> Specialist:
    defaults: dict[str, object] = {
        "name": "researcher",
        "system_prompt": "you research things",
        "tools": (_ReadTool(),),
        "step_limit": 10,
    }
    defaults.update(overrides)
    return Specialist(**defaults)  # type: ignore[arg-type]


def _run(
    specialist: Specialist,
    client: FakeLLMClient,
    builder: TraceBuilder,
    *,
    task: str = "find the answer",
    purpose: str = "step_execution",
    step_id: int | None = None,
) -> SpecialistResult:
    return run_specialist(
        specialist,
        task=task,
        purpose=purpose,
        llm=client,
        resolver=ModelResolver.from_file(),
        pricing=Pricing.from_file(),
        builder=builder,
        step_id=step_id,
    )


# --- base: run_specialist --------------------------------------------------


def test_run_specialist_returns_text_and_records_an_agent_invocation() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="the answer is 42")])
    builder = make_trace_builder()

    result = _run(_specialist(), client, builder, purpose="step_execution")

    assert result.text == "the answer is 42"
    assert result.outcome == "completed"
    trace = builder.finalise()
    invocations = trace.execution.agent_invocations
    assert len(invocations) == 1
    inv = invocations[0]
    assert inv.agent == "researcher"
    assert inv.purpose == "step_execution"
    assert inv.outcome == "success"  # "completed" maps to the schema's wording
    assert inv.started_at is not None
    assert inv.ended_at is not None
    assert inv.llm_call_refs == tuple(c.ref for c in trace.llm_calls)
    assert result.invocation == inv


def test_run_specialist_resolves_the_model_via_the_agent_override() -> None:
    # P4-C: specialists run the per-agent model from models.yaml
    # (agents: researcher -> sonnet), not the deep_agent strategy default (opus).
    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    builder = make_trace_builder()

    _run(_specialist(), client, builder)

    assert client.tool_calls[0]["model"] == _EXPECTED_RESEARCHER.model_id
    trace = builder.finalise()
    assert trace.llm_calls[0].model_source == _EXPECTED_RESEARCHER.source
    assert trace.llm_calls[0].model_source == "agent:deep_agent.researcher"


def test_run_specialist_sends_the_specialists_system_prompt() -> None:
    client = FakeLLMClient(tool_turns=[_turn(text="done")])
    builder = make_trace_builder()

    _run(_specialist(system_prompt="you research things"), client, builder)

    assert client.tool_calls[0]["system"] == "you research things"


def test_run_specialist_threads_step_id_and_collects_tool_refs() -> None:
    client = FakeLLMClient(
        tool_turns=[
            _turn(
                stop_reason="tool_use",
                tool_uses=(ToolUseBlock(id="tu-1", name="lookup", input={}),),
            ),
            _turn(text="done"),
        ]
    )
    builder = make_trace_builder()

    result = _run(_specialist(), client, builder, step_id=3)

    trace = builder.finalise()
    assert trace.tool_calls[0].step_id == 3
    inv = trace.execution.agent_invocations[0]
    assert inv.step_id == 3
    assert inv.tool_call_refs == (trace.tool_calls[0].ref,)
    assert result.invocation.tool_call_refs == inv.tool_call_refs


def test_run_specialist_invocation_cross_refs_validate_clean() -> None:
    client = FakeLLMClient(
        tool_turns=[
            _turn(
                stop_reason="tool_use",
                tool_uses=(ToolUseBlock(id="tu-1", name="lookup", input={}),),
            ),
            _turn(text="done"),
        ]
    )
    builder = make_trace_builder()

    _run(_specialist(), client, builder)

    assert builder.validate_cross_refs() == ()


def test_two_specialists_share_one_trace_without_ref_collisions() -> None:
    builder = make_trace_builder()
    for _ in range(2):
        client = FakeLLMClient(
            tool_turns=[
                _turn(
                    stop_reason="tool_use",
                    tool_uses=(ToolUseBlock(id="tu-1", name="lookup", input={}),),
                ),
                _turn(text="done"),
            ]
        )
        _run(_specialist(), client, builder)

    trace = builder.finalise()
    invocations = trace.execution.agent_invocations
    assert len(invocations) == 2
    first, second = invocations
    # builder-owned refs: the two invocations can never claim the same records
    assert set(first.tool_call_refs).isdisjoint(second.tool_call_refs)
    assert set(first.llm_call_refs).isdisjoint(second.llm_call_refs)
    assert builder.validate_cross_refs() == ()


def test_run_specialist_maps_a_non_completed_outcome_honestly() -> None:
    # the loop hits its step cap: the invocation must say so, not "success".
    client = FakeLLMClient(
        tool_turns=[
            _turn(
                stop_reason="tool_use",
                tool_uses=(ToolUseBlock(id="tu-1", name="lookup", input={}),),
            ),
        ]
    )
    builder = make_trace_builder()

    result = _run(_specialist(step_limit=1), client, builder)

    assert result.outcome == "step_limit"
    trace = builder.finalise()
    assert trace.execution.agent_invocations[0].outcome == "step_limit"


def test_run_specialist_records_an_error_invocation_when_the_llm_raises() -> None:
    # An LLM/client failure propagates (the pipeline's trace-on-failure handler
    # owns it), but the invocation itself must still land in the trace so the
    # delegation trail shows the specialist was launched and died.
    client = FakeLLMClient(tool_turns=[])  # first call raises RuntimeError
    builder = make_trace_builder()

    with pytest.raises(RuntimeError):
        _run(_specialist(), client, builder)

    trace = builder.finalise()
    invocations = trace.execution.agent_invocations
    assert len(invocations) == 1
    assert invocations[0].outcome == "error"
    assert invocations[0].ended_at is not None
    assert invocations[0].llm_call_refs == ()


# --- researcher --------------------------------------------------------------


def test_build_researcher_returns_a_read_scoped_specialist() -> None:
    tool = _ReadTool()
    specialist = build_researcher(tools=[tool])
    assert specialist.name == "researcher"
    assert specialist.tools == (tool,)
    assert specialist.system_prompt  # non-empty, hand-written prompt


def test_build_researcher_rejects_a_non_read_tool() -> None:
    with pytest.raises(ValueError, match="researcher.*create_issue"):
        build_researcher(tools=[_ReadTool(), _WriteTool()])
    with pytest.raises(ValueError, match="researcher.*run_code"):
        build_researcher(tools=[_ExecuteTool()])


# --- writer ------------------------------------------------------------------


def test_build_writer_defaults_to_no_tools_with_a_real_loop() -> None:
    # K.1 revision: the writer is a real loop (write -> run -> fix), no longer
    # single-shot; its FINAL reply is still the deliverable (extract_files).
    specialist = build_writer()
    assert specialist.name == "writer"
    assert specialist.tools == ()
    assert specialist.step_limit > 1
    assert "file=" in specialist.system_prompt  # instructs the output format
    assert "sandbox" in specialist.system_prompt  # instructs self-verification


def test_build_writer_is_execute_scoped() -> None:
    # The writer may hold ONLY execute tools: the sandbox lets it verify and
    # debug its own code, but a read or write tool in its set is a wiring bug.
    tool = _ExecuteTool()
    assert build_writer(tools=[tool]).tools == (tool,)
    with pytest.raises(ValueError, match="writer.*lookup"):
        build_writer(tools=[_ReadTool()])
    with pytest.raises(ValueError, match="writer.*create_issue"):
        build_writer(tools=[_WriteTool()])


def test_extract_files_parses_file_fenced_blocks() -> None:
    text = (
        "Here are the files:\n"
        "```python file=src/app.py\n"
        "print('hi')\n"
        "```\n"
        "and the page:\n"
        "```html file=index.html\n"
        "<h1>hi</h1>\n"
        "```\n"
    )
    files = extract_files(text)
    assert files == {
        "src/app.py": "print('hi')\n",
        "index.html": "<h1>hi</h1>\n",
    }


def test_extract_files_ignores_plain_fences_and_handles_no_files() -> None:
    text = "Some prose.\n```python\nx = 1\n```\nno file blocks here."
    assert extract_files(text) == {}
    assert extract_files("") == {}


def test_extract_files_last_block_wins_for_a_repeated_path() -> None:
    text = (
        "```python file=app.py\n"
        "old = True\n"
        "```\n"
        "Correction:\n"
        "```python file=app.py\n"
        "new = True\n"
        "```\n"
    )
    assert extract_files(text) == {"app.py": "new = True\n"}


# --- reviewer ------------------------------------------------------------------


def test_reviewer_prompt_pins_the_rubric_to_the_task() -> None:
    # A live flagship run failed on an INVENTED requirement: the reviewer
    # 404-checked the repo for a file a LATER plan step would publish and
    # blocked on its absence. The rubric is the task's stated criteria, and
    # not-yet-published is never a finding.
    prompt = build_reviewer().system_prompt
    assert "Do not add requirements" in prompt
    assert "not yet" in prompt  # mid-plan work is unpublished by design


def test_build_reviewer_is_read_scoped_and_defaults_to_no_tools() -> None:
    specialist = build_reviewer()
    assert specialist.name == "reviewer"
    assert specialist.tools == ()
    assert specialist.system_prompt

    tool = _ReadTool()
    assert build_reviewer(tools=[tool]).tools == (tool,)
    with pytest.raises(ValueError, match="reviewer.*create_issue"):
        build_reviewer(tools=[_WriteTool()])
