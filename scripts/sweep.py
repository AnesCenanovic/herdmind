"""Run a world over seeds 0..N-1 and print mean ± std: ``uv run python scripts/sweep.py configs/micro.yaml``.

Options: ``--seeds 5 --steps 300 --variant my-fix.yaml --label wolf-fix --out runs/balance-x
--replay --local --brains sheep=jev wolf=jev``. Runs on the current balance patch unless told otherwise: a variant is
an overrides mapping (same shape as the world YAML), and ``--local`` adds your personal
``configs/local/overrides.yaml`` entry underneath it.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from omegaconf import OmegaConf

from herdmind.common.config import load_config
from herdmind.plots.replay import write_replay
from herdmind.world.patch import chosen_overrides
from herdmind.world.spec import WorldSpec, with_brains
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
    p.add_argument("--local", action="store_true", help="apply configs/local/overrides.yaml")
    p.add_argument("--brains", nargs="+", default=[], metavar="SPECIES=BRAIN[:PROFILE]")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("MESA").setLevel(logging.WARNING)  # one line per step drowns the report

    spec = load_config(args.world, WorldSpec)
    variant = OmegaConf.to_container(OmegaConf.load(args.variant)) if args.variant else {}
    overrides = chosen_overrides(spec.name, args.local, variant)  # keyed by the world's own name
    name = f"{spec.name}-{args.label}" if args.label else spec.name
    spec = with_brains(replace(spec, name=name, steps=args.steps or spec.steps), args.brains)
    runs = run_sweep(spec, range(args.seeds), args.out, overrides)
    if args.replay:
        write_replay(runs[0])
    print(f"world: {args.world} as {name}, {spec.steps} steps")
    print(sweep_report(runs))


if __name__ == "__main__":
    main()
