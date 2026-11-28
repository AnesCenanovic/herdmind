"""Run one world declaration: ``uv run python scripts/run_world.py configs/micro.yaml``.

Your ``configs/local/overrides.yaml`` entry for the world, if any, is merged last
and recorded in the run's meta.json.
"""

from __future__ import annotations

import logging
import sys

from herdmind.common.config import load_config
from herdmind.world.experiment import run_experiment
from herdmind.world.patch import load_overrides
from herdmind.world.spec import WorldSpec


def main(path: str) -> None:
    logging.basicConfig(level=logging.INFO)
    spec = load_config(path, WorldSpec)
    run_dir = run_experiment(spec, overrides=load_overrides(spec.name))
    logging.getLogger(__name__).info("wrote %s", run_dir)


if __name__ == "__main__":
    main(sys.argv[1])
