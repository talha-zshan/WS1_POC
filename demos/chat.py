"""Interactive terminal chatbot over the real WS1 pipeline (no UI).

A live, multi-turn conversation: each line you type goes through the full
pipeline (validate -> route -> fast strategy -> one real Claude call) and the
reply prints back. Conversation history is persisted per conversation id, so the
bot remembers earlier turns. Every turn writes a complete trace under
``data/traces/`` — inspect them afterwards with:

    .venv/bin/python demos/show_traces.py <conversation-id>

Usage:
    .venv/bin/python demos/chat.py [--conversation-id NAME]

Type 'exit' or 'quit' (or Ctrl-D) to leave.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path


def _footer(traces_dir: Path, trace_id: str) -> str:
    """A compact one-line audit footer read back from the written trace."""
    try:
        trace = json.loads((traces_dir / f"{trace_id}.json").read_text())
    except (OSError, ValueError):
        return f"[trace {trace_id[:8]}]"
    calls = trace.get("llm_calls") or []
    cost = trace.get("cost") or {}
    model = calls[0]["model"] if calls else "-"
    toks = calls[0]["tokens"] if calls else {"input": 0, "output": 0}
    return (
        f"[trace {trace_id[:8]} | route {trace['routing']['decision']} | "
        f"{model} | in {toks['input']}/out {toks['output']} tok | "
        f"${cost.get('estimated_cost_usd', 0)}]"
    )


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    parser = argparse.ArgumentParser(description="WS1 terminal chatbot")
    parser.add_argument(
        "--conversation-id",
        default=f"chat-{datetime.now():%Y%m%d-%H%M%S}",
        help="reuse an id to continue an existing conversation",
    )
    args = parser.parse_args()

    from chatbot.core.pipeline import build_pipeline
    from chatbot.tracing.schema import Principal
    from config.settings import settings

    pipeline = build_pipeline(settings)
    principal = Principal(
        user_id="u-demo",
        org_id="org-demo",
        team_id="team-demo",
        roles=("analyst",),
        session_id="sess-demo",
    )

    print(f"WS1 chat — conversation: {args.conversation_id}")
    print("Type 'exit' or 'quit' to leave.\n")

    while True:
        try:
            message = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not message:
            continue
        if message.lower() in {"exit", "quit"}:
            break

        result = pipeline.process(
            conversation_id=args.conversation_id,
            message=message,
            principal=principal,
        )
        print(f"bot> {result.response}")
        print(f"     {_footer(settings.traces_dir, result.trace_id)}\n")

    print(f"\nconversation id : {args.conversation_id}")
    print(
        "inspect traces  : "
        f".venv/bin/python demos/show_traces.py {args.conversation_id}"
    )


if __name__ == "__main__":
    main()
