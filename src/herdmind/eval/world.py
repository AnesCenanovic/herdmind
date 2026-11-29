"""World and emergence metrics: what a finished run's populations did, read from its folder.

Decision metrics live in ``eval/metrics.py``; these describe the world. They are
reported, never tuned for: balance aims at viable worlds, not at a behaviour.

The clustering metrics (cohesion, ``pack_ratio``) compare against animals placed
uniformly at random on the same torus, so 1.0 means "no more grouped than chance".
Both use one radius, the world's ``laws.pack_radius``, so they read together.
Births put a child on its parent's cell, so a breeding population reads a little above
1.0 under any brain: compare a brain against the random brain on the same world.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from herdmind.common.config import load_config
from herdmind.world.ledger import AnimalState, BoardState, read_ledger
from herdmind.world.log import EventRecord, read_events
from herdmind.world.spec import SPECIES, WorldSpec

CONFIG_FILE = "config.yaml"  # written by common/run.py next to the ledger
# Metric definitions (not world or brain numbers); metrics_table prints them with results.
PEAK_RISE = 0.2  # a peak must rise and fall by this share of the series' highest value
MAX_LAG = 50  # steps searched for the wolf-follows-sheep lag
MIN_CYCLE_PEAKS = 2  # lag and r are reported only when both species peak this often
FLAT = 1e-9  # a detrended window spanning less than this is flat (rounding noise only)


def extinction_step(boards: Sequence[BoardState], species: str) -> int:
    """First step with no ``species`` left; the last step if it never dies out (censored)."""
    return next((b.step for b in boards if b.count(species) == 0), boards[-1].step)


def coexistence_steps(boards: Sequence[BoardState]) -> int:
    """Steps until the first species dies out; the last step if both survive (censored)."""
    return min(extinction_step(boards, s) for s in SPECIES)


def count_peaks(series: Sequence[float], rise_frac: float = PEAK_RISE) -> int:
    """Population peaks, counted with hysteresis so small wobbles are not peaks.

    Args:
        series: Head counts, one per step.
        rise_frac: A peak must rise and then fall by this share of the series' maximum
            (at least 1 head).

    Returns:
        The number of peaks. The start of the series is never one: a peak needs a rise
        before it.
    """
    if not series:
        return 0
    rise = max(1.0, rise_frac * max(series))
    peaks, climbing, extreme = 0, False, series[0]
    for v in series[1:]:
        if climbing:
            if v <= extreme - rise:
                peaks, climbing, extreme = peaks + 1, False, v
            else:
                extreme = max(extreme, v)
        elif v >= extreme + rise:
            climbing, extreme = True, v
        else:
            extreme = min(extreme, v)
    return peaks


def predator_lag(
    sheep: Sequence[float], wolves: Sequence[float], max_lag: int = MAX_LAG
) -> tuple[float, float]:
    """The lag at which the wolf count best follows the sheep count.

    In a predator–prey cycle wolves peak after sheep: the best lag is positive with a
    positive r. Each series loses its straight-line trend first, since two populations
    that merely both decline would otherwise correlate at every lag. r is the best of
    up to ``max_lag + 1`` lags, so it is biased upward: read it only alongside peaks
    (``world_metrics`` reports it only for cycling runs).

    Args:
        sheep: Sheep head counts per step.
        wolves: Wolf head counts for the same steps.
        max_lag: Largest lag tried; every lag keeps at least 3 overlapping steps.

    Returns:
        (lag in steps, Pearson r), or (NaN, NaN) if no lag has a defined correlation.
    """
    sheep, wolves = _detrend(sheep), _detrend(wolves)
    lag, best = math.nan, math.nan
    for k in range(min(max_lag, len(sheep) - 3) + 1):
        x, y = sheep[: len(sheep) - k], wolves[k:]
        if np.ptp(x) < FLAT or np.ptp(y) < FLAT:  # a flat window: r is undefined
            continue
        r = statistics.correlation(x, y)
        if math.isnan(best) or r > best:
            lag, best = float(k), r
    return lag, best


def _detrend(series: Sequence[float]) -> list[float]:
    """The series minus its least-squares straight line (unchanged under 2 points)."""
    if len(series) < 2:
        return list(series)
    t = np.arange(len(series))
    slope, intercept = np.polyfit(t, series, 1)
    return list(np.asarray(series, dtype=float) - (slope * t + intercept))


def _grid(board: BoardState) -> tuple[int, int]:
    return len(board.regrow[0]), len(board.regrow)


def _random_share(radius: int, width: int, height: int) -> float:
    """Chance that an animal placed uniformly at random lands within ``radius`` of a cell."""
    side = 2 * radius + 1
    return min(side, width) * min(side, height) / (width * height)


def _near_counts(group: Sequence[AnimalState], width: int, height: int, radius: int) -> np.ndarray:
    """For each animal, how many others of ``group`` are within ``radius`` (Chebyshev, torus)."""
    xy = np.array([(a.x, a.y) for a in group])
    d = np.abs(xy[:, None, :] - xy[None, :, :])
    d = np.minimum(d, np.array([width, height]) - d)  # the short way round the torus
    return (d.max(axis=2) <= radius).sum(axis=1) - 1  # minus the animal itself


def cohesion(board: BoardState, species: str, radius: int) -> float:
    """Mean same-species neighbours within ``radius`` on one board, over random placement.

    Args:
        board: One step's board.
        species: Whose neighbours to count.
        radius: Chebyshev radius on the torus.

    Returns:
        The ratio (1.0 = as grouped as chance), or NaN with fewer than 2 animals.
    """
    group = [a for a in board.animals if a.species == species]
    if len(group) < 2:
        return math.nan
    width, height = _grid(board)
    observed = float(_near_counts(group, width, height, radius).mean())
    return observed / ((len(group) - 1) * _random_share(radius, width, height))


def mean_cohesion(boards: Sequence[BoardState], species: str, radius: int) -> float:
    """``cohesion`` pooled over all steps: neighbour pairs seen over pairs expected at random.

    Pooled, not a mean of per-step ratios: two adjacent survivors would read ~40x random
    and swamp the steps with a real population.

    Args:
        boards: Every step's board.
        species: Whose neighbours to count.
        radius: Chebyshev radius on the torus.

    Returns:
        The pooled ratio, or NaN if no step has 2 animals of ``species``.
    """
    observed = expected = 0.0
    for b in boards:
        group = [a for a in b.animals if a.species == species]
        if len(group) >= 2:
            width, height = _grid(b)
            observed += float(_near_counts(group, width, height, radius).sum())
            expected += len(group) * (len(group) - 1) * _random_share(radius, width, height)
    return observed / expected if expected else math.nan


def pack_kills(
    boards: Sequence[BoardState], events: Sequence[EventRecord], radius: int
) -> list[tuple[int, int]]:
    """The company each wolf kill was made in, rebuilt from the ledger and the events.

    The kill cell is the killer's cell on the board after that step (wolves do not move
    after hunting). Wolves born that step are left out, since a child appears on its
    parent's cell. Company is read after upkeep, so a wolf that starved or fell ill
    that same step is missing from it: packs are slightly undercounted.

    Args:
        boards: Every step's board.
        events: The run's births and deaths.
        radius: Chebyshev radius around the kill cell (the world's ``pack_radius``).

    Returns:
        One (wolves within ``radius``, killer included; wolves on the board) per kill.
    """
    by_step = {b.step: b for b in boards}
    out = []
    for e in events:
        after, before = by_step.get(e.step), by_step.get(e.step - 1)
        if e.cause != "eaten" or after is None or before is None:
            continue
        alive_before = {a.agent_id for a in before.animals}
        wolves = [a for a in after.animals if a.species == "wolf" and a.agent_id in alive_before]
        idx = next((i for i, a in enumerate(wolves) if a.agent_id == e.other_id), None)
        if idx is None:  # shortcut: a killer that died later that step is skipped; rare
            continue
        width, height = _grid(after)
        out.append((int(_near_counts(wolves, width, height, radius)[idx]) + 1, len(wolves)))
    return out


def pack_summary(
    kills: Sequence[tuple[int, int]], width: int, height: int, radius: int
) -> dict[str, float]:
    """How much company wolves kill in, against the other wolves standing at random.

    Args:
        kills: ``pack_kills`` output.
        width: Grid width.
        height: Grid height.
        radius: The radius ``kills`` was counted with.

    Returns:
        ``pack_kill_share`` (kills with ≥2 wolves near), ``wolves_per_kill`` and
        ``pack_ratio`` (extra wolves seen over extra wolves expected); NaN without kills,
        and ``pack_ratio`` NaN without other wolves.
    """
    if not kills:
        return {"pack_kill_share": math.nan, "wolves_per_kill": math.nan, "pack_ratio": math.nan}
    share = _random_share(radius, width, height)
    expected = sum((total - 1) * share for _, total in kills)
    return {
        "pack_kill_share": sum(near >= 2 for near, _ in kills) / len(kills),
        "wolves_per_kill": statistics.mean(near for near, _ in kills),
        "pack_ratio": sum(near - 1 for near, _ in kills) / expected if expected else math.nan,
    }


def world_metrics(
    boards: Sequence[BoardState], events: Sequence[EventRecord], spec: WorldSpec
) -> dict[str, float]:
    """Every world metric of one run, flat, so runs aggregate key by key.

    Args:
        boards: Every step's board (step 0 first).
        events: The run's births and deaths.
        spec: The world the run used; gives the clustering radius.

    Returns:
        Metric name to value; NaN where a metric is undefined for this run. Cycle
        metrics use only the steps both species are alive.
    """
    both = [b for b in boards if all(b.count(s) for s in SPECIES)]
    width, height = _grid(boards[0])
    radius = spec.laws.pack_radius
    kills = pack_kills(boards, events, radius)
    out: dict[str, float] = {"radius": radius, "coexistence_steps": coexistence_steps(boards)}
    for s in SPECIES:
        out[f"{s}_extinction_step"] = extinction_step(boards, s)
        out[f"{s}_peaks"] = count_peaks([b.count(s) for b in both])
        out[f"{s}_cohesion"] = mean_cohesion(boards, s, radius)
    lag, r = math.nan, math.nan
    if min(out[f"{s}_peaks"] for s in SPECIES) >= MIN_CYCLE_PEAKS:
        lag, r = predator_lag([b.count("sheep") for b in both], [b.count("wolf") for b in both])
    out |= {"predator_lag": lag, "predator_lag_r": r, "kills": len(kills)}
    return out | pack_summary(kills, width, height, radius)


def run_metrics(run_dir: str | Path) -> dict[str, float]:
    """``world_metrics`` of one run folder, from its ledger, events and config."""
    spec = load_config(Path(run_dir) / CONFIG_FILE, WorldSpec)
    return world_metrics(read_ledger(run_dir), read_events(run_dir), spec)


def aggregate(rows: Sequence[Mapping[str, float]]) -> dict[str, tuple[float, float, int]]:
    """Mean, sample std and count of each metric over runs, skipping NaN (undefined) values.

    Args:
        rows: One ``world_metrics`` dict per run, all with the same keys.

    Returns:
        Metric name to (mean, std, runs counted); std is NaN under 2 values, mean NaN
        with none. Empty for no rows.
    """
    out = {}
    for k in rows[0] if rows else ():
        vals = [r[k] for r in rows if not math.isnan(r[k])]
        mean = statistics.mean(vals) if vals else math.nan
        out[k] = (mean, statistics.stdev(vals) if len(vals) > 1 else math.nan, len(vals))
    return out


def metrics_table(run_dirs: Sequence[str | Path]) -> str:
    """A Markdown table of mean ± std over the runs (seeds of one setup), with its definitions."""
    rows = [
        f"| {k} | {m:.2f} ± {s:.2f} | {n} |"
        for k, (m, s, n) in aggregate([run_metrics(d) for d in run_dirs]).items()
    ]
    definitions = (
        f"definitions: peak rise {PEAK_RISE:.0%} of max, lag <= {MAX_LAG} steps, "
        f"lag only with >= {MIN_CYCLE_PEAKS} peaks per species, radius from laws.pack_radius"
    )
    return "\n".join([definitions, "", "| metric | mean ± std | runs |", "|---|---|---|", *rows])
