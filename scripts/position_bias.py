"""Print option-position bias (mean ± std per setup) for the finished runs in a batch folder.

``uv run python scripts/position_bias.py runs/<batch> [--names micro_rules_300st ...]``

Defined in ``herdmind/eval/metrics.py`` (``position_excess``) and reported by
``herdmind/eval/position_bias.py``.
"""

from __future__ import annotations

import argparse
import logging

from herdmind.eval.position_bias import position_bias_table
from herdmind.plots.runs import find_runs, group_by_name


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs_dir", help="a batch folder, or runs/ for every batch")
    p.add_argument("--names", nargs="*", default=[], help="keep only these worlds or groups")
    args = p.parse_args()
    for group, runs in sorted(group_by_name(find_runs(args.runs_dir, args.names)).items()):
        table = position_bias_table([r.path for r in runs])
        print(f"## {group} ({len(runs)} runs)\n\n{table}\n")


if __name__ == "__main__":
    main()
