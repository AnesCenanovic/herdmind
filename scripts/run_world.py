"""Run one world into a batch (``docs/runs.md``).

``uv run python scripts/run_world.py configs/micro.yaml --batch try-jev-api --why "..."``
writes ``runs/<yyyymmdd>-try-jev-api/micro_rules_100st_s0/``.

``--brains wolf=jev sheep=rules:default`` swaps brains (not a balance override) and
``--steps N`` shortens the run, e.g. for a live-API smoke test. ``--seed N`` sets
``seed`` and ``world_seed`` together, as a sweep does, so one other seed stays a
current-patch run.

``--scenario drought`` schedules the events of ``configs/scenarios/drought.yaml``; the
run is then named ``<world>~drought``.

Runs on the current balance patch. ``--local`` also merges your
``configs/local/overrides.yaml`` entry for the world; the run is then named
``<world>~local`` (or ``~<label>``) and the overrides are recorded in meta.json.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from herdmind.common.config import load_config
from herdmind.common.run import cli_command, open_batch
from herdmind.world.experiment import run_experiment
from herdmind.world.patch import chosen_overrides, variant_name
from herdmind.world.scenario import load_scenario
from herdmind.world.spec import WorldSpec, with_brains


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("world")
    p.add_argument("--batch", required=True, metavar="PURPOSE-SLUG", help="e.g. try-jev-api")
    p.add_argument("--why", required=True, help="one line on why this run exists")
    p.add_argument("--runs-dir", default="runs", help="parent of the batch folders")
    p.add_argument("--local", action="store_true", help="apply configs/local/overrides.yaml")
    p.add_argument("--label", help="variant name for the run (default: local with --local)")
    p.add_argument("--scenario", help="events from configs/scenarios/<name>.yaml, e.g. drought")
    p.add_argument("--brains", nargs="+", default=[], metavar="SPECIES=BRAIN[:PROFILE]")
    p.add_argument("--steps", type=int)
    p.add_argument("--seed", type=int, help="seed and world_seed (default: the world's)")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    spec = with_brains(load_config(args.world, WorldSpec), args.brains)
    spec = replace(spec, steps=spec.steps if args.steps is None else args.steps)
    if args.seed is not None:
        spec = replace(spec, seed=args.seed, world_seed=args.seed)
    overrides = chosen_overrides(spec.name, args.local)
    variant = variant_name(args.label, None, overrides)  # checked before any folder exists
    scenario = load_scenario(args.scenario) if args.scenario else None
    batch = open_batch(args.runs_dir, args.batch, args.why, cli_command())
    run_dir = run_experiment(spec, batch, overrides, variant, scenario)
    logging.getLogger(__name__).info("wrote %s", run_dir)


if __name__ == "__main__":
    main()
