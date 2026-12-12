"""Print system metrics (mean ± std per setup) for the finished runs in a batch folder.

``uv run python scripts/system_metrics.py runs/<batch> [--names micro_rules_100st ...]``

Latency percentiles, cache hits and dollars per 1k decisions for each brain, and the
run's throughput; defined in ``herdmind/eval/system_metrics.py``.
"""

from __future__ import annotations

import argparse
from collections import defaultdict

from herdmind.eval.system_metrics import system_table
from herdmind.plots.runs import find_runs


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs_dir", help="a batch folder, or runs/ for every batch")
    p.add_argument("--names", nargs="*", default=[], help="keep only these worlds or groups")
    args = p.parse_args()
    groups = defaultdict(list)
    for run in find_runs(args.runs_dir, args.names):
        groups[run.group].append(run.path)
    for group, paths in sorted(groups.items()):
        print(f"## {group} ({len(paths)} runs)\n\n{system_table(paths)}\n")


if __name__ == "__main__":
    main()
