"""DockerSandbox — runs model-generated code in an isolated container (PRD §9.2).

The sandbox is the deep agent's execution surface: it takes a shell command (and
optionally a few files to drop alongside it), runs them in a disposable,
network-less Docker container, and reports back what happened. It implements the
:class:`~chatbot.tools.interface.ExecutionTool` protocol, so the react loop records
an ``ExecutionEvent`` for each run — never a ToolCall — keeping the "ran code but
changed nothing real" boundary machine-checkable in the trace.

Two design rules carry the audit weight:

* **Outcome classification (PRD §8.2).** A run that *happened* is a step SUCCESS
  even when the command exited non-zero (``completed_with_failures`` — e.g. a test
  suite that found bugs). Only a run that *could not happen* — the sandbox died
  (``call_raised``), it timed out, or a malformed request never reached Docker —
  is a step FAILURE (``could_not_run``). A non-zero exit code is data, not a
  sandbox failure.
* **Zero blast radius (invariant 4).** Every event is ``access_mode="execute"``
  with ``network="none"``. The container always runs with ``--network none`` and
  no added capabilities; the TraceBuilder re-asserts both on record.

Generation of the code is a separate concern (the writer specialist's LLM output,
Decision K.1) — this module only *executes*.

Docker is reached through an injectable :class:`SandboxRunner` so the unit tests
run fully offline; :class:`DockerRunner` is the real implementation.
"""
from __future__ import annotations

import contextlib
import os
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Protocol
from uuid import uuid4

from chatbot.tools.interface import AccessMode
from chatbot.tracing.hashing import hash_text
from chatbot.tracing.schema import ExecutionEvent, ResourceLimits

# The premade POC image (PRD §9.2): fixed contents, no dynamic dependency
# resolution. Build it once from sandbox/Dockerfile before running the deep agent.
DEFAULT_SANDBOX_IMAGE = "ws1-sandbox:latest"

# Where the model's files are mounted and the command runs.
_WORKDIR = "/workspace"

# A conservative process cap — defence in depth against fork bombs, on top of the
# memory and CPU limits. Not configurable for the POC.
_PIDS_LIMIT = 256

# Upper bound on a single model-supplied file, so a runaway generation cannot
# exhaust the host temp directory before Docker is even invoked. The container's
# memory_mb limit protects the container, not the host.
_MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB per file (POC cap)

# Upper bound on captured stdout/stderr per stream. ``container.logs()`` pulls the
# daemon's whole log buffer into host memory in one allocation; the container's
# mem_limit does not bound it, so a command that streams gigabytes of output
# could OOM the host. Cap the tail we read and the bytes we decode.
_MAX_OUTPUT_BYTES = 256 * 1024  # 256 KB per stream
_LOG_TAIL_LINES = 2000

_NAME = "run_in_sandbox"
_TOOL_TYPE = "sandbox"

_DEFAULT_LIMITS = ResourceLimits(
    cpu="1", memory_mb=512, timeout_ms=30_000, network="none"
)


@dataclass(frozen=True)
class SandboxResult:
    """What one container run produced — the raw facts, before trace shaping.

    ``exit_code`` is ``None`` when the run did not produce one (e.g. it timed
    out). ``timed_out`` is the explicit signal for that case so the caller need
    not infer it from a missing exit code.
    """

    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool


class SandboxRunner(Protocol):
    """The Docker-touching seam, injected so units run without a daemon.

    The sandbox prepares ``workdir`` (writes the model's files there) and hands it
    off; the runner mounts it at :data:`_WORKDIR`, runs ``command``, and returns
    the raw result. A runner raises only when the sandbox itself could not run
    (no daemon, image unavailable) — a non-zero exit is a normal result.
    """

    def run(
        self, *, image: str, command: str, workdir: Path, limits: ResourceLimits
    ) -> SandboxResult: ...


def _safe_target(workdir: Path, filename: str) -> Path | None:
    """Resolve ``filename`` under ``workdir``, or ``None`` if it would escape.

    Filenames are model-controlled, so this is the containment guard (mirrors
    ``skills.store_interface.user_skill_dir``): reject empty names, absolute
    paths, and any ``..`` traversal that resolves outside the workdir. Without it
    a generated ``files`` map could write onto the host.
    """
    # Reject empty names and any control character (notably a null byte, which
    # makes Path.resolve() raise rather than return a path — a model error must
    # stay a correctable {"error": ...}, never an uncaught exception).
    if not filename or any(ch < "\x20" for ch in filename):
        return None
    try:
        workdir_resolved = workdir.resolve()
        candidate = (workdir / filename).resolve()
    except (ValueError, OSError):
        # Defensive: a pathological name (embedded null, over-long path) can make
        # resolve() raise. Treat any such name as unsafe rather than letting it
        # escape as an exception — the control-char guard above already covers
        # the common case, this catches the rest.
        return None
    if candidate == workdir_resolved or not candidate.is_relative_to(workdir_resolved):
        return None
    return candidate


