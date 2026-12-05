"""Read finished run folders for plotting.

Figures read runs only through this module, never a live model, so a figure can
always be rebuilt from ``runs/`` alone. ``runs_dir`` may be one batch folder or
``runs/`` itself (every batch in it); see ``docs/runs.md`` for the layout.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from omegaconf import OmegaConf

from herdmind.common.run import COMPLETE, META_FILE, read_meta
from herdmind.world.ledger import LEDGER_FILE, BoardState, read_ledger

logger = logging.getLogger(__name__)

CONFIG_FILE = "config.yaml"


@dataclass(frozen=True)
class RunData:
    """What a figure may know about one run."""

    path: Path
    name: str  # world name from config.yaml
    # Runs with the same group are seeds of one setup in one batch: ``<batch>/<run name
    # without its seed>``. The batch is part of it, so a rerun of the same setup in
    # another batch never doubles the seeds. Older folders fall back to the config name.
    group: str
    seed: int
    commit: str
    dirty: bool
    boards: tuple[BoardState, ...]


def is_run_dir(path: Path) -> bool:
    """A run folder has a meta file and a ledger; anything else (e.g. figures/) is skipped."""
    return (path / META_FILE).is_file() and (path / LEDGER_FILE).is_file()


def load_run(run_dir: str | Path) -> RunData:
    """Load one run folder written by ``world/experiment.py``.

    Raises:
        FileNotFoundError: If the folder lacks ``meta.json``, ``config.yaml`` or the ledger.
    """
    run_dir = Path(run_dir)
    meta = read_meta(run_dir)
    name, group = _name_and_group(run_dir, meta)
    return RunData(
        path=run_dir,
        name=name,
        group=group,
        seed=int(meta["seed"]),
        commit=str(meta["commit"]),
        dirty=bool(meta["dirty"]),
        boards=tuple(read_ledger(run_dir)),
    )


def _name_and_group(run_dir: Path, meta: dict) -> tuple[str, str]:
    """World name and seed group, read without the ledger so filtering stays cheap."""
    name = str(OmegaConf.load(run_dir / CONFIG_FILE).name)
    group = f"{run_dir.parent.name}/{meta['run'].rsplit('_', 1)[0]}" if "run" in meta else name
    return name, group


def _run_dirs(runs_dir: Path) -> Iterator[Path]:
    """Run folders in ``runs_dir`` and one level down (batches), in name order."""
    for path in sorted(p for p in runs_dir.iterdir() if p.is_dir()):
        if is_run_dir(path):
            yield path
        else:
            yield from (p for p in sorted(path.iterdir()) if p.is_dir() and is_run_dir(p))


def find_runs(runs_dir: str | Path, names: Sequence[str] = ()) -> list[RunData]:
    """Load every finished run in ``runs_dir`` (a batch, or ``runs/`` with its batches).

    Args:
        runs_dir: A batch folder, or the parent of batch folders.
        names: Keep only runs whose world name, group, or group without its batch
            (``micro_rules_100st``) is listed; empty keeps all.

    Returns:
        The loaded runs; empty if none match. Runs that did not finish are skipped.
    """
    runs = []
    for path in _run_dirs(Path(runs_dir)):
        meta = read_meta(path)
        if meta["status"] != COMPLETE:
            logger.warning(
                "%s is %s, not complete (crash or Ctrl-C); skipped", path, meta["status"]
            )
            continue
        name, group = _name_and_group(path, meta)
        if names and not {name, group, group.rsplit("/", 1)[-1]} & set(names):
            continue  # before load_run: reading every ledger under runs/ is the slow part
        run = load_run(path)
        if run.dirty:
            logger.warning("%s ran from uncommitted code; its commit hash is not the code", path)
        runs.append(run)
    return runs


def group_by_name(runs: Sequence[RunData]) -> dict[str, list[RunData]]:
    """Group runs into setups (same group, different seeds), keeping input order."""
    groups: dict[str, list[RunData]] = {}
    for run in runs:
        groups.setdefault(run.group, []).append(run)
    return groups
