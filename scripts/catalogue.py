"""Run a ready-made setup from the catalogue: the quickest way to see a world's results.

``uv run python scripts/catalogue.py list`` shows every setup and what it runs.
``uv run python scripts/catalogue.py run micro-rules`` runs one into a ``demo-<name>``
batch with its tables, population figure and replay. A setup that calls a paid API
also needs ``--yes``. Setups live in ``configs/catalogue/`` (``herdmind.world.catalogue``).
"""

from __future__ import annotations

import argparse
import logging

from herdmind.common.run import SUMMARY_FILE, cli_command
from herdmind.plots.replay import REPLAY_FILE
from herdmind.world.catalogue import run_setup, setup_spec, setups
from herdmind.world.patch import current_patch


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show every setup")
    run = sub.add_parser("run", help="run one setup")
    run.add_argument("name")
    run.add_argument("--yes", action="store_true", help="agree to a setup's API cost")
    run.add_argument("--runs-dir", default="runs", help="parent of the batch folders")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("MESA").setLevel(logging.WARNING)
    catalogue = setups()

    if args.command == "list":
        print(f"current patch: {current_patch().version}\n")
        for name, s in catalogue.items():
            brains = ", ".join(f"{sp}={b}" for sp, b in s.brains.items())
            cost = "  [paid API: run with --yes]" if s.costs_money else ""
            print(f"{name}{cost}\n  {s.about}")
            print(f"  world {s.world} ({setup_spec(s).description})")
            print(f"  brains {brains}; {s.seeds} seeds x {s.steps} steps\n")
        return

    if args.name not in catalogue:
        p.error(f"no setup {args.name!r}; known: {', '.join(catalogue)}")
    setup = catalogue[args.name]
    if setup.costs_money and not args.yes:
        p.error(f"{args.name} calls a paid API: {setup.about}\nRun again with --yes.")
    batch = run_setup(args.name, setup, args.runs_dir, cli_command())
    print(f"\ndone: {batch}")
    print(f"  tables:  {batch / SUMMARY_FILE}")
    print(f"  figure:  {batch / 'figures'}")
    print(f"  replay:  {next(batch.glob('*/' + REPLAY_FILE))}")


if __name__ == "__main__":
    main()