class DockerSandbox:
    """An :class:`ExecutionTool` that runs a command in a disposable container."""

    def __init__(
        self,
        *,
        image: str = DEFAULT_SANDBOX_IMAGE,
        runner: SandboxRunner | None = None,
        limits: ResourceLimits | None = None,
    ) -> None:
        resolved_limits = limits or _DEFAULT_LIMITS
        # Invariant 4 is non-negotiable: a sandbox that could reach the network
        # is no longer zero-blast-radius. Fail fast on a misconfigured limit
        # rather than letting the TraceBuilder reject every event at record time.
        if resolved_limits.network.lower() != "none":
            raise ValueError(
                "sandbox network must be 'none' (got "
                f"{resolved_limits.network!r}) — TRACE_SCHEMA invariant 4"
            )
        self._image = image
        self._runner: SandboxRunner = runner or DockerRunner()
        self._limits = resolved_limits

    # --- tool identity ----------------------------------------------------

    @property
    def name(self) -> str:
        return _NAME

    @property
    def description(self) -> str:
        return (
            "Run a shell command in an isolated, network-less container. "
            "Optionally provide files (name -> contents) to write into the working "
            "directory first. Returns the exit code, stdout, and stderr. Use it to "
            "run or test generated code; it cannot reach the network or change any "
            "real system."
        )

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.EXECUTE

    @property
    def tool_type(self) -> str:
        return _TOOL_TYPE

    @property
    def source(self) -> str:
        return "sandbox"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Shell command to run in the sandbox.",
                },
                "files": {
                    "type": "object",
                    "description": (
                        "Optional files to write into the working directory before "
                        "running, mapping a relative filename to its text contents."
                    ),
                    "additionalProperties": {"type": "string"},
                },
            },
            "required": ["command"],
        }

    # --- execution --------------------------------------------------------

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run one command and return the raw facts as an observation dict.

        Validates at the boundary and returns a correctable ``{"error": ...}`` for
        a malformed request (which never reaches Docker) so the model can fix it.
        A genuine sandbox failure (no daemon, image missing) propagates from the
        runner — the loop turns that into ``call_raised=True`` so it is classified
        ``could_not_run`` rather than masked as a clean run. The observation
        carries everything :meth:`describe_execution` needs, so the two halves stay
        stateless across the loop's blob-storage step.
        """
        command = params.get("command")
        if not isinstance(command, str) or not command.strip():
            return {"error": "command is required and must be a non-empty string"}

        files = params.get("files", {})
        if not isinstance(files, dict):
            return {"error": "files must be an object mapping filename to content"}

        with TemporaryDirectory(prefix="ws1-sandbox-") as tmp:
            workdir = Path(tmp)
            error = _materialise_files(workdir, files)
            if error is not None:
                return {"error": error}

            sandbox_id = uuid4().hex[:12]
            result = self._runner.run(
                image=self._image,
                command=command,
                workdir=workdir,
                limits=self._limits,
            )
            return {
                "ran": True,
                "exit_code": result.exit_code,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "duration_ms": result.duration_ms,
                "timed_out": result.timed_out,
                "command": command,
                "sandbox_id": sandbox_id,
                "sandbox_image": self._image,
            }

    def describe_execution(
        self,
        *,
        params: dict[str, Any],
        result: dict[str, Any],
        at: str,
        ref: str,
        output_ref: str | None,
        invoked_by_agent: str,
        step_id: int | None,
        iteration: int,
        call_raised: bool,
    ) -> ExecutionEvent:
        """Shape one run into an ``ExecutionEvent`` (PRD §8.2 outcome rules)."""
        ran = bool(result.get("ran"))
        timed_out = bool(result.get("timed_out"))
        exit_code = result.get("exit_code")
        if not isinstance(exit_code, int):
            exit_code = None

        outcome = _classify_outcome(
            call_raised=call_raised,
            ran=ran,
            timed_out=timed_out,
            exit_code=exit_code,
        )

        stdout = result.get("stdout") or ""
        stderr = result.get("stderr") or ""
        duration_ms = result.get("duration_ms")
        if not isinstance(duration_ms, int):
            duration_ms = None

        command = result.get("command") or params.get("command") or "unknown"
        sandbox_id = result.get("sandbox_id") or "unknown"
        sandbox_image = result.get("sandbox_image") or self._image

        return ExecutionEvent(
            ref=ref,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            iteration=iteration,
            sandbox_id=str(sandbox_id),
            sandbox_image=str(sandbox_image),
            resource_limits=self._limits,
            command=str(command),
            exit_code=exit_code,
            outcome=outcome,
            stdout_hash=hash_text(stdout) if stdout else None,
            stderr_hash=hash_text(stderr) if stderr else None,
            output_ref=output_ref,
            duration_ms=duration_ms,
            access_mode=AccessMode.EXECUTE.value,
            at=at,
        )


def _materialise_files(workdir: Path, files: dict[str, Any]) -> str | None:
    """Write the model's files into ``workdir``; return an error string or None.

    Each filename is checked through :func:`_safe_target` before any write, so a
    traversal attempt fails the whole request before a single byte is written.
    """
    for filename, content in files.items():
        target = _safe_target(workdir, str(filename))
        if target is None:
            return f"unsafe filename: {filename!r}"
        if not isinstance(content, str):
            return f"file content must be a string: {filename!r}"
        if len(content.encode("utf-8")) > _MAX_FILE_BYTES:
            return f"file too large: {filename!r}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return None


def _classify_outcome(
    *, call_raised: bool, ran: bool, timed_out: bool, exit_code: int | None
) -> str:
    """Map run facts to a trace outcome (PRD §8.2).

    ``could_not_run`` (step FAILURE) only when the run did not happen: the sandbox
    raised, never ran (a malformed request), timed out, or produced no exit code.
    Everything that actually ran is a step SUCCESS — ``completed`` on exit 0,
    ``completed_with_failures`` on any non-zero exit.
    """
    if call_raised or not ran or timed_out or exit_code is None:
        return "could_not_run"
    if exit_code == 0:
        return "completed"
    return "completed_with_failures"


class DockerRunner:
    """Runs a command in a real Docker container via the docker-py SDK.

    Hardened by construction: ``--network none``, all capabilities dropped,
    ``no-new-privileges``, a memory/CPU/PID ceiling, and a per-run timeout. The
    workdir is bind-mounted read-write so the command can produce artefacts, but
    the container is removed afterwards (disposable copy, PRD §9.2). A daemon or
    image failure raises so the caller classifies the step ``could_not_run``; a
    timeout is reported as a normal result with ``timed_out=True``.

    POC scope note: writes to the container's own overlay filesystem (``/tmp``,
    ``/``) are not disk-quota-limited — a per-container quota needs daemon-level
    storage config (``storage_opt``) that is not portable. The container is
    removed promptly and the run is timeout-bounded, so the exposure window is
    short; a real deployment should run on a size-limited backing store.
    """

    def run(
        self, *, image: str, command: str, workdir: Path, limits: ResourceLimits
    ) -> SandboxResult:
        # Imported lazily so unit tests (which inject a fake runner) never need
        # the docker package or a running daemon.
        import docker
        from requests.exceptions import ConnectionError as ReqConnectionError
        from requests.exceptions import ReadTimeout

        client = docker.from_env()
        started = time.monotonic()
        container = client.containers.run(
            image=image,
            command=["sh", "-c", command],
            network_mode="none",
            mem_limit=f"{limits.memory_mb}m",
            nano_cpus=_nano_cpus(limits.cpu),
            pids_limit=_PIDS_LIMIT,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges"],
            # Run as the host user that owns the bind-mounted workdir: the
            # container process can read the prepared files and write artefacts,
            # and it runs unprivileged inside the container rather than as root.
            # This overrides the image's USER (the Dockerfile's `sandbox` uid is
            # the fallback for a plain `docker run` without --user).
            user=_host_user(),
            volumes={str(workdir.resolve()): {"bind": _WORKDIR, "mode": "rw"}},
            working_dir=_WORKDIR,
            detach=True,
        )
        timed_out = False
        exit_code: int | None = None
        try:
            try:
                status = container.wait(timeout=limits.timeout_ms / 1000)
                code = status.get("StatusCode")
                exit_code = int(code) if code is not None else None
            except (ReadTimeout, ReqConnectionError):
                timed_out = True
                # The container may have exited at the same instant the wait
                # timed out; killing an already-stopped container raises. Ignore
                # it — its logs are still captured below and it is removed in the
                # finally. A raise here would be misread as a sandbox failure.
                with contextlib.suppress(Exception):
                    container.kill()
            stdout = _capture_logs(container, stdout=True)
            stderr = _capture_logs(container, stdout=False)
        finally:
            container.remove(force=True)

        return SandboxResult(
            exit_code=None if timed_out else exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_ms=int((time.monotonic() - started) * 1000),
            timed_out=timed_out,
        )


def _capture_logs(container: Any, *, stdout: bool) -> str:
    """Read one stream's tail from a container, byte-capped, decoded loosely.

    Bounds both the line tail and the decoded byte count so a command streaming
    huge output cannot OOM the host (the container mem_limit does not bound the
    daemon's log buffer). Truncation is acceptable: the full output blob the loop
    stores is the observation, and a 256 KB tail is ample for an audit summary.
    """
    raw = container.logs(stdout=stdout, stderr=not stdout, tail=_LOG_TAIL_LINES)
    return bytes(raw[:_MAX_OUTPUT_BYTES]).decode("utf-8", "replace")


def _nano_cpus(cpu: str) -> int:
    """Convert a CPU limit string (e.g. ``"1"``, ``"0.5"``) to docker nano-CPUs."""
    return int(float(cpu) * 1_000_000_000)


def _host_user() -> str | None:
    """``"uid:gid"`` of the invoking host user, or ``None`` off POSIX.

    Matching the container's user to the bind-mount owner avoids permission
    errors on the prepared workdir without making it world-writable on the host.
    """
    if hasattr(os, "getuid"):
        return f"{os.getuid()}:{os.getgid()}"
    return None
