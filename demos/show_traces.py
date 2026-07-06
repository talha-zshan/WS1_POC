"""Show the traces a conversation produced — proof that tracing/strategy works.

Scans ``data/traces/`` for every trace belonging to a conversation, sorts by
turn, and prints a per-turn audit summary: routing decision, validation
checkpoints, the LLM call (model + source + tokens), cost, the WS1 boundary
invariant (actions_taken always empty), and the integrity hash.

Usage:
    .venv/bin/python demos/show_traces.py <conversation-id>
    .venv/bin/python demos/show_traces.py <conversation-id> --full <turn>

``--full N`` dumps the complete JSON trace for turn N (the full audit record).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _load_for_conversation(
    traces_dir: Path, conversation_id: str
) -> list[dict[str, Any]]:
    traces: list[dict[str, Any]] = []
    for path in traces_dir.glob("*.json"):
        try:
            trace = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if trace.get("conversation_id") == conversation_id:
            traces.append(trace)
    return sorted(traces, key=lambda t: t.get("turn_number", 0))


def _print_summary(trace: dict[str, Any]) -> None:
    routing = trace.get("routing") or {}
    outcome = trace.get("outcome") or {}
    cost = trace.get("cost") or {}
    calls = trace.get("llm_calls") or []
    checks = ", ".join(
        f"{v['stage']}:{v['result']}" for v in trace.get("validation", [])
    )

    print(f"--- turn {trace['turn_number']}  (trace {trace['trace_id'][:8]}) ---")
    print(f"  input      : {trace['request']['input_text']}")
    print(f"  response   : {outcome.get('final_output_summary')}")
    print(f"  routing    : {routing.get('decision')}  ({routing.get('method')})")
    print(f"  validation : {checks}")
    if calls:
        c = calls[0]
        print(
            f"  llm_call   : {c['model']}  source={c['model_source']}  "
            f"in={c['tokens']['input']} out={c['tokens']['output']} "
            f"stop={c['stop_reason']} {c['latency_ms']}ms"
        )
    print(f"  skills     : {trace.get('skills_resolved')}")
    print(
        f"  cost       : ${cost.get('estimated_cost_usd')}  "
        f"(pricing {cost.get('pricing_table_version')})"
    )
    print(f"  outcome    : {outcome.get('status')}")
    print(f"  actions    : {trace.get('actions_taken')}   <- WS1 invariant: always []")
    integrity = trace.get("integrity") or {}
    print(f"  integrity  : {integrity.get('trace_hash', '')[:23]}...")
    print()


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.settings import settings

    parser = argparse.ArgumentParser(description="Show a conversation's traces")
    parser.add_argument("conversation_id")
    parser.add_argument(
        "--full", type=int, metavar="TURN",
        help="dump the complete JSON trace for this turn number",
    )
    args = parser.parse_args()

    traces = _load_for_conversation(settings.traces_dir, args.conversation_id)
    if not traces:
        print(f"no traces found for conversation: {args.conversation_id}")
        print(f"(looked in {settings.traces_dir})")
        return

    if args.full is not None:
        match = next((t for t in traces if t.get("turn_number") == args.full), None)
        if match is None:
            print(f"no trace for turn {args.full}")
            return
        print(json.dumps(match, indent=2))
        return

    print(f"conversation: {args.conversation_id}   ({len(traces)} turns)\n")
    for trace in traces:
        _print_summary(trace)
    total = sum((t.get("cost") or {}).get("estimated_cost_usd", 0) for t in traces)
    print(f"total cost: ${round(total, 6)} across {len(traces)} turns")
    print(f"traces dir: {settings.traces_dir}")


if __name__ == "__main__":
    main()
