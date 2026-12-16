"""World and emergence metrics against hand-computed boards and synthetic trajectories."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from herdmind.common.seeding import make_rng
from herdmind.eval.world_metrics import (
    aggregate,
    coexistence_steps,
    cohesion,
    count_peaks,
    extinction_step,
    herd_alignment,
    load_metrics_config,
    lotka_volterra_fit,
    mean_cohesion,
    metrics_table,
    pack_kills,
    pack_summary,
    population_cycle_metrics,
    predator_lag,
    run_metrics,
    world_metrics,
)
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import AnimalState, BoardState
from herdmind.world.log import EventRecord, read_events
from tests.specs import micro_spec

W = H = 10
CFG = load_metrics_config()
NO_BURN_IN = replace(CFG, burn_in_frac=0.0)


def board(step: int, *animals: tuple[int, str, int, int]) -> BoardState:
    regrow, bites = tuple((0,) * W for _ in range(H)), tuple((1,) * W for _ in range(H))
    animal_states = tuple(AnimalState(i, s, x, y, 5) for i, s, x, y in animals)
    return BoardState(step, regrow, animal_states, bites)


def test_extinction_and_coexistence_are_first_empty_step_or_censored():
    boards = [
        board(0, (1, "sheep", 0, 0), (2, "wolf", 0, 0)),
        board(1, (1, "sheep", 0, 0), (2, "wolf", 0, 0)),
        board(2, (1, "sheep", 0, 0)),
        board(3, (1, "sheep", 0, 0)),
    ]
    assert extinction_step(boards, "wolf") == 2
    assert extinction_step(boards, "sheep") == 3  # never died out: censored at the last step
    assert coexistence_steps(boards) == 2


def test_count_peaks_uses_hysteresis():
    assert count_peaks([0, 5, 1, 6, 0], 0.2) == 2  # rise = max(1, 0.2 * 6) = 1.2
    assert count_peaks([10, 11, 10, 11, 10], 0.2) == 0  # wobbles of 1 < rise 2.2
    assert count_peaks([9, 5, 1], 0.2) == 0  # the start is never a peak
    assert count_peaks([], 0.2) == 0


def test_predator_lag_finds_the_shift():
    sheep = [1, 2, 3, 2, 1, 2, 3, 2, 1]
    wolves = [3, 2, 1, 2, 3, 2, 1, 2, 3]  # wolves[t] = sheep[t - 2]
    lag, r = predator_lag(sheep, wolves, max_lag=3)
    assert lag == 2 and r == pytest.approx(1.0)
    assert all(math.isnan(v) for v in predator_lag([4, 4, 4, 4], [1, 2, 3, 4], 3))
    # Two populations that only decline together are not a cycle: detrended, they are flat.
    assert all(
        math.isnan(v) for v in predator_lag(list(range(20, 0, -1)), list(range(10, 0, -1)) * 2, 50)
    )


def test_cohesion_over_random_placement():
    # Three sheep, two adjacent across the torus edge (x 0 and 9), one far away.
    b = board(0, (1, "sheep", 0, 0), (2, "sheep", 9, 0), (3, "sheep", 5, 5))
    # observed mean neighbours = (1 + 1 + 0) / 3; random = (3 - 1) * 9 / 100
    assert cohesion(b, "sheep", 1) == pytest.approx((2 / 3) / (2 * 9 / 100))
    assert math.isnan(cohesion(b, "wolf", 1))
    # Pooled over steps: add a step with two sheep apart (0 pairs seen, 2 * 1 * 0.09 expected).
    apart = board(1, (1, "sheep", 0, 0), (3, "sheep", 5, 5))
    assert mean_cohesion([b, apart], "sheep", 1) == pytest.approx(2 / (3 * 2 * 0.09 + 2 * 0.09))


def test_pack_kills_counts_company_but_not_newborns():
    before = board(0, (1, "wolf", 0, 0), (2, "wolf", 3, 3), (3, "wolf", 8, 8), (9, "sheep", 1, 0))
    # Step 1: wolf 1 eats sheep 9 at (1, 0); wolf 3 stands diagonal to it (wrap: 0, 9);
    # wolf 4 is a newborn on the same cell and does not count.
    after = board(1, (1, "wolf", 1, 0), (2, "wolf", 3, 3), (3, "wolf", 0, 9), (4, "wolf", 1, 0))
    events = [EventRecord(1, "death", 9, "sheep", "eaten", other_id=1)]
    kills = pack_kills([before, after], events, radius=1)
    assert kills == [(2, 3)]
    s = pack_summary(kills, W, H, radius=1)
    assert s["pack_kill_share"] == 1.0 and s["wolves_per_kill"] == 2
    assert s["pack_ratio"] == pytest.approx(1 / (2 * 9 / 100))
    assert math.isnan(pack_summary([], W, H, 1)["pack_ratio"])


def _counts_board(step: int, sheep: int, wolves: int) -> BoardState:
    kinds = ["sheep"] * sheep + ["wolf"] * wolves
    return board(step, *((i, k, i % W, i // W) for i, k in enumerate(kinds)))


def test_world_metrics_reports_the_lag_only_for_cycling_runs():
    sheep = [1, 5, 1, 5, 1, 5, 1]  # 3 peaks
    cycling = [
        _counts_board(t, s, w) for t, (s, w) in enumerate(zip(sheep, [5, 1] * 3 + [5], strict=True))
    ]
    m = world_metrics(cycling, [], 1, CFG)
    assert (m["sheep_peaks"], m["wolf_peaks"]) == (3, 2) and m["predator_lag"] >= 0
    flat_wolves = [_counts_board(t, s, 2) for t, s in enumerate(sheep)]
    m = world_metrics(flat_wolves, [], 1, CFG)
    assert m["wolf_peaks"] == 0 and math.isnan(m["predator_lag"]) and m["kills"] == 0


def test_aggregate_skips_nan_and_counts_runs():
    out = aggregate([{"a": 1.0, "b": math.nan}, {"a": 3.0, "b": 2.0}])
    assert out["a"] == pytest.approx((2.0, math.sqrt(2), 2))
    assert out["b"][0] == 2.0 and math.isnan(out["b"][1]) and out["b"][2] == 1
    assert aggregate([]) == {}


def test_run_metrics_reads_a_real_run_folder(tmp_path):
    run = run_experiment(micro_spec(steps=30), tmp_path)
    m = run_metrics(run, CFG)
    eaten = sum(e.cause == "eaten" for e in read_events(run))
    assert m["coexistence_steps"] <= 30 and m["kills"] == eaten > 0
    assert "| sheep_cohesion |" in metrics_table([run]) and "| lv_r2 |" in metrics_table([run])
    # A run from an older patch keeps fields today's spec dropped; its metrics still read.
    config = run / "config.yaml"
    old = config.read_text(encoding="utf-8").replace(
        "    metabolism:", "    disease_chance: 0.0\n    metabolism:"
    )
    config.write_text(old, encoding="utf-8")
    assert run_metrics(run, CFG)["kills"] == m["kills"]


def _board(step: int, animals: list[AnimalState], size: int = 10) -> BoardState:
    regrow = tuple(tuple(0 for _ in range(size)) for _ in range(size))
    bites = tuple(tuple(1 for _ in range(size)) for _ in range(size))
    return BoardState(step=step, regrow=regrow, animals=tuple(animals), bites=bites)


def test_lotka_volterra_fit_on_exact_discrete_trajectory() -> None:
    s = [40]
    w = [10]
    for _ in range(25):
        s_next = max(1, round(s[-1] * (1.0 + 0.20 - 0.01 * w[-1])))
        w_next = max(1, round(w[-1] * (1.0 + 0.005 * s[-1] - 0.15)))
        s.append(s_next)
        w.append(w_next)

    r2 = lotka_volterra_fit(s, w)
    assert r2 > 0.95


def test_population_cycle_metrics_detects_period_and_lag() -> None:
    steps = 120
    period_true = 20.0
    boards: list[BoardState] = []
    for t in range(steps):
        n_sheep = int(round(30 + 10 * math.sin(2.0 * math.pi * t / period_true)))
        n_wolves = int(round(12 + 4 * math.sin(2.0 * math.pi * (t - 4) / period_true)))
        animals = [AnimalState(i, "sheep", i % 10, 0, 10) for i in range(n_sheep)] + [
            AnimalState(1000 + i, "wolf", i % 10, 5, 20) for i in range(n_wolves)
        ]
        boards.append(_board(t, animals))

    period, purity, lag = population_cycle_metrics(boards, NO_BURN_IN)
    assert period == pytest.approx(period_true, abs=0.5)
    assert purity > 0.90
    assert lag == 4


def _count_boards(counts: list[tuple[int, int]]) -> list[BoardState]:
    return [
        _board(
            t,
            [AnimalState(i, "sheep", i % 10, 0, 10) for i in range(n_s)]
            + [AnimalState(1000 + i, "wolf", i % 10, 5, 20) for i in range(n_w)],
        )
        for t, (n_s, n_w) in enumerate(counts)
    ]


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("sign", [1, -1])
def test_population_cycle_metrics_ignores_shared_trend(sign: int, seed: int) -> None:
    # Both species only trend together (no cycle): raw series correlate strongly
    # and put most FFT power at k=1, which must not be reported as a cycle.
    # Noise keeps integer rounding from adding a regular sawtooth of its own.
    rng = make_rng(seed)
    counts = [
        (
            int(round(80 + sign * 0.37 * t + rng.normal(0.0, 2.0))),
            int(round(15 + sign * 0.07 * t + rng.normal(0.0, 1.0))),
        )
        for t in range(150)
    ]
    period, _, lag = population_cycle_metrics(_count_boards(counts), NO_BURN_IN)
    assert math.isnan(period)
    assert lag is None


def test_population_cycle_metrics_recovers_cycle_on_trend() -> None:
    counts = [
        (
            int(round(40 + t / 6 + 10 * math.sin(2 * math.pi * t / 20))),
            int(round(12 + 4 * math.sin(2 * math.pi * (t - 4) / 20))),
        )
        for t in range(150)
    ]
    period, _, lag = population_cycle_metrics(_count_boards(counts), NO_BURN_IN)
    # 150 steps hold 7.5 cycles, so the nearest FFT bins are 150/7 and 150/8.
    assert 18.0 <= period <= 22.0
    assert lag == 4


def _sine_counts(
    steps: int, period: float, wolf_shift: float = 4.0, wolf_amp: float = 4.0
) -> list[tuple[int, int]]:
    return [
        (
            int(round(30 + 10 * math.sin(2 * math.pi * t / period))),
            int(round(12 + wolf_amp * math.sin(2 * math.pi * (t - wolf_shift) / period))),
        )
        for t in range(steps)
    ]


def test_population_cycle_metrics_single_cycle_is_not_reported() -> None:
    # One cycle per window (k* = 1): passes the purity gate, but one cycle is
    # not evidence of cycling, so the k* >= 2 gate rejects it.
    period, purity, lag = population_cycle_metrics(
        _count_boards(_sine_counts(100, 100.0)), NO_BURN_IN
    )
    assert math.isnan(period)
    assert purity > 0.15
    assert lag is None


def test_population_cycle_metrics_purity_gate() -> None:
    counts = _count_boards(_sine_counts(120, 20.0))
    _, purity, _ = population_cycle_metrics(counts, NO_BURN_IN)
    period, purity_gated, lag = population_cycle_metrics(
        counts, replace(NO_BURN_IN, min_purity=purity + 0.01)
    )
    assert math.isnan(period)
    assert purity_gated == pytest.approx(purity)
    assert lag is None


def test_population_cycle_metrics_constant_wolves_give_period_without_lag() -> None:
    period, _, lag = population_cycle_metrics(
        _count_boards(_sine_counts(120, 20.0, wolf_amp=0.0)), NO_BURN_IN
    )
    assert period == pytest.approx(20.0, abs=0.5)
    assert lag is None


def test_population_cycle_metrics_no_positive_correlation_gives_no_lag() -> None:
    # Period 2 allows only lag 1; wolves rise and fall with the sheep, so wolves
    # one step later are in antiphase (correlation -1) and no lag is reported.
    counts = [(40, 15) if t % 2 == 0 else (20, 5) for t in range(40)]
    period, _, lag = population_cycle_metrics(_count_boards(counts), NO_BURN_IN)
    assert period == pytest.approx(2.0)
    assert lag is None


def test_population_cycle_metrics_short_window() -> None:
    assert population_cycle_metrics(_count_boards([(10, 3), (12, 4), (11, 3)]), NO_BURN_IN) == (
        pytest.approx(float("nan"), nan_ok=True),
        pytest.approx(float("nan"), nan_ok=True),
        None,
    )


def test_herd_alignment_aligned_vs_opposing_motion() -> None:
    b0 = _board(0, [AnimalState(1, "sheep", 2, 3, 10), AnimalState(2, "sheep", 9, 3, 10)])
    b1 = _board(1, [AnimalState(1, "sheep", 3, 3, 10), AnimalState(2, "sheep", 0, 3, 10)])
    order_aligned, nnd = herd_alignment([b0, b1], 0.0)
    assert order_aligned == pytest.approx(1.0)
    assert nnd > 0.0

    b2 = _board(2, [AnimalState(1, "sheep", 4, 3, 10), AnimalState(2, "sheep", 9, 3, 10)])
    order_opposing, _ = herd_alignment([b1, b2], 0.0)
    assert order_opposing == pytest.approx(0.0)


def test_random_placement_reference_skips_rock():
    """10x10 with one full row of rock: 90 walkable cells.

    Within radius 1 a cell in the 7 rows away from the rock has 9 walkable cells, one in the
    2 rows beside it has 6, so two random animals are near with chance
    (70 * 9 + 20 * 6) / 90^2 = 750 / 8100.
    """
    terrain = ("^" * 10, *["." * 10] * 9)
    b = board(0, (1, "sheep", 5, 5), (2, "sheep", 5, 6))
    assert cohesion(b, "sheep", 1, terrain) == pytest.approx(8100 / 750)
    assert mean_cohesion([b, b], "sheep", 1, terrain) == pytest.approx(8100 / 750)
    # nearest neighbour 1 cell away, over 0.5 * sqrt(90 walkable cells / 2 sheep)
    _, nnd = herd_alignment([b, replace(b, step=1)], 0.0, terrain)
    assert nnd == pytest.approx(1 / (0.5 * math.sqrt(45)))
    open_board = ("." * 10,) * 10
    assert cohesion(b, "sheep", 1, open_board) == pytest.approx(cohesion(b, "sheep", 1))
