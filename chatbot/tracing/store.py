"""TraceStore — write-once persistence for a trace and its blobs.

A finalised trace is written exactly once to ``<traces_dir>/<trace_id>.json``;
its bulk content (prompts, outputs, tool results) is written to the blob paths
the trace references (``blobs/<trace_id>/<name>.json``, resolved under
``traces_dir``). Re-writing an existing trace is refused — an audit record is
never mutated after the fact.

Blobs deliberately live at ``traces_dir/blobs/...`` to stay consistent with the
``blobs/...`` refs stored inside the trace, so a reader can resolve a ref
against ``traces_dir`` without extra configuration.

This module takes its directory by injection and imports no application config,
so it stays a pure, independently testable persistence seam.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from chatbot.identifiers import validate_identifier
from chatbot.tracing.schema import Trace


class TraceStore:
    def __init__(self, traces_dir: Path) -> None:
        self._traces_dir = traces_dir

    @property
    def traces_dir(self) -> Path:
        return self._traces_dir

    @property
    def blobs_dir(self) -> Path:
        return self._traces_dir / "blobs"

    def write(self, trace: Trace, blobs: Mapping[str, object]) -> Path:
        """Persist the trace and its blobs; return the trace file path.

        Raises:
            FileExistsError: if the trace file already exists (write-once).
            ValueError: if the trace id is not a safe identifier.
        """
        validate_identifier(trace.trace_id, kind="trace_id")
        trace_path = self._traces_dir / f"{trace.trace_id}.json"
        if trace_path.exists():
            raise FileExistsError(f"trace already written: {trace_path}")

        self._traces_dir.mkdir(parents=True, exist_ok=True)
        self._write_json(trace_path, trace.to_dict())

        for ref, content in blobs.items():
            self._write_json(self._traces_dir / ref, content)

        return trace_path

    @staticmethod
    def _write_json(path: Path, content: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8"
        )
