"""Run a world over seeds 0..N-1 into a batch and print mean ± std (``docs/runs.md``).

``uv run python scripts/sweep.py configs/micro.yaml --batch balance-wolf-starve --why "..."``

Options: ``--seeds 5 --steps 300 --variant my-fix.yaml [--label wolf-fix] --replay --local
--brains sheep=jev wolf=jev --scenario drought --runs-dir runs``.
``--scenario`` schedules the events of ``configs/scenarios/<name>.yaml``. Runs on the current balance patch unless
told otherwise: a variant is an overrides mapping (same shape as the world YAML) named by
``--label`` or its file name, and ``--local`` adds your personal
``configs/local/overrides.yaml`` entry underneath it. The report is also appended to the
batch's ``summary.md``.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from omegaconf import OmegaConf

from herdmind.common.config import load_config
from herdmind.common.run import append_summary, cli_command, open_batch
from herdmind.plots.replay import write_replay
from herdmind.world.patch import chosen_overrides, variant_name
from herdmind.world.scenario import load_scenario
from herdmind.world.spec import WorldSpec, with_brains
from herdmind.world.sweep import MIN_SEEDS, run_sweep, sweep_report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("world")
    p.add_argument("--batch", required=True, metavar="PURPOSE-SLUG", help="e.g. balance-wolf-fix")
    p.add_argument("--why", required=True, help="one line on why this sweep exists")
    p.add_argument("--runs-dir", default="runs", help="parent of the batch folders")
    p.add_argument("--seeds", type=int, default=MIN_SEEDS)
    p.add_argument("--steps", type=int)
    p.add_argument("--variant", help="YAML of overrides to try on top of the world")
    p.add_argument("--label", help="variant name (default: the variant file's name)")
    p.add_argument("--replay", action="store_true", help="render replay.html for the first seed")
    p.add_argument("--local", action="store_true", help="apply configs/local/overrides.yaml")
    p.add_argument("--scenario", help="events from configs/scenarios/<name>.yaml, e.g. drought")
    p.add_argument("--brains", nargs="+", default=[], metavar="SPECIES=BRAIN[:PROFILE]")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("MESA").setLevel(logging.WARNING)  # one line per step drowns the report

    spec = load_config(args.world, WorldSpec)
    variant = OmegaConf.to_container(OmegaConf.load(args.variant)) if args.variant else {}
    overrides = chosen_overrides(spec.name, args.local, variant)  # keyed by the world's own name
    steps = spec.steps if args.steps is None else args.steps
    spec = with_brains(replace(spec, steps=steps), args.brains)
    name = variant_name(args.label, args.variant, overrides)  # checked before any folder exists
    scenario = load_scenario(args.scenario) if args.scenario else None
    command = cli_command()
    batch = open_batch(args.runs_dir, args.batch, args.why, command)
    runs = run_sweep(spec, range(args.seeds), batch, overrides, name, scenario)
    if args.replay:
        write_replay(runs[0])
    report = sweep_report(runs)
    append_summary(batch, command, report)
    print(f"batch: {batch}")
    print(report)


if __name__ == "__main__":
    main()
