"""Run the LoRA pilot: ``python scripts/pilot_lora.py configs/train/pilot-lora.yaml``.

Writes into the batch ``runs/<yyyymmdd>-distill-<name>/`` (``--batch`` to change it).
Needs the ``train`` extra (``pip install -e ".[train]"``) and, realistically, a GPU.
"""

from __future__ import annotations

import argparse
import logging

from herdmind.common.config import load_config
from herdmind.common.run import cli_command, open_batch
from herdmind.distill.pilot import PilotConfig, run_pilot


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config")
    p.add_argument("--batch", metavar="PURPOSE-SLUG", help="default: distill-<config name>")
    p.add_argument("--why", default="LoRA pilot: training time and memory on this machine")
    p.add_argument("--runs-dir", default="runs")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = load_config(args.config, PilotConfig)
    batch = open_batch(args.runs_dir, args.batch or f"distill-{cfg.name}", args.why, cli_command())
    logging.getLogger(__name__).info("wrote %s", run_pilot(cfg, batch))


if __name__ == "__main__":
    main()
