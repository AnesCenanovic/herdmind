"""Build a distillation dataset: ``python scripts/build_dataset.py configs/train/dataset-jev.yaml``.

Reads the config's batches under ``--runs-dir`` and writes ``<out>/<name>/`` with
``train.parquet``, ``val.parquet``, ``card.json`` and ``data_card.md``.
"""

from __future__ import annotations

import argparse
import logging

from herdmind.common.config import load_config
from herdmind.distill.dataset import DatasetConfig, build_dataset


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config")
    p.add_argument("--runs-dir", default="runs")
    p.add_argument("--out", default="data/datasets", help="gitignored; one folder per dataset")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = load_config(args.config, DatasetConfig)
    logging.getLogger(__name__).info("wrote %s", build_dataset(cfg, args.runs_dir, args.out))


if __name__ == "__main__":
    main()
