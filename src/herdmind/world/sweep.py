"""Run one world over several seeds and summarise its populations as mean ± std.

A thin piece of the multi-seed runner (backlog item 19): enough for balance work,
which needs ≥5 seeds per claim. The summary counts heads and events; it is not a
calibration metric (those live in ``eval/metrics.py``).
"""

from __future__ import annotations

import logging
import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from herdmind.common.config import MIN_SEEDS
from herdmind.common.run import read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import read_ledger
from herdmind.world.log import read_events
from herdmind.world.scenario import Scenario
from herdmind.world.spec import WorldSpec

logger = logging.getLogger(__name__)


def run_sweep(
    spec: WorldSpec,
    seeds: Sequence[int],
    batch_dir: str | Path,
    overrides: Mapping[str, Any] | None = None,
    variant: str = "",
    scenario: Scenario | None = None,
) -> list[Path]:
    """Run ``spec`` once per seed into ``batch_dir``, with ``seed`` and ``world_seed`` both set.

    Both seeds move together so each run has a different map as well as different
    luck; a balance claim should not rest on one layout.
    """
    if len(seeds) < MIN_SEEDS:
        logger.warning("%d seeds: a lead, not a finding (want >= %d)", len(seeds), MIN_SEEDS)
    return [
        run_experiment(replace(spec, seed=s, world_seed=s), batch_dir, overrides, variant, scenario)
        for s in seeds
    ]


def run_summary(run_dir: str | Path) -> dict[str, float]:
    """Headline population numbers of one run folder, from its ledger and events."""
    boards = read_ledger(run_dir)
    events = [e for e in read_events(run_dir) if e.step > 0]  # step 0 = initial animals
    out: dict[str, float] = {}
    for sp in ("sheep", "wolf"):
        heads = [b.count(sp) for b in boards]
        out[f"{sp}_end"] = heads[-1]
        out[f"{sp}_min"] = min(heads)
        out[f"{sp}_peak"] = max(heads)
        out[f"{sp}_extinct"] = float(heads[-1] == 0)
        out[f"{sp}_births"] = sum(e.species == sp and e.kind == "birth" for e in events)
        # From a scenario; kept apart from births because it lifts the peak and end counts.
        out[f"{sp}_arrivals"] = sum(e.species == sp and e.kind == "arrival" for e in events)
        for cause in ("starved", "eaten", "disease"):
            out[f"{sp}_{cause}"] = sum(
                e.species == sp and e.kind == "death" and e.cause == cause for e in events
            )
    return out


def aggregate(summaries: Sequence[Mapping[str, float]]) -> dict[str, tuple[float, float]]:
    """Mean and sample std of each summary key across runs; std is NaN for one run."""
    out = {}
    for k in summaries[0]:
        values = [s[k] for s in summaries]
        std = statistics.stdev(values) if len(values) > 1 else math.nan
        out[k] = (statistics.mean(values), std)
    return out


def format_table(stats: Mapping[str, tuple[float, float]]) -> str:
    """A Markdown table of ``aggregate`` output, ready for the run or balance log."""
    rows = [f"| {k} | {m:.1f} ± {s:.1f} |" for k, (m, s) in stats.items()]
    return "\n".join(["| stat | mean ± std |", "|---|---|", *rows])


def sweep_report(run_dirs: Sequence[str | Path]) -> str:
    """What a run-log entry needs: world, patch, brains, seeds, folders and the stats table.

    Read back from the run folders' meta.json, so the report states what actually ran.
    """
    metas = [read_meta(d) for d in run_dirs]
    patch = metas[0].get("patch", {})
    brains = ", ".join(
        f"{sp}={b['model_version']}/{b['profile']}@{b['params_hash']}"
        for sp, b in metas[0]["brains"].items()
    )
    world = metas[0].get("world", "unknown")
    variant = metas[0].get("variant") or "none (current patch)"
    usage = {}
    for m in metas:
        for key, u in m.get("usage", {}).items():
            total = usage.setdefault(key, {})
            for k, v in u.items():
                total[k] = total.get(k, 0) + v
    scenario = metas[0].get("scenario")
    lines = [
        f"world: {world}  variant: {variant}  steps: {metas[0].get('steps', '?')}",
        f"patch: {patch.get('version', 'unknown')}  overrides: {patch.get('overrides') or 'none'}",
        *([f"scenario: {scenario['name']} ({scenario['about']})"] if scenario else []),
        f"brains: {brains}",
        f"seeds: {[m['seed'] for m in metas]}  dirty: {any(m['dirty'] for m in metas)}"
        + ("" if len(metas) >= MIN_SEEDS else f"  (fewer than {MIN_SEEDS} seeds: a lead only)"),
        "runs: " + ", ".join(Path(d).name for d in run_dirs),
        *(f"usage {k}: {v}" for k, v in usage.items()),
        "",
        format_table(aggregate([run_summary(d) for d in run_dirs])),
    ]
    return "\n".join(lines)
