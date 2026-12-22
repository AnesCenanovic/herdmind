"""Rerun recorded runs and check they come out the same (``herdmind.world.reproduce``).

``uv run python scripts/reproduce.py runs/<batch>`` reruns every run in the batch;
a run folder reruns just that run. Each rerun lands in a scratch folder that is
deleted afterwards, costs nothing (Jev answers from its cache only) and is not logged.
Prints one line per run: ``same``, ``DIFFERENT`` or ``skipped`` (not complete, or on an
old patch, which is never rerun). Exits with 1 if a run differs or none was checked.
"""

from __future__ import annotations

import argparse
import logging
import sys
import tempfile

from herdmind.world.reproduce import reproduce, run_dirs


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("paths", nargs="+", help="run folders or batch folders")
    args = p.parse_args()
    logging.basicConfig(level=logging.WARNING)
    runs = [r for path in args.paths for r in run_dirs(path)]
    if not runs:
        sys.exit(f"no run folders (with meta.json) in {' '.join(args.paths)}")
    counts = {"same": 0, "DIFFERENT": 0, "skipped": 0}
    for run in runs:
        with tempfile.TemporaryDirectory(prefix="herdmind-reproduce-") as work:
            result = reproduce(run, work)
        label = "same" if result.same else "skipped" if result.skipped else "DIFFERENT"
        counts[label] += 1
        line = f"{label:9}  {run}"
        if result.reason:
            line += f"\n           {result.reason}"
        if result.note:
            line += f"\n           ({result.note})"
        print(line)
    print(", ".join(f"{n} {label.lower()}" for label, n in counts.items()))
    sys.exit(1 if counts["DIFFERENT"] or not counts["same"] else 0)


if __name__ == "__main__":
    main()
