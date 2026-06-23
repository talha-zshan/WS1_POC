"""Wipe the gitignored runtime data so you get a clean data/ dir.

Clears the conversation, plan, and trace stores (traces include their blobs)
using the paths from config/settings — nothing is hardcoded. The stores
recreate their directories on the next write, so the app keeps working.

Usage:
    .venv/bin/python demos/reset_data.py            # asks for confirmation
    .venv/bin/python demos/reset_data.py --force     # no prompt
    .venv/bin/python demos/reset_data.py --dry-run   # show what would be removed
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def _count_files(path: Path) -> int:
    return sum(1 for p in path.rglob("*") if p.is_file()) if path.exists() else 0


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.settings import ROOT_DIR, settings

    parser = argparse.ArgumentParser(description="Wipe WS1 runtime data")
    parser.add_argument("--force", "-y", action="store_true", help="skip confirmation")
    parser.add_argument("--dry-run", action="store_true", help="show, don't delete")
    args = parser.parse_args()

    targets = [
        settings.conversations_dir,
        settings.plans_dir,
        settings.traces_dir,  # blobs live under here
    ]

    # Safety: only ever touch paths inside the project's data/ dir.
    data_dir = settings.data_dir.resolve()
    root = ROOT_DIR.resolve()
    if not data_dir.is_relative_to(root):
        print(f"refusing: data dir {data_dir} is outside the project root {root}")
        raise SystemExit(1)
    for target in targets:
        if not target.resolve().is_relative_to(data_dir):
            print(f"refusing: {target} is outside the data dir {data_dir}")
            raise SystemExit(1)

    print("Will clear:")
    for target in targets:
        print(f"  {target}  ({_count_files(target)} files)")

    if args.dry_run:
        print("dry run — nothing deleted")
        return

    if not args.force:
        reply = input("Delete all of the above? [y/N] ").strip().lower()
        if reply != "y":
            print("aborted")
            return

    for target in targets:
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

    print("done — data/ is clean")


if __name__ == "__main__":
    main()
