"""Run the WS1 fast path end to end against the real Claude API.

Usage:
    .venv/bin/python demos/run_fast.py "how many cm in 5 meters"

Unlike the spine demo, this makes a real one-shot LLM call (fast strategy: one
Messages call, no tools). It needs a valid ANTHROPIC_API_KEY in the environment
or .env. Writes a real trace under ``data/traces/`` with the LLM call + cost.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    from chatbot.core.pipeline import build_pipeline
    from chatbot.tracing.schema import Principal
    from config.settings import settings

    message = " ".join(sys.argv[1:]).strip() or "how many cm in 5 meters?"

    pipeline = build_pipeline(settings)
    principal = Principal(
        user_id="u-local",
        org_id="org-local",
        team_id="team-local",
        roles=("analyst",),
        session_id="sess-local",
    )
    result = pipeline.process(
        conversation_id="local-fast-run",
        message=message,
        principal=principal,
    )

    trace_path = settings.traces_dir / f"{result.trace_id}.json"
    trace = json.loads(trace_path.read_text())
    call = trace["llm_calls"][0] if trace["llm_calls"] else {}
    cost = trace["cost"]

    print(f"message : {message}")
    print(f"response: {result.response}")
    print("-" * 60)
    print(f"model       : {call.get('model')}  (source: {call.get('model_source')})")
    print(f"tokens      : in={call.get('tokens', {}).get('input')} "
          f"out={call.get('tokens', {}).get('output')}")
    print(f"cost (USD)  : {cost['estimated_cost_usd']} "
          f"(pricing {cost['pricing_table_version']})")
    print(f"skills      : {trace['skills_resolved']}")
    print(f"trace       : {trace_path}")


if __name__ == "__main__":
    main()
