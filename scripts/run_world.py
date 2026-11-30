"""Run one world declaration: ``uv run python scripts/run_world.py configs/micro.yaml [--local]``.

``--brains wolf=jev sheep=rules:default`` swaps brains (not a balance override) and
``--steps N`` shortens the run, e.g. for a live-API smoke test.

Runs on the current balance patch. ``--local`` also merges your
``configs/local/overrides.yaml`` entry for the world; it is recorded in meta.json.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from herdmind.common.config import load_config
from herdmind.world.experiment import run_experiment
from herdmind.world.patch import chosen_overrides
from herdmind.world.spec import WorldSpec, with_brains


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("world")
    p.add_argument("--local", action="store_true", help="apply configs/local/overrides.yaml")
    p.add_argument("--brains", nargs="+", default=[], metavar="SPECIES=BRAIN[:PROFILE]")
    p.add_argument("--steps", type=int)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    spec = with_brains(load_config(args.world, WorldSpec), args.brains)
    spec = replace(spec, steps=args.steps or spec.steps)
    run_dir = run_experiment(spec, overrides=chosen_overrides(spec.name, args.local))
    logging.getLogger(__name__).info("wrote %s", run_dir)


if __name__ == "__main__":
    main()
