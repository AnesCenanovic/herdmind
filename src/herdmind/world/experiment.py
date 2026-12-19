"""Run one world end to end, so scripts stay thin and the multi-seed runner can reuse it."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from herdmind.brains.registry import brain_record, brain_usage, make_brains
from herdmind.common.run import FAILED, finish_run, run_name, start_run
from herdmind.world.describe import describe_world
from herdmind.world.ledger import TERRAIN_FILE, terrain
from herdmind.world.log import BRIEFINGS_FILE, RunLog, export_decisions
from herdmind.world.model import WorldModel
from herdmind.world.patch import apply_overrides, patch_record
from herdmind.world.scenario import Scenario
from herdmind.world.spec import WorldSpec

logger = logging.getLogger(__name__)


def run_experiment(
    spec: WorldSpec,
    batch_dir: str | Path,
    overrides: Mapping[str, Any] | None = None,
    variant: str = "",
    scenario: Scenario | None = None,
) -> Path:
    """Run ``spec`` with ``overrides`` merged last into ``batch_dir`` and return its folder.

    The folder is named by ``common.run.run_name``. The overrides are recorded in
    meta.json next to the patch version, so the run says whether it used the shared
    numbers, and ``variant`` puts that in the folder name too. A ``scenario`` is the
    run's variant, under its own name, and is recorded in full in meta.json.

    Raises:
        ValueError: If there are overrides but no ``variant`` name to show them by, if a
            scenario is combined with either, or if the run ends before one of its events.
    """
    overrides = overrides or {}
    if overrides and not variant:
        raise ValueError("a run with overrides needs a variant name, or it reads as current-patch")
    if scenario:
        # One name in the folder must say one thing: which numbers, or which events.
        if overrides or variant:
            raise ValueError("a scenario runs on the current patch, without overrides or a variant")
        scenario.check_fits(spec)  # before any folder exists
        variant = scenario.name
    spec = apply_overrides(spec, overrides)
    choices = spec.brain_choices()
    brains = make_brains(choices)
    name = run_name(spec.name, choices, spec.steps, spec.seed, spec.world_seed, variant)
    meta = {
        "world": spec.name,
        "variant": variant,
        "steps": spec.steps,
        "seed": spec.seed,
        "world_seed": spec.world_seed,
        "brains": {s: brain_record(b) for s, b in brains.items()},
        "patch": patch_record(overrides),
        "scenario": asdict(scenario) if scenario else None,
    }
    run_dir = start_run(spec, batch_dir, name, meta)
    about = "\n".join([describe_world(spec), *(scenario.describe() if scenario else [])])
    (run_dir / "world.txt").write_text(about + "\n", encoding="utf-8")
    world = None
    try:
        with RunLog(run_dir) as log:
            world = WorldModel(spec, brains, log, scenario)
            (run_dir / BRIEFINGS_FILE).write_text(
                json.dumps(world.briefings, indent=2), encoding="utf-8"
            )
            if rows := terrain(world):
                (run_dir / TERRAIN_FILE).write_text(json.dumps(rows), encoding="utf-8")
            for _ in range(spec.steps):
                world.step()
        export_decisions(run_dir, spec.name, spec.world_seed, spec.seed, variant)
    except BaseException:
        # Also after a crash or Ctrl-C: the finished steps are still training data. A
        # failing export (perhaps the original error) must not hide it or skip the status.
        try:
            export_decisions(run_dir, spec.name, spec.world_seed, spec.seed, variant)
        except Exception:
            logger.exception("%s: could not export the decisions of the failed run", run_dir)
        finish_run(run_dir, FAILED, **_closing(world, brains))
        raise
    finish_run(run_dir, **_closing(world, brains))
    return run_dir


def _closing(world: WorldModel | None, brains: Mapping[str, object]) -> dict[str, object]:
    """What meta.json learns only at the end: steps actually run and what the brains used."""
    return {"steps_done": world.step_no if world else 0, "usage": brain_usage(brains)}
