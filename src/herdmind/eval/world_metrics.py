"""World and emergence metrics: what a finished run's populations did, read from its folder.

Decision metrics live in ``eval/metrics.py``; these describe the world. They are
reported, never tuned for: balance aims at viable worlds, not at a behaviour. What each
metric means (peak size, lag window, burn-in, cycle gates) is set in
``configs/metrics/world.yaml``, never here.

The clustering metrics (cohesion, ``pack_ratio``) compare against animals placed
uniformly at random on the walkable cells of the same torus, so 1.0 means "no more
grouped than chance".
Both use one radius, the world's ``laws.pack_radius``, so they read together.
Births put a child on its parent's cell, so a breeding population reads a little above
1.0 under any brain: compare a brain against the random brain on the same world.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from omegaconf import OmegaConf

from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.world.ledger import ROCK, AnimalState, BoardState, read_ledger, read_terrain
from herdmind.world.log import EventRecord, read_events
from herdmind.world.perception import wrap_delta
from herdmind.world.spec import SPECIES

CONFIG_FILE = "config.yaml"  # written by common/run.py next to the ledger
METRICS_FILE = CONFIGS_DIR / "metrics" / "world.yaml"
FLAT = 1e-9  # a detrended window spanning less than this is flat (rounding noise only)


@dataclass(frozen=True)
class WorldMetricsConfig:
    """Metric definitions; ``configs/metrics/world.yaml`` holds the values."""

    peak_rise: float  # a peak must rise and fall by this share of the series' maximum
    max_lag: int  # steps searched for the wolf-follows-sheep lag
    min_cycle_peaks: int  # predator_lag is reported only when both species peak this often
    burn_in_frac: float  # leading share of steps left out of the cycle and herd metrics
    min_purity: float  # least share of spectral power in the dominant frequency
    min_cycles: int  # least number of full cycles in the window


def load_metrics_config(path: str | Path = METRICS_FILE) -> WorldMetricsConfig:
    """The committed metric definitions."""
    return load_config(path, WorldMetricsConfig)


def extinction_step(boards: Sequence[BoardState], species: str) -> int:
    """First step with no ``species`` left; the last step if it never dies out (censored)."""
    return next((b.step for b in boards if b.count(species) == 0), boards[-1].step)


def coexistence_steps(boards: Sequence[BoardState]) -> int:
    """Steps until the first species dies out; the last step if both survive (censored)."""
    return min(extinction_step(boards, s) for s in SPECIES)


def count_peaks(series: Sequence[float], rise_frac: float) -> int:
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
    sheep: Sequence[float], wolves: Sequence[float], max_lag: int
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


def _detrend(series: Sequence[float]) -> NDArray[np.float64]:
    """The series minus its least-squares straight line (unchanged under 2 points)."""
    x = np.asarray(series, dtype=float)
    if x.size < 2:
        return x
    t = np.arange(x.size)
    slope, intercept = np.polyfit(t, x, 1)
    return x - (slope * t + intercept)


def lotka_volterra_fit(sheep: Sequence[int], wolves: Sequence[int]) -> float:
    """How well per-capita growth follows the other species, as Lotka–Volterra predicts.

    Regresses each species' one-step growth rate on the other's head count and returns
    the mean R² of the two fits.

    Args:
        sheep: Sheep head counts per step.
        wolves: Wolf head counts for the same steps.

    Returns:
        Mean R² in (-inf, 1], or NaN with fewer than 3 steps where both are alive, or a
        growth rate that never changes.
    """
    s, w = np.asarray(sheep, dtype=float), np.asarray(wolves, dtype=float)
    if s.shape != w.shape or s.ndim != 1 or s.size < 4:
        return math.nan
    valid = (s[:-1] > 0.0) & (w[:-1] > 0.0)
    if int(np.sum(valid)) < 3:
        return math.nan
    s0, w0 = s[:-1][valid], w[:-1][valid]
    r2_s = _r2(w0, (s[1:][valid] - s0) / s0)
    r2_w = _r2(s0, (w[1:][valid] - w0) / w0)
    return math.nan if math.isnan(r2_s) or math.isnan(r2_w) else 0.5 * (r2_s + r2_w)


def _r2(x: NDArray[np.float64], y: NDArray[np.float64]) -> float:
    """R² of the least-squares line y ~ x; NaN when y is constant."""
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    if ss_tot <= FLAT:
        return math.nan
    design = np.column_stack([np.ones_like(x), x])
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    return 1.0 - float(np.sum((y - design @ coef) ** 2)) / ss_tot


def population_cycle_metrics(
    boards: Sequence[BoardState], cfg: WorldMetricsConfig
) -> tuple[float, float, int | None]:
    """Return ``(cycle_period, spectral_purity, cycle_lag)`` after burn-in.

    Both series are linearly detrended first: two populations that merely rise
    or fall together correlate strongly and put most FFT power in the lowest
    frequency, which would otherwise be reported as a cycle spanning the whole
    window. A period is reported only when the dominant frequency completes at
    least ``cfg.min_cycles`` cycles in the window and its spectral purity reaches
    ``cfg.min_purity``. The lag is reported only when a period is, and only if the
    best correlation over ``0 < lag < period`` is positive. Unlike ``predator_lag``
    it is searched within one period only, so the two can differ.

    Args:
        boards: Ledger snapshots of one run, in step order.
        cfg: Burn-in and the two cycle gates.

    Returns:
        ``(period, purity, lag)``; ``period`` is NaN and ``lag`` is None when
        no cycle passes both gates.
    """
    t0 = int(math.floor(cfg.burn_in_frac * len(boards)))
    s = np.array([b.count("sheep") for b in boards[t0:]], dtype=float)
    w = np.array([b.count("wolf") for b in boards[t0:]], dtype=float)
    m = s.size
    if m < 4:
        return math.nan, math.nan, None

    s_detrended = _detrend(s)
    if float(np.std(s_detrended)) <= FLAT:
        return math.nan, 0.0, None
    power = (np.abs(np.fft.rfft(s_detrended)[1:]) ** 2) / m
    total_power = float(np.sum(power))
    if total_power <= FLAT:
        return math.nan, 0.0, None

    k_star = int(np.argmax(power)) + 1
    purity = float(power[k_star - 1] / total_power)
    if purity < cfg.min_purity or k_star < cfg.min_cycles:
        return math.nan, purity, None
    period = float(m / k_star)

    w_detrended = _detrend(w)
    lag: int | None = None
    if float(np.std(w_detrended)) > FLAT:
        best_corr = 0.0
        for k in range(1, min(m // 2, int(round(period)) - 1) + 1):
            s_seg, w_seg = s_detrended[: m - k], w_detrended[k:]
            denom = float(np.linalg.norm(s_seg) * np.linalg.norm(w_seg))
            if denom > FLAT:
                corr = float(np.dot(s_seg, w_seg) / denom)
                if corr > best_corr:
                    best_corr, lag = corr, k
    return period, purity, lag


def _grid(board: BoardState) -> tuple[int, int]:
    return len(board.regrow[0]), len(board.regrow)


def _walkable(terrain: Sequence[str], width: int, height: int) -> int:
    """How many cells an animal can stand on."""
    return width * height - sum(row.count(ROCK) for row in terrain)


def _random_share(radius: int, width: int, height: int, terrain: Sequence[str] = ()) -> float:
    """Chance that two animals placed uniformly at random on walkable cells are within ``radius``.

    Rock only removes places to stand: distances ignore it, as the laws' neighbour counts do.
    """
    side = 2 * radius + 1
    if not terrain:
        return min(side, width) * min(side, height) / (width * height)
    free = np.array([[c != ROCK for c in row] for row in terrain], dtype=int)
    near = sum(
        np.roll(free, (dy, dx), (0, 1))
        for dy in {d % height for d in range(-radius, radius + 1)}
        for dx in {d % width for d in range(-radius, radius + 1)}
    )
    return float((near * free).sum()) / float(free.sum()) ** 2


def _near_counts(group: Sequence[AnimalState], width: int, height: int, radius: int) -> np.ndarray:
    """For each animal, how many others of ``group`` are within ``radius`` (Chebyshev, torus)."""
    x = np.array([a.x for a in group])
    y = np.array([a.y for a in group])
    dx = np.abs(wrap_delta(x[:, None], x[None, :], width))
    dy = np.abs(wrap_delta(y[:, None], y[None, :], height))
    return (np.maximum(dx, dy) <= radius).sum(axis=1) - 1  # minus the animal itself


def cohesion(board: BoardState, species: str, radius: int, terrain: Sequence[str] = ()) -> float:
    """Mean same-species neighbours within ``radius`` on one board, over random placement.

    Args:
        board: One step's board.
        species: Whose neighbours to count.
        radius: Chebyshev radius on the torus.
        terrain: The run's rock (``ledger.terrain``); empty without any.

    Returns:
        The ratio (1.0 = as grouped as chance), or NaN with fewer than 2 animals.
    """
    group = [a for a in board.animals if a.species == species]
    if len(group) < 2:
        return math.nan
    width, height = _grid(board)
    observed = float(_near_counts(group, width, height, radius).mean())
    return observed / ((len(group) - 1) * _random_share(radius, width, height, terrain))


def mean_cohesion(
    boards: Sequence[BoardState], species: str, radius: int, terrain: Sequence[str] = ()
) -> float:
    """``cohesion`` pooled over all steps: neighbour pairs seen over pairs expected at random.

    Pooled, not a mean of per-step ratios: two adjacent survivors would read ~40x random
    and swamp the steps with a real population.

    Args:
        boards: Every step's board.
        species: Whose neighbours to count.
        radius: Chebyshev radius on the torus.
        terrain: The run's rock (``ledger.terrain``); empty without any.

    Returns:
        The pooled ratio, or NaN if no step has 2 animals of ``species``.
    """
    observed = expected = 0.0
    share = _random_share(radius, *_grid(boards[0]), terrain) if boards else 0.0
    for b in boards:
        group = [a for a in b.animals if a.species == species]
        if len(group) >= 2:
            width, height = _grid(b)
            observed += float(_near_counts(group, width, height, radius).sum())
            expected += len(group) * (len(group) - 1) * share
    return observed / expected if expected else math.nan


def herd_alignment(
    boards: Sequence[BoardState], burn_in_frac: float, terrain: Sequence[str] = ()
) -> tuple[float, float]:
    """How much sheep move together and how close they stand, after burn-in.

    Args:
        boards: Every step's board, in step order.
        burn_in_frac: Leading share of steps left out.
        terrain: The run's rock (``ledger.terrain``); empty without any.

    Returns:
        ``(alignment, nnd)``: the mean Vicsek order of sheep headings between steps
        (1 = all move the same way, 0 = no common heading; a sheep that stays counts as
        heading nowhere), and the mean nearest-neighbour distance over the distance
        expected for random placement (below 1 = closer than chance). NaN where no
        step has 2 sheep.
    """
    burn_in = int(math.floor(burn_in_frac * len(boards)))
    orders: list[float] = []
    nnds: list[float] = []
    area = _walkable(terrain, *_grid(boards[0])) if boards else 0
    for prev, curr in zip(boards[:-1], boards[1:], strict=True):
        if curr.step < burn_in:
            continue
        sheep = [a for a in curr.animals if a.species == "sheep"]
        if len(sheep) < 2:
            continue
        width, height = _grid(curr)
        before = {a.agent_id: a for a in prev.animals if a.species == "sheep"}
        headings = []
        for s in sheep:
            p = before.get(s.agent_id)
            if p is not None:
                d = np.array([wrap_delta(p.x, s.x, width), wrap_delta(p.y, s.y, height)], float)
                norm = float(np.hypot(*d))
                headings.append(d / norm if norm else d)
        if len(headings) >= 2:
            orders.append(float(np.hypot(*np.sum(headings, axis=0))) / len(headings))
        x, y = np.array([a.x for a in sheep]), np.array([a.y for a in sheep])
        dist = np.hypot(
            wrap_delta(x[:, None], x[None, :], width), wrap_delta(y[:, None], y[None, :], height)
        ).astype(float)
        np.fill_diagonal(dist, np.inf)
        nnds.append(float(dist.min(axis=1).mean()) / (0.5 * math.sqrt(area / len(sheep))))
    return _mean(orders), _mean(nnds)


def _mean(values: Sequence[float]) -> float:
    return float(np.mean(values)) if values else math.nan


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
    kills: Sequence[tuple[int, int]],
    width: int,
    height: int,
    radius: int,
    terrain: Sequence[str] = (),
) -> dict[str, float]:
    """How much company wolves kill in, against the other wolves standing at random.

    Args:
        kills: ``pack_kills`` output.
        width: Grid width.
        height: Grid height.
        radius: The radius ``kills`` was counted with.
        terrain: The run's rock (``ledger.terrain``); empty without any.

    Returns:
        ``pack_kill_share`` (kills with ≥2 wolves near), ``wolves_per_kill`` and
        ``pack_ratio`` (extra wolves seen over extra wolves expected); NaN without kills,
        and ``pack_ratio`` NaN without other wolves.
    """
    if not kills:
        return {"pack_kill_share": math.nan, "wolves_per_kill": math.nan, "pack_ratio": math.nan}
    share = _random_share(radius, width, height, terrain)
    expected = sum((total - 1) * share for _, total in kills)
    return {
        "pack_kill_share": sum(near >= 2 for near, _ in kills) / len(kills),
        "wolves_per_kill": statistics.mean(near for near, _ in kills),
        "pack_ratio": sum(near - 1 for near, _ in kills) / expected if expected else math.nan,
    }


def world_metrics(
    boards: Sequence[BoardState],
    events: Sequence[EventRecord],
    radius: int,
    cfg: WorldMetricsConfig,
    terrain: Sequence[str] = (),
) -> dict[str, float]:
    """Every world metric of one run, flat, so runs aggregate key by key.

    Args:
        boards: Every step's board (step 0 first).
        events: The run's births and deaths.
        radius: Clustering radius, the run's ``laws.pack_radius``.
        cfg: The metric definitions.
        terrain: The run's rock (``ledger.terrain``); empty without any.

    Returns:
        Metric name to value; NaN where a metric is undefined for this run. Peaks and
        ``predator_lag`` use only the steps both species are alive.
    """
    both = [b for b in boards if all(b.count(s) for s in SPECIES)]
    width, height = _grid(boards[0])
    kills = pack_kills(boards, events, radius)
    out: dict[str, float] = {"radius": radius, "coexistence_steps": coexistence_steps(boards)}
    for s in SPECIES:
        out[f"{s}_extinction_step"] = extinction_step(boards, s)
        out[f"{s}_peaks"] = count_peaks([b.count(s) for b in both], cfg.peak_rise)
        out[f"{s}_cohesion"] = mean_cohesion(boards, s, radius, terrain)
    lag, r = math.nan, math.nan
    if min(out[f"{s}_peaks"] for s in SPECIES) >= cfg.min_cycle_peaks:
        sheep, wolves = [b.count("sheep") for b in both], [b.count("wolf") for b in both]
        lag, r = predator_lag(sheep, wolves, cfg.max_lag)
    period, purity, cycle_lag = population_cycle_metrics(boards, cfg)
    alignment, nnd = herd_alignment(boards, cfg.burn_in_frac, terrain)
    out |= {
        "predator_lag": lag,
        "predator_lag_r": r,
        "cycle_period": period,
        "spectral_purity": purity,
        "cycle_lag": math.nan if cycle_lag is None else float(cycle_lag),
        "lv_r2": lotka_volterra_fit(
            [b.count("sheep") for b in boards], [b.count("wolf") for b in boards]
        ),
        "sheep_alignment": alignment,
        "sheep_nnd": nnd,
        "kills": len(kills),
    }
    return out | pack_summary(kills, width, height, radius, terrain)


def run_metrics(run_dir: str | Path, cfg: WorldMetricsConfig) -> dict[str, float]:
    """``world_metrics`` of one run folder, from its ledger, events and config."""
    # Raw YAML, not WorldSpec: a run from an older patch has fields today's spec dropped.
    radius = int(OmegaConf.load(Path(run_dir) / CONFIG_FILE).laws.pack_radius)
    return world_metrics(
        read_ledger(run_dir), read_events(run_dir), radius, cfg, read_terrain(run_dir)
    )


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


def metrics_table(run_dirs: Sequence[str | Path], cfg: WorldMetricsConfig | None = None) -> str:
    """A Markdown table of mean ± std over the runs (seeds of one setup), with its definitions.

    Args:
        run_dirs: Run folders, the seeds of one setup.
        cfg: Metric definitions; the committed ``configs/metrics/world.yaml`` when None.
    """
    cfg = cfg or load_metrics_config()
    rows = [
        f"| {k} | {m:.2f} ± {s:.2f} | {n} |"
        for k, (m, s, n) in aggregate([run_metrics(d, cfg) for d in run_dirs]).items()
    ]
    definitions = (
        f"definitions: peak rise {cfg.peak_rise:.0%} of max, lag <= {cfg.max_lag} steps, "
        f"lag only with >= {cfg.min_cycle_peaks} peaks per species, burn-in "
        f"{cfg.burn_in_frac:.0%}, cycle needs purity >= {cfg.min_purity} and >= "
        f"{cfg.min_cycles} cycles, radius from laws.pack_radius"
    )
    return "\n".join([definitions, "", "| metric | mean ± std | runs |", "|---|---|---|", *rows])
