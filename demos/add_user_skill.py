"""Ingest a user skill into the LOCAL user-skill store (offline, no API key).

The POC write path (PRD §11.2, Decision F): copy a validated ``.md`` skill
fragment into ``<store-root>/<user_id>/<skill-name>.md`` so the read path
(``LocalSkillStore``) picks it up on the next request. Nothing here touches the
LLM or the trace.

Usage:
    .venv/bin/python demos/add_user_skill.py <user_id> <path-to-skill.md>
    .venv/bin/python demos/add_user_skill.py <user_id> <path.md> --store-root DIR

The store root defaults to ``settings.user_skills_dir`` (the same directory the
running chatbot reads), so a skill added here shows up in a live chat session.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    parser = argparse.ArgumentParser(description="Add a user skill (offline)")
    parser.add_argument("user_id", help="the user the skill belongs to")
    parser.add_argument("source", help="path to the skill .md file")
    parser.add_argument(
        "--store-root",
        default=None,
        help="user-skill store root (default: settings.user_skills_dir)",
    )
    args = parser.parse_args()

    from chatbot.skills.ingest import add_user_skill
    from config.settings import settings

    store_root = Path(args.store_root) if args.store_root else settings.user_skills_dir

    try:
        fragment = add_user_skill(
            source=Path(args.source).expanduser(),
            user_id=args.user_id,
            store_root=store_root,
        )
    except FileNotFoundError:
        print(f"error: no such file: {args.source}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    target = store_root / args.user_id / f"{fragment.name}.md"
    print(f"added {fragment.name} (v{fragment.version}) for {args.user_id}")
    print(f"  -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
