"""Print option-position bias (mean ± std per setup) for the finished runs in a batch folder.

``uv run python scripts/position_bias.py runs/<batch> [--names micro_rules_300st ...]``

Defined in ``herdmind/eval/metrics.py`` (``position_excess``) and reported by
``herdmind/eval/position_bias.py``.
"""

from __future__ import annotations

import argparse
import logging
from collections import defaultdict

from herdmind.eval.position_bias import position_bias_table
from herdmind.plots.runs import find_runs


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs_dir", help="a batch folder, or runs/ for every batch")
    p.add_argument("--names", nargs="*", default=[], help="keep only these worlds or groups")
    args = p.parse_args()
    groups = defaultdict(list)
    for run in find_runs(args.runs_dir, args.names):
        groups[run.group].append(run.path)
    for group, paths in sorted(groups.items()):
        print(f"## {group} ({len(paths)} runs)\n\n{position_bias_table(paths)}\n")


if __name__ == "__main__":
    main()
