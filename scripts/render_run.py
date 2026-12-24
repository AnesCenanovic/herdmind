"""Render a run as a replay: ``uv run python scripts/render_run.py runs/<batch>/<run>``."""

from __future__ import annotations

import argparse
import logging

from herdmind.plots.replay import write_replay


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir", help="one run folder: runs/<batch>/<run>")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger(__name__).info("wrote %s", write_replay(args.run_dir))


if __name__ == "__main__":
    main()
