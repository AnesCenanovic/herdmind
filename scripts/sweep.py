"""Run a world over seeds 0..N-1 and print mean ± std: ``uv run python scripts/sweep.py configs/micro.yaml``.

Options: ``--seeds 5 --steps 300 --variant my-fix.yaml --label wolf-fix --out runs/balance-x
--replay --no-local``. A variant is an overrides mapping (same shape as the world YAML),
merged over your personal ``configs/local/overrides.yaml`` entry for this world.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from omegaconf import OmegaConf

from herdmind.common.config import load_config
from herdmind.plots.replay import write_replay
from herdmind.world.patch import load_overrides, merge_overrides
from herdmind.world.spec import WorldSpec
from herdmind.world.sweep import MIN_SEEDS, run_sweep, sweep_report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("world")
    p.add_argument("--seeds", type=int, default=MIN_SEEDS)
    p.add_argument("--steps", type=int)
    p.add_argument("--variant", help="YAML of overrides to try on top of the world")
    p.add_argument("--label", help="suffix for the run name, e.g. the variant name")
    p.add_argument("--out", default="runs")
    p.add_argument("--replay", action="store_true", help="render replay.html for the first seed")
    p.add_argument("--no-local", action="store_true", help="ignore configs/local/overrides.yaml")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("MESA").setLevel(logging.WARNING)  # one line per step drowns the report

    spec = load_config(args.world, WorldSpec)
    local = {} if args.no_local else load_overrides(spec.name)
    variant = OmegaConf.to_container(OmegaConf.load(args.variant)) if args.variant else {}
    name = f"{spec.name}-{args.label}" if args.label else spec.name
    spec = replace(spec, name=name, steps=args.steps or spec.steps)
    runs = run_sweep(spec, range(args.seeds), args.out, merge_overrides(local, variant))
    if args.replay:
        write_replay(runs[0])
    print(f"world: {args.world} as {name}, {spec.steps} steps")
    print(sweep_report(runs))


if __name__ == "__main__":
    main()
