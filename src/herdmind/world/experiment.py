"""Run one world end to end, so scripts stay thin and the multi-seed runner can reuse it."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from herdmind.brains.registry import brain_record, make_brains
from herdmind.common.run import start_run
from herdmind.world.describe import describe_world
from herdmind.world.log import RunLog, export_decisions
from herdmind.world.model import WorldModel
from herdmind.world.patch import apply_overrides, patch_record
from herdmind.world.spec import WorldSpec


def run_experiment(
    spec: WorldSpec, runs_dir: str | Path = "runs", overrides: Mapping[str, Any] | None = None
) -> Path:
    """Run ``spec`` with ``overrides`` merged last and return its run folder.

    The overrides are recorded in meta.json next to the patch version, so the run
    says whether it used the shared numbers.
    """
    overrides = overrides or {}
    spec = apply_overrides(spec, overrides)
    brains = make_brains(spec.brain_choices())
    versions = {s: brain_record(b) for s, b in brains.items()}
    run_dir = start_run(
        spec, spec.name, spec.seed, versions, runs_dir, patch=patch_record(overrides)
    )
    (run_dir / "world.txt").write_text(describe_world(spec) + "\n", encoding="utf-8")
    try:
        with RunLog(run_dir) as log:
            world = WorldModel(spec, brains, log)
            (run_dir / "briefings.json").write_text(json.dumps(world.briefings, indent=2))
            for _ in range(spec.steps):
                world.step()
    finally:
        # Also after a crash or Ctrl-C: the finished steps are still training data.
        export_decisions(run_dir, spec.name, spec.world_seed, spec.seed)
    return run_dir
