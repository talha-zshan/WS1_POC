"""Unit tests for the Docker sandbox (block 4c).

The sandbox runs model-generated code in an isolated, network-less container and
records an ``ExecutionEvent`` (never a ToolCall). These units inject a fake
runner so Docker is never touched; the real-Docker path lives in
``test_sandbox_integration.py`` behind the ``integration`` marker.

The behaviour under test that the reviewers care about (PRD §8.2):
  - a run that finished is a step SUCCESS even if the command exited non-zero
    (``completed_with_failures``);
  - only a run that could not happen — sandbox died (``call_raised``), timed
    out, or a malformed request that never reached the runner — is a step
    FAILURE (``could_not_run``).
And the trace invariant 4: every event is ``access_mode="execute"`` with
``network="none"`` (the TraceBuilder enforces this on record).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from chatbot.tools.interface import AccessMode, ExecutionTool
from chatbot.tools.sandbox import (
    DEFAULT_SANDBOX_IMAGE,
    DockerSandbox,
    SandboxResult,
)
from chatbot.tracing.hashing import hash_text
from tests.helpers import make_trace_builder


class _FakeRunner:
    """Captures what the sandbox asked Docker to run, returns a canned result.

    Reads the workdir the sandbox prepared so a test can assert the model's
    files were materialised before the container ran.
    """

    def __init__(self, result: SandboxResult | None = None) -> None:
        self.result = result or SandboxResult(
            exit_code=0, stdout="", stderr="", duration_ms=5, timed_out=False
        )
        self.calls: list[dict[str, Any]] = []

    def run(
        self, *, image: str, command: str, workdir: Path, limits: Any
    ) -> SandboxResult:
        files = {
            p.relative_to(workdir).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(workdir.rglob("*"))
            if p.is_file()
        }
        self.calls.append(
            {"image": image, "command": command, "files": files, "limits": limits}
        )
        return self.result


class _RaisingRunner:
    """A runner whose Docker call dies — stands in for a missing daemon."""

    def run(self, *, image: str, command: str, workdir: Path, limits: Any) -> Any:
        raise RuntimeError("docker daemon is not reachable")


def _describe(
    sandbox: DockerSandbox,
    observation: dict[str, Any],
    *,
    params: dict[str, Any] | None = None,
    call_raised: bool = False,
) -> Any:
    return sandbox.describe_execution(
        params=params or {"command": "echo hi"},
        result=observation,
        at="2026-06-30T00:00:00Z",
        ref="exec-1",
        output_ref="blob-1",
        invoked_by_agent="writer",
        step_id=3,
        iteration=2,
        call_raised=call_raised,
    )


# --- tool identity -------------------------------------------------------


def test_sandbox_is_an_execution_tool() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    # ExecutionTool inherits Tool, so this also confirms Tool conformance.
    assert isinstance(sandbox, ExecutionTool)
    assert sandbox.access_mode is AccessMode.EXECUTE
    assert sandbox.tool_type == "sandbox"
    assert isinstance(sandbox.name, str) and sandbox.name


def test_input_schema_requires_command() -> None:
    schema = DockerSandbox(runner=_FakeRunner()).input_schema
    assert schema["type"] == "object"
    assert "command" in schema["properties"]
    assert schema["required"] == ["command"]
    # files is optional and maps names to string contents
    assert schema["properties"]["files"]["additionalProperties"]["type"] == "string"


def test_rejects_a_non_none_network_limit_at_construction() -> None:
    from chatbot.tracing.schema import ResourceLimits

    bad = ResourceLimits(cpu="1", memory_mb=512, timeout_ms=1000, network="bridge")
    with pytest.raises(ValueError, match="network"):
        DockerSandbox(runner=_FakeRunner(), limits=bad)


# --- call(): validation at the boundary ----------------------------------


def test_call_rejects_an_empty_command_without_running() -> None:
    runner = _FakeRunner()
    observation = DockerSandbox(runner=runner).call({"command": "  "})
    assert "error" in observation
    assert runner.calls == []  # never reached the runner


def test_call_rejects_an_unsafe_filename_without_running() -> None:
    runner = _FakeRunner()
    sandbox = DockerSandbox(runner=runner)
    for bad in ("../escape.py", "/etc/passwd", "a/../../b"):
        observation = sandbox.call({"command": "echo hi", "files": {bad: "x"}})
        assert "error" in observation, bad
    assert runner.calls == []


def test_call_rejects_non_string_file_content() -> None:
    runner = _FakeRunner()
    observation = DockerSandbox(runner=runner).call(
        {"command": "echo hi", "files": {"main.py": 123}}
    )
    assert "error" in observation
    assert runner.calls == []


def test_call_rejects_non_dict_files_without_running() -> None:
    runner = _FakeRunner()
    observation = DockerSandbox(runner=runner).call(
        {"command": "echo hi", "files": ["not", "a", "dict"]}
    )
    assert "error" in observation
    assert runner.calls == []


def test_call_rejects_a_null_byte_filename_as_a_correctable_error() -> None:
    # A null byte makes Path.resolve() raise; the guard must turn it into a
    # returned error, not let it propagate as a sandbox failure.
    runner = _FakeRunner()
    observation = DockerSandbox(runner=runner).call(
        {"command": "echo hi", "files": {"bad\x00.py": "x"}}
    )
    assert "error" in observation
    assert runner.calls == []


def test_call_rejects_an_oversized_file_without_running() -> None:
    runner = _FakeRunner()
    huge = "a" * (10 * 1024 * 1024 + 1)
    observation = DockerSandbox(runner=runner).call(
        {"command": "echo hi", "files": {"big.txt": huge}}
    )
    assert "error" in observation
    assert runner.calls == []


# --- call(): the run path -------------------------------------------------


def test_call_returns_run_facts_for_describe_execution() -> None:
    runner = _FakeRunner(
        SandboxResult(
            exit_code=0, stdout="ok\n", stderr="", duration_ms=12, timed_out=False
        )
    )
    observation = DockerSandbox(runner=runner).call({"command": "echo ok"})
    assert observation["exit_code"] == 0
    assert observation["stdout"] == "ok\n"
    assert observation["command"] == "echo ok"
    assert observation["ran"] is True
    # a per-run id and the image are carried so describe_execution is stateless
    assert isinstance(observation["sandbox_id"], str) and observation["sandbox_id"]
    assert observation["sandbox_image"] == DEFAULT_SANDBOX_IMAGE


def test_call_materialises_files_into_the_workdir_before_running() -> None:
    runner = _FakeRunner()
    DockerSandbox(runner=runner).call(
        {"command": "python main.py", "files": {"main.py": "print(1)"}}
    )
    assert runner.calls[0]["files"] == {"main.py": "print(1)"}


def test_call_passes_the_configured_image_and_command_to_the_runner() -> None:
    runner = _FakeRunner()
    DockerSandbox(image="custom:latest", runner=runner).call({"command": "ls -la"})
    assert runner.calls[0]["image"] == "custom:latest"
    assert runner.calls[0]["command"] == "ls -la"


def test_call_lets_a_dead_sandbox_raise_so_the_loop_marks_call_raised() -> None:
    # The loop wraps call() and sets call_raised=True when it raises; the sandbox
    # must not swallow a runner failure into a normal-looking observation.
    sandbox = DockerSandbox(runner=_RaisingRunner())
    try:
        sandbox.call({"command": "echo hi"})
    except RuntimeError:
        pass
    else:  # pragma: no cover
        raise AssertionError("a dead runner must propagate out of call()")


# --- describe_execution(): outcome classification (PRD §8.2) --------------


def test_exit_zero_is_completed() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {"ran": True, "exit_code": 0, "stdout": "", "stderr": "", "timed_out": False}
    assert _describe(sandbox, obs).outcome == "completed"


def test_non_zero_exit_is_completed_with_failures_not_a_step_failure() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {
        "ran": True,
        "exit_code": 1,
        "stdout": "",
        "stderr": "boom",
        "timed_out": False,
    }
    assert _describe(sandbox, obs).outcome == "completed_with_failures"


def test_timeout_is_could_not_run() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {
        "ran": True,
        "exit_code": None,
        "stdout": "",
        "stderr": "",
        "timed_out": True,
    }
    assert _describe(sandbox, obs).outcome == "could_not_run"


def test_call_raised_is_could_not_run() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    assert _describe(sandbox, {"error": "boom"}, call_raised=True).outcome == (
        "could_not_run"
    )


def test_validation_error_observation_is_could_not_run() -> None:
    # A malformed request returns {"error": ...} from call() (not raised), so
    # call_raised is False but the run never happened.
    sandbox = DockerSandbox(runner=_FakeRunner())
    assert _describe(sandbox, {"error": "bad command"}).outcome == "could_not_run"


# --- describe_execution(): trace fields -----------------------------------


def test_event_carries_invariant_4_fields_and_records_cleanly() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {"ran": True, "exit_code": 0, "stdout": "", "stderr": "", "timed_out": False}
    event = _describe(sandbox, obs)
    assert event.access_mode == "execute"
    assert event.resource_limits.network == "none"
    # the TraceBuilder enforces invariant 4 on record — this must not raise
    make_trace_builder().record_execution_event(event)


def test_event_hashes_stdout_and_stderr_and_passes_loop_owned_fields() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {
        "ran": True,
        "exit_code": 1,
        "stdout": "hello\n",
        "stderr": "oops\n",
        "timed_out": False,
        "command": "python main.py",
        "sandbox_id": "abc123",
        "sandbox_image": DEFAULT_SANDBOX_IMAGE,
    }
    event = _describe(sandbox, obs)
    assert event.stdout_hash == hash_text("hello\n")
    assert event.stderr_hash == hash_text("oops\n")
    assert event.command == "python main.py"
    assert event.sandbox_id == "abc123"
    assert event.ref == "exec-1"
    assert event.output_ref == "blob-1"
    assert event.invoked_by_agent == "writer"
    assert event.step_id == 3
    assert event.iteration == 2


def test_capture_logs_caps_output_bytes() -> None:
    # A command that streams huge output must not be read into host memory
    # unbounded — the tail is byte-capped before decoding.
    from chatbot.tools.sandbox import _MAX_OUTPUT_BYTES, _capture_logs

    class _FakeContainer:
        def logs(self, *, stdout: bool, stderr: bool, tail: int) -> bytes:
            return b"x" * (_MAX_OUTPUT_BYTES * 4)

    captured = _capture_logs(_FakeContainer(), stdout=True)
    assert len(captured.encode("utf-8")) <= _MAX_OUTPUT_BYTES


def test_empty_output_hashes_are_none() -> None:
    sandbox = DockerSandbox(runner=_FakeRunner())
    obs = {"ran": True, "exit_code": 0, "stdout": "", "stderr": "", "timed_out": False}
    event = _describe(sandbox, obs)
    assert event.stdout_hash is None
    assert event.stderr_hash is None
