"""Option-position bias of the brains in finished runs, read from their decision logs.

Brains see options in a freshly shuffled order every query (CLAUDE.md: decision models
have first-option bias). ``metrics.position_excess`` says how much more than chance a slot
gets; this module averages it per run and species, then reports mean ± std over runs.
"""

from __future__ import annotations

import logging
import math
import statistics
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from herdmind.common.config import MIN_SEEDS
from herdmind.eval.metrics import position_excess
from herdmind.world.log import DECISIONS_FILE, read_decisions

logger = logging.getLogger(__name__)

SLOTS = {"first": 0, "last": -1}  # which slots the table reports, by name


def run_position_bias(run_dir: str | Path) -> dict[tuple[str, str], float]:
    """Mean position excess of one run's decisions, per species and reported slot.

    Args:
        run_dir: A run folder with a ``decisions.jsonl``.

    Returns:
        ``{(species, slot name): mean excess}`` with slot names from ``SLOTS``; ``{}`` for a
        run with no decisions.
    """
    by_species: dict[str, list[tuple[float, ...]]] = defaultdict(list)
    for rec in read_decisions(Path(run_dir) / DECISIONS_FILE):
        by_species[rec["species"]].append(tuple(rec["probs"]))
    return {
        (species, name): float(np.mean(position_excess(rows, slot)))
        for species, rows in sorted(by_species.items())
        for name, slot in SLOTS.items()
    }


def position_bias_table(run_dirs: Sequence[str | Path]) -> str:
    """A Markdown table of mean ± std over the runs (seeds of one setup), with its definition.

    Args:
        run_dirs: Run folders, the seeds of one setup.

    Returns:
        The table; 0 means no position bias, and positive means a slot gets more than ``1/K``.
    """
    if len(run_dirs) < MIN_SEEDS:
        logger.warning("%d runs: a lead, not a finding (want >= %d)", len(run_dirs), MIN_SEEDS)
    per_key: dict[tuple[str, str], list[float]] = defaultdict(list)
    for d in run_dirs:
        for key, value in run_position_bias(d).items():
            per_key[key].append(value)
    rows = []
    for (species, name), vals in sorted(per_key.items()):
        std = statistics.stdev(vals) if len(vals) > 1 else math.nan
        rows.append(
            f"| {species} | {name} | {statistics.mean(vals):+.4f} ± {std:.4f} | {len(vals)} |"
        )
    definition = (
        "definition: per decision p(option shown in that slot) - 1/K, mean per run, then "
        "mean ± std over runs; 0 = order-blind (options are shuffled before every query); "
        "no ground-truth label"
    )
    header = ["| species | slot | excess mean ± std | runs |", "|---|---|---|---|"]
    return "\n".join([definition, "", *header, *rows])
