"""Manually run the WS1 spine end to end and print the response + trace path.

Usage:
    .venv/bin/python demos/run_spine.py "how many cm in 5 meters"

Unlike the tests (which write to a throwaway pytest tmp dir), this writes a real
trace under ``data/traces/`` so you can open and read it.

The spine makes no LLM call yet, so the API key value is irrelevant — settings
just requires it to be present at import. We set a placeholder if none is in the
environment. A real key only matters from Phase 2 onward.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ws1-spine-placeholder-no-llm")

    from chatbot.core.pipeline import build_pipeline
    from chatbot.tracing.schema import Principal
    from config.settings import settings

    message = " ".join(sys.argv[1:]).strip() or "how many cm in 5 meters"

    pipeline = build_pipeline(settings)
    principal = Principal(
        user_id="u-local",
        org_id="org-local",
        team_id="team-local",
        roles=("analyst",),
        session_id="sess-local",
    )
    result = pipeline.process(
        conversation_id="local-run",
        message=message,
        principal=principal,
    )

    trace_path = settings.traces_dir / f"{result.trace_id}.json"
    print(f"message : {message}")
    print(f"response: {result.response}")
    print(f"trace id: {result.trace_id}")
    print(f"trace   : {trace_path}")
    print(f"blobs   : {settings.blobs_dir / result.trace_id}/")


if __name__ == "__main__":
    main()
