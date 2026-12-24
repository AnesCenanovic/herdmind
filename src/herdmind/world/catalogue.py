"""The catalogue: ready-made setups, the quickest way to see what a world does.

A setup (``configs/catalogue/<name>.yaml``) names a current world, the brains, how many
seeds and steps. Running one sweeps it into a ``demo-<name>`` batch and leaves
everything a reader wants next to the runs: the mean ± std tables in ``summary.md``,
the population figure and a replay of the first seed. Setups pick worlds; they never
change world numbers, so every catalogue run is a current-patch run.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from pathlib import Path

from omegaconf import OmegaConf

from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.common.run import SUMMARY_FILE, append_summary, batch_name, open_batch
from herdmind.eval.world_metrics import metrics_table
from herdmind.plots.figures import load_figures_config, make_figures
from herdmind.plots.replay import write_replay
from herdmind.world.spec import WorldSpec, with_brains
from herdmind.world.sweep import run_sweep, sweep_report

logger = logging.getLogger(__name__)

CATALOGUE_DIR = CONFIGS_DIR / "catalogue"
SETUP_FILE = "setup.yaml"  # the setup a demo batch ran, next to its runs


@dataclass(frozen=True)
class Setup:
    """One catalogue entry; its name is the file name."""

    about: str  # what the setup shows, in a sentence or two
    world: str  # a world in configs/, by file name without .yaml
    brains: dict[str, str]  # species -> brain[:profile]
    seeds: int  # at least MIN_SEEDS, so the tables have a mean and std
    steps: int
    costs_money: bool = False  # a brain calls a paid API; running needs explicit consent


def setups(catalogue_dir: str | Path = CATALOGUE_DIR) -> dict[str, Setup]:
    """Every setup in the catalogue, by name."""
    return {p.stem: load_config(p, Setup) for p in sorted(Path(catalogue_dir).glob("*.yaml"))}


def setup_spec(setup: Setup, configs_dir: str | Path = CONFIGS_DIR) -> WorldSpec:
    """The world spec a setup runs: the current patch's world with the setup's brains and steps."""
    spec = load_config(Path(configs_dir) / f"{setup.world}.yaml", WorldSpec)
    spec = with_brains(spec, [f"{s}={b}" for s, b in setup.brains.items()])
    return replace(spec, steps=setup.steps)


def run_setup(
    name: str,
    setup: Setup,
    runs_dir: str | Path,
    command: str,
    configs_dir: str | Path = CONFIGS_DIR,
) -> Path:
    """Sweep ``setup`` into today's ``demo-<name>`` batch and write its report; return the batch.

    Catalogue runs are seeded, so a finished batch from today with the same setup is
    the same result: it is returned as is instead of being run again.

    Raises:
        FileExistsError: If today's batch is unfinished or ran a different setup.
    """
    existing = Path(runs_dir) / batch_name("demo", name)
    if existing.exists():
        saved = existing / SETUP_FILE
        # A batch started from the app can have this name too, and has no setup file.
        finished = saved.is_file() and (existing / SUMMARY_FILE).is_file()
        if finished and load_config(saved, Setup) == setup:
            logger.info("%s already ran today: %s", name, existing)
            return existing
        raise FileExistsError(f"{existing} is unfinished or ran another setup; delete it to rerun")
    spec = setup_spec(setup, configs_dir)
    batch = open_batch(runs_dir, f"demo-{name}", f"catalogue setup {name}", command)
    OmegaConf.save(OmegaConf.structured(setup), batch / SETUP_FILE)
    runs = run_sweep(spec, range(setup.seeds), batch)
    write_replay(runs[0])
    make_figures(load_figures_config(runs_dir=str(batch), out_dir="", run_names=()))
    append_summary(batch, command, f"{sweep_report(runs)}\n\n{metrics_table(runs)}")
    return batch
