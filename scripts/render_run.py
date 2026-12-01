"""Render a run as a replay: ``uv run python scripts/render_run.py runs/<batch>/<run>``."""

from __future__ import annotations

import logging
import sys

from herdmind.plots.replay import write_replay


def main(run_dir: str) -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger(__name__).info("wrote %s", write_replay(run_dir))


if __name__ == "__main__":
    main(sys.argv[1])
