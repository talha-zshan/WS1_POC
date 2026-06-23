"""Interactive terminal chatbot over the real WS1 pipeline (no UI).

A live, multi-turn conversation: each line you type goes through the full
pipeline (validate -> route -> fast strategy -> one real Claude call) and the
reply prints back. Conversation history is persisted per conversation id, so the
bot remembers earlier turns.

Multiple conversations (like a chat sidebar) — switch between independent
threads with slash commands:

    /list                  list conversations (* = active)
    /new [id]              start a fresh conversation (auto id if omitted)
    /switch <number|id>    load a conversation by its /list number (or id)
    /help                  show commands
    /exit, /quit           leave

Each conversation keeps its own history; switching back reloads it. Inspect any
conversation's traces afterwards with:

    .venv/bin/python demos/show_traces.py <conversation-id>

Usage:
    .venv/bin/python demos/chat.py [--conversation-id NAME]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

_HELP = """commands:
  /list                  list conversations (* = active)
  /new [id]              start a fresh conversation (auto id if omitted)
  /switch <number|id>    load a conversation by its /list number (or id)
  /switch                show the numbered list to pick from
  /help                  show this help
  /exit, /quit           leave
anything else is sent to the bot."""


def _new_id() -> str:
    return f"chat-{datetime.now():%Y%m%d-%H%M%S}"


def _conversation_ids(conversations_dir: Path) -> list[str]:
    """Stable, sorted list of saved conversation ids (the /list ordering)."""
    return [p.stem for p in sorted(conversations_dir.glob("*.json"))]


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


def _list_conversations(store, ids: list[str], active: str) -> None:
    if not ids:
        print("  (none yet)")
        return
    for number, cid in enumerate(ids, start=1):
        convo = store.get(cid)
        turns = convo.next_turn_number - 1 if convo else 0
        preview = ""
        if convo:
            preview = next(
                (m.content for m in convo.history if m.role == "user"), ""
            )[:40]
        marker = "*" if cid == active else " "
        print(f"  {marker} {number}. {cid}  ({turns} turns)  {preview}")


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    parser = argparse.ArgumentParser(description="WS1 terminal chatbot")
    parser.add_argument(
        "--conversation-id",
        default=None,
        help="start in this conversation (default: a fresh timestamped id)",
    )
    args = parser.parse_args()

    from chatbot.core.conversation_store import ConversationStore
    from chatbot.core.pipeline import build_pipeline
    from chatbot.identifiers import validate_identifier
    from chatbot.tracing.schema import Principal
    from config.settings import settings

    pipeline = build_pipeline(settings)
    store = ConversationStore(settings.conversations_dir)
    principal = Principal(
        user_id="u-demo",
        org_id="org-demo",
        team_id="team-demo",
        roles=("analyst",),
        session_id="sess-demo",
    )

    conversation_id = args.conversation_id or _new_id()

    print("WS1 chat — multiple conversations supported.")
    print(_HELP)
    print(f"\nactive conversation: {conversation_id}\n")

    while True:
        try:
            line = input(f"[{conversation_id}] you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue

        if line.startswith("/"):
            parts = line[1:].split(maxsplit=1)
            cmd = parts[0].lower() if parts else ""
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd in {"exit", "quit"}:
                break
            if cmd == "help":
                print(_HELP)
            elif cmd == "list":
                print("conversations:")
                ids = _conversation_ids(settings.conversations_dir)
                _list_conversations(store, ids, conversation_id)
            elif cmd == "new":
                target = arg or _new_id()
                try:
                    validate_identifier(target, kind="conversation_id")
                except ValueError as exc:
                    print(f"  {exc}")
                    continue
                conversation_id = target
                print(f"  started fresh conversation: {conversation_id}")
            elif cmd == "switch":
                ids = _conversation_ids(settings.conversations_dir)
                if not arg:
                    print("conversations:")
                    _list_conversations(store, ids, conversation_id)
                    print("usage: /switch <number|id>")
                    continue
                if arg.isdigit():
                    index = int(arg) - 1
                    if not 0 <= index < len(ids):
                        print(f"  no conversation #{arg} (see /list)")
                        continue
                    target = ids[index]
                else:
                    target = arg
                    try:
                        validate_identifier(target, kind="conversation_id")
                    except ValueError as exc:
                        print(f"  {exc}")
                        continue
                conversation_id = target
                existing = store.get(conversation_id)
                if existing is None:
                    print(f"  started fresh conversation: {conversation_id}")
                else:
                    turns = existing.next_turn_number - 1
                    print(f"  switched to: {conversation_id}  ({turns} prior turns)")
            else:
                print(f"  unknown command: /{cmd}  (try /help)")
            print()
            continue

        result = pipeline.process(
            conversation_id=conversation_id,
            message=line,
            principal=principal,
        )
        print(f"bot> {result.response}")
        print(f"     {_footer(settings.traces_dir, result.trace_id)}\n")

    print(f"\nactive conversation : {conversation_id}")
    print(
        "inspect traces      : "
        f".venv/bin/python demos/show_traces.py {conversation_id}"
    )


if __name__ == "__main__":
    main()
