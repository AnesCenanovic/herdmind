"""Build figures from run folders: ``uv run python scripts/make_figures.py configs/figures/default.yaml``.

``--runs-dir runs/<batch>`` builds one batch's figures into ``runs/<batch>/figures/``.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

from herdmind.common.config import load_config
from herdmind.plots.figures import FiguresConfig, make_figures


def main() -> None:
    """Parse the config path and build the figures it lists."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", help="figures YAML, e.g. configs/figures/default.yaml")
    parser.add_argument("--runs-dir", help="a batch folder; overrides the config's runs_dir")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = load_config(args.config, FiguresConfig)
    make_figures(replace(cfg, runs_dir=args.runs_dir) if args.runs_dir else cfg)


if __name__ == "__main__":
    main()
