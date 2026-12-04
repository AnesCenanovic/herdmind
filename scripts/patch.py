"""Ship world-number changes as a balance patch (balance sessions only, ``.claude/skills/balance``).

``uv run python scripts/patch.py diff`` lists what changed in the world YAMLs since the
current patch. ``uv run python scripts/patch.py bump minor --fixes BAL-004`` ships it: new version in
``configs/balance/patch.yaml``, the lock updated, and a ``docs/patch-notes.md`` entry with
the changes filled in; write its summary and evidence before committing.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime

from herdmind.world.balance_queue import load_queue, open_ids
from herdmind.world.patch import LEVELS, NOTES_FILE, bump, read_lock, world_diff, world_numbers


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("diff", help="list changes since the current patch")
    b = sub.add_parser("bump", help="ship the changes as a new patch")
    b.add_argument("level", choices=LEVELS)
    b.add_argument("--fixes", nargs="*", default=[], metavar="BAL-NNN", help="issues it fixes")
    args = p.parse_args()

    if args.command == "diff":
        print("\n".join(world_diff(read_lock(), world_numbers())) or "no changes")
        return
    today = f"{datetime.now(UTC).date():%Y-%m-%d}"
    still_open = [i for i in open_ids(load_queue()) if i not in args.fixes]
    version = bump(args.level, today, still_open)
    print(f"patch {version}: fill in the summary and evidence in {NOTES_FILE}")
    if args.fixes:
        print(f"set {', '.join(args.fixes)} to fixed with patch: {version!r} in the queue")


if __name__ == "__main__":
    main()
