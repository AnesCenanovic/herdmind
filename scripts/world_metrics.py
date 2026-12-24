"""Print world metrics (mean ± std per setup) for the finished runs in a batch folder.

``uv run python scripts/world_metrics.py runs/<batch> [--names micro_rules_100st ...]``

Metrics are defined in ``herdmind/eval/world_metrics.py`` (definitions in configs/metrics/world.yaml);
they are reported, never tuned for.
"""

from __future__ import annotations

import argparse

from herdmind.eval.world_metrics import metrics_table
from herdmind.plots.runs import find_runs, group_by_name


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs_dir", help="a batch folder, or runs/ for every batch")
    p.add_argument("--names", nargs="*", default=[], help="keep only these worlds or groups")
    args = p.parse_args()
    for group, runs in sorted(group_by_name(find_runs(args.runs_dir, args.names)).items()):
        table = metrics_table([r.path for r in runs])
        print(f"## {group} ({len(runs)} runs)\n\n{table}\n")


if __name__ == "__main__":
    main()
