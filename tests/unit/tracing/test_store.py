"""Unit tests for the TraceStore (write-once trace + blob persistence)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from chatbot.tracing.schema import Principal
from chatbot.tracing.store import TraceStore
from chatbot.tracing.trace import TraceBuilder


def _principal() -> Principal:
    return Principal(
        user_id="u-1",
        org_id="org-1",
        team_id="team-1",
        roles=("analyst",),
        session_id="sess-1",
    )


def _trace_with_blob(trace_id: str = "trace-1") -> tuple[object, dict[str, object]]:
    builder = TraceBuilder.start(
        conversation_id="conv-1",
        turn_number=1,
        input_text="hello",
        principal=_principal(),
        trace_id=trace_id,
    )
    ref = builder.add_blob("final", {"response": "echo: hello"})
    trace = builder.finalise()
    return trace, {ref: builder.blobs[ref]}


def _store(tmp_path: Path) -> TraceStore:
    return TraceStore(traces_dir=tmp_path / "traces")


def test_write_creates_trace_file_named_by_trace_id(tmp_path: Path) -> None:
    # Arrange
    store = _store(tmp_path)
    trace, blobs = _trace_with_blob("trace-abc")

    # Act
    path = store.write(trace, blobs)

    # Assert
    assert path == tmp_path / "traces" / "trace-abc.json"
    assert path.exists()


def test_written_trace_round_trips_to_the_original_dict(tmp_path: Path) -> None:
    store = _store(tmp_path)
    trace, blobs = _trace_with_blob()

    path = store.write(trace, blobs)

    loaded = json.loads(path.read_text())
    assert loaded == trace.to_dict()  # type: ignore[attr-defined]


def test_write_persists_blob_at_its_referenced_path(tmp_path: Path) -> None:
    store = _store(tmp_path)
    trace, blobs = _trace_with_blob("trace-xyz")

    store.write(trace, blobs)

    blob_path = tmp_path / "traces" / "blobs" / "trace-xyz" / "final.json"
    assert blob_path.exists()
    assert json.loads(blob_path.read_text()) == {"response": "echo: hello"}


def test_write_creates_missing_directories(tmp_path: Path) -> None:
    # traces dir does not exist yet
    store = TraceStore(traces_dir=tmp_path / "deeply" / "nested" / "traces")
    trace, blobs = _trace_with_blob()

    path = store.write(trace, blobs)

    assert path.exists()


def test_write_is_write_once_and_refuses_to_overwrite(tmp_path: Path) -> None:
    # Invariant 1 corollary: a trace is written exactly once, never mutated.
    store = _store(tmp_path)
    trace, blobs = _trace_with_blob("trace-dup")
    store.write(trace, blobs)

    with pytest.raises(FileExistsError):
        store.write(trace, blobs)


def test_blobs_dir_is_a_subfolder_of_traces_dir(tmp_path: Path) -> None:
    # Blobs live under traces_dir to stay consistent with the "blobs/..." refs
    # stored in the trace, so a reader resolves refs against traces_dir.
    store = TraceStore(traces_dir=tmp_path / "traces")
    assert store.traces_dir == tmp_path / "traces"
    assert store.blobs_dir == tmp_path / "traces" / "blobs"


def test_write_rejects_an_unsafe_trace_id(tmp_path: Path) -> None:
    # Defense in depth against path traversal via a crafted trace id.
    builder = TraceBuilder.start(
        conversation_id="c",
        turn_number=1,
        input_text="x",
        principal=_principal(),
        trace_id="../evil",
    )
    trace = builder.finalise()
    with pytest.raises(ValueError):
        _store(tmp_path).write(trace, {})
