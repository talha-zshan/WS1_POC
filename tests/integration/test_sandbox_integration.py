"""Real-Docker integration tests for the sandbox (block 4c).

Marked ``integration`` and skipped when Docker is unavailable, so the default
unit run stays offline. These exercise the one part the units mock out:
:class:`~chatbot.tools.sandbox.DockerRunner` against a live daemon. They use
``python:3.12-slim`` (pulled on first run) rather than the premade
``ws1-sandbox`` image so the suite needs no prior build step.
"""
from __future__ import annotations

import pytest

from chatbot.tools.sandbox import DockerSandbox
from chatbot.tracing.schema import ResourceLimits

pytestmark = pytest.mark.integration

_IMAGE = "python:3.12-slim"


def _docker_available() -> bool:
    try:
        import docker
    except ImportError:
        return False
    try:
        # Short timeout: this runs at pytest collection time, so a slow or
        # absent daemon must not stall the whole suite on the SDK's 60s default.
        return bool(docker.from_env(timeout=3).ping())
    except Exception:
        return False


requires_docker = pytest.mark.skipif(
    not _docker_available(), reason="Docker daemon not available"
)


@requires_docker
def test_real_run_captures_stdout_and_exit_zero() -> None:
    sandbox = DockerSandbox(image=_IMAGE)
    obs = sandbox.call({"command": 'python -c "print(40 + 2)"'})
    assert obs["ran"] is True
    assert obs["exit_code"] == 0
    assert "42" in obs["stdout"]
    event = sandbox.describe_execution(
        params={"command": "x"},
        result=obs,
        at="2026-06-30T00:00:00Z",
        ref="exec-1",
        output_ref="blob-1",
        invoked_by_agent="writer",
        step_id=1,
        iteration=1,
        call_raised=False,
    )
    assert event.outcome == "completed"
    assert event.access_mode == "execute"
    assert event.resource_limits.network == "none"


@requires_docker
def test_real_run_materialises_and_executes_a_file() -> None:
    sandbox = DockerSandbox(image=_IMAGE)
    obs = sandbox.call(
        {
            "command": "python main.py",
            "files": {"main.py": "print('from-file')"},
        }
    )
    assert obs["exit_code"] == 0
    assert "from-file" in obs["stdout"]


@requires_docker
def test_real_run_has_no_network() -> None:
    # With --network none the connection cannot be made, so the process exits
    # non-zero — a step SUCCESS that reported failures, proving isolation.
    sandbox = DockerSandbox(image=_IMAGE)
    obs = sandbox.call(
        {
            "command": (
                'python -c "import urllib.request; '
                "urllib.request.urlopen('http://example.com', timeout=5)\""
            )
        }
    )
    assert obs["exit_code"] != 0
    assert obs["stderr"]


@requires_docker
def test_real_run_times_out() -> None:
    sandbox = DockerSandbox(
        image=_IMAGE,
        limits=ResourceLimits(
            cpu="1", memory_mb=256, timeout_ms=2000, network="none"
        ),
    )
    obs = sandbox.call({"command": "sleep 30"})
    assert obs["timed_out"] is True
    assert obs["exit_code"] is None
    event = sandbox.describe_execution(
        params={"command": "sleep 30"},
        result=obs,
        at="2026-06-30T00:00:00Z",
        ref="exec-1",
        output_ref=None,
        invoked_by_agent="writer",
        step_id=1,
        iteration=1,
        call_raised=False,
    )
    assert event.outcome == "could_not_run"
