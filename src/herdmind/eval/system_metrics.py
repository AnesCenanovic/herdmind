"""System metrics: what a run's brains cost in time and money, read from its folder.

The research question is whether the student keeps the teacher's behaviour at a
fraction of the cost and latency, so these numbers sit next to the decision and
world metrics. They come from ``decisions.jsonl`` (one ``latency_s`` and ``cached`` per
decision) and ``meta.json`` (wall-clock ``duration_s`` and the brains' ``usage``).

What ``latency_s`` measures is each brain's own clock: for ``jev`` the round trip of
the request that answered the decision, for ``decider`` its batch's time divided by
the batch size; ``rules`` and ``random`` are not timed and report 0. Compare brains
by these, not by throughput: throughput is per run and includes the world's own work.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from herdmind.common.run import read_meta
from herdmind.eval.world_metrics import aggregate
from herdmind.world.log import DECISIONS_FILE, read_decisions

PER_DECISIONS = 1000  # cost is reported per this many decisions
PERCENTILES = (50, 95)  # latency percentiles, numpy's default linear interpolation


def latency_percentile(latencies: Sequence[float], q: float) -> float:
    """The ``q``-th percentile of the latencies (linear interpolation); NaN for none."""
    return float(np.percentile(latencies, q)) if len(latencies) else math.nan


def brain_cost(usage: Mapping[str, Mapping[str, object]], brain: str) -> float:
    """Dollars a brain spent in a run, summed over its profiles; NaN if it reports none.

    Args:
        usage: ``meta.json``'s ``usage``, keyed ``<brain>/<profile>``.
        brain: The brain's name, as in the decision records.

    Returns:
        Total ``cost_usd``. A brain that counts no cost (rules, random, decider) gets NaN,
        not 0: running locally is not free, it is just not counted in dollars.
    """
    costs = [
        float(u["cost_usd"])
        for key, u in usage.items()
        if key.split("/", 1)[0] == brain and "cost_usd" in u
    ]
    return sum(costs) if costs else math.nan


def system_metrics(
    decisions: Sequence[Mapping], duration_s: float, usage: Mapping[str, Mapping[str, object]]
) -> dict[str, float]:
    """Per-brain cost and speed of one run, plus the run's throughput.

    Args:
        decisions: The run's decision records (``brain``, ``latency_s``, ``cached``).
        duration_s: The run's wall-clock time from ``meta.json``.
        usage: ``meta.json``'s ``usage``, keyed ``<brain>/<profile>``.

    Returns:
        ``decisions`` and ``decisions_per_s`` for the run (world time included), then for
        each brain ``<brain>:decisions``, ``<brain>:latency_p50_s`` and ``<brain>:latency_p95_s``
        (over uncached decisions only; NaN if all were cached), ``<brain>:cache_hit_rate``
        (share of its decisions answered from cache) and ``<brain>:usd_per_1k`` (the run's
        counted cost over all its decisions, cached ones included, so a cache lowers it;
        NaN when the brain counts no cost).
    """
    out = {
        "decisions": float(len(decisions)),
        "decisions_per_s": len(decisions) / duration_s if duration_s > 0 else math.nan,
    }
    for brain in sorted({d["brain"] for d in decisions}):
        mine = [d for d in decisions if d["brain"] == brain]
        # A cache hit is a disk lookup, not the brain's latency: leave it out.
        latencies = [float(d["latency_s"]) for d in mine if not d["cached"]]
        out[f"{brain}:decisions"] = float(len(mine))
        for q in PERCENTILES:
            out[f"{brain}:latency_p{q}_s"] = latency_percentile(latencies, q)
        out[f"{brain}:cache_hit_rate"] = sum(bool(d["cached"]) for d in mine) / len(mine)
        out[f"{brain}:usd_per_1k"] = brain_cost(usage, brain) / len(mine) * PER_DECISIONS
    return out


def run_system_metrics(run_dir: str | Path) -> dict[str, float]:
    """``system_metrics`` of one run folder.

    Raises:
        KeyError: If ``meta.json`` has no ``duration_s`` (a run that never finished).
    """
    run_dir = Path(run_dir)
    meta = read_meta(run_dir)
    decisions = list(read_decisions(run_dir / DECISIONS_FILE))
    return system_metrics(decisions, float(meta["duration_s"]), meta.get("usage", {}))


def system_table(run_dirs: Sequence[str | Path]) -> str:
    """A Markdown table of mean ± std over the runs (seeds of one setup), with its definitions."""
    rows = [
        f"| {k} | {m:.6g} ± {s:.3g} | {n} |"
        for k, (m, s, n) in aggregate([run_system_metrics(d) for d in run_dirs]).items()
    ]
    definitions = (
        f"definitions: latency = each brain's own clock per uncached decision (p{PERCENTILES[0]}, "
        f"p{PERCENTILES[1]}); decisions_per_s = decisions / run wall clock, world included; "
        f"usd_per_1k = counted cost per {PER_DECISIONS} decisions, cached ones included, "
        "nan if the brain counts none"
    )
    return "\n".join([definitions, "", "| metric | mean ± std | runs |", "|---|---|---|", *rows])
