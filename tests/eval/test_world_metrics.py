"""Tests for world and emergence metrics on synthetic trajectories."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from herdmind.common.seeding import make_rng
from herdmind.eval.world_metrics import (
    alarm_call_survival_effect,
    evaluate_run_dir,
    extinction_info,
    herd_cohesion,
    lotka_volterra_fit,
    pack_hunting_rate,
    population_cycle_metrics,
    population_series,
)
from herdmind.world.ledger import AnimalState, BoardState
from herdmind.world.log import EventRecord


def _board(step: int, animals: list[AnimalState], size: int = 10) -> BoardState:
    regrow = tuple(tuple(0 for _ in range(size)) for _ in range(size))
    bites = tuple(tuple(1 for _ in range(size)) for _ in range(size))
    return BoardState(step=step, regrow=regrow, animals=tuple(animals), bites=bites)


def test_population_series_and_extinction() -> None:
    b0 = _board(
        0,
        [AnimalState(1, "sheep", 1, 1, 10), AnimalState(2, "wolf", 5, 5, 20)],
    )
    b1 = _board(1, [AnimalState(2, "wolf", 1, 1, 25)])
    b2 = _board(2, [])

    sheep, wolves = population_series([b0, b1, b2])
    assert tuple(sheep) == (1, 0, 0)
    assert tuple(wolves) == (1, 1, 0)
    assert extinction_info([b0]) == (False, None, None)
    assert extinction_info([b0, b1, b2]) == (True, 1, "sheep")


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

    period, purity, lag = population_cycle_metrics(boards, burn_in_frac=0.0)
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
    period, _, lag = population_cycle_metrics(_count_boards(counts), burn_in_frac=0.0)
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
    period, _, lag = population_cycle_metrics(_count_boards(counts), burn_in_frac=0.0)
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
        _count_boards(_sine_counts(100, 100.0)), burn_in_frac=0.0
    )
    assert math.isnan(period)
    assert purity > 0.15
    assert lag is None


def test_population_cycle_metrics_purity_gate() -> None:
    counts = _count_boards(_sine_counts(120, 20.0))
    _, purity, _ = population_cycle_metrics(counts, burn_in_frac=0.0)
    period, purity_gated, lag = population_cycle_metrics(
        counts, burn_in_frac=0.0, min_purity=purity + 0.01
    )
    assert math.isnan(period)
    assert purity_gated == pytest.approx(purity)
    assert lag is None


def test_population_cycle_metrics_constant_wolves_give_period_without_lag() -> None:
    period, _, lag = population_cycle_metrics(
        _count_boards(_sine_counts(120, 20.0, wolf_amp=0.0)), burn_in_frac=0.0
    )
    assert period == pytest.approx(20.0, abs=0.5)
    assert lag is None


def test_population_cycle_metrics_no_positive_correlation_gives_no_lag() -> None:
    # Period 2 allows only lag 1; wolves rise and fall with the sheep, so wolves
    # one step later are in antiphase (correlation -1) and no lag is reported.
    counts = [(40, 15) if t % 2 == 0 else (20, 5) for t in range(40)]
    period, _, lag = population_cycle_metrics(_count_boards(counts), burn_in_frac=0.0)
    assert period == pytest.approx(2.0)
    assert lag is None


def test_population_cycle_metrics_short_window() -> None:
    assert population_cycle_metrics(
        _count_boards([(10, 3), (12, 4), (11, 3)]), burn_in_frac=0.0
    ) == (pytest.approx(float("nan"), nan_ok=True), pytest.approx(float("nan"), nan_ok=True), None)


def test_pack_hunting_rate_solo_vs_pack_and_torus_wrap() -> None:
    b1 = _board(
        1,
        [
            AnimalState(10, "wolf", 0, 0, 25),
            AnimalState(11, "wolf", 9, 9, 20),
            AnimalState(12, "wolf", 5, 5, 20),
        ],
    )
    b2 = _board(
        2,
        [
            AnimalState(10, "wolf", 0, 0, 24),
            AnimalState(11, "wolf", 9, 9, 19),
            AnimalState(12, "wolf", 5, 5, 25),
        ],
    )
    events = [
        EventRecord(step=1, kind="death", agent_id=1, species="sheep", cause="eaten", other_id=10),
        EventRecord(step=2, kind="death", agent_id=2, species="sheep", cause="eaten", other_id=12),
    ]

    rate, mean_pack = pack_hunting_rate([b1, b2], events, radius=1, pack_size=2)
    assert rate == pytest.approx(0.5)
    assert mean_pack == pytest.approx(1.5)
    no_kill_rate, _ = pack_hunting_rate([b1, b2], [])
    assert math.isnan(no_kill_rate)


def test_herd_cohesion_aligned_vs_opposing_motion() -> None:
    b0 = _board(0, [AnimalState(1, "sheep", 2, 3, 10), AnimalState(2, "sheep", 9, 3, 10)])
    b1 = _board(1, [AnimalState(1, "sheep", 3, 3, 10), AnimalState(2, "sheep", 0, 3, 10)])
    order_aligned, nnd = herd_cohesion([b0, b1])
    assert order_aligned == pytest.approx(1.0)
    assert nnd > 0.0

    b2 = _board(2, [AnimalState(1, "sheep", 4, 3, 10), AnimalState(2, "sheep", 9, 3, 10)])
    order_opposing, _ = herd_cohesion([b1, b2])
    assert order_opposing == pytest.approx(0.0)


def test_alarm_call_survival_effect() -> None:
    b0 = _board(
        0,
        [
            AnimalState(1, "sheep", 5, 7, 10),
            AnimalState(2, "sheep", 5, 3, 10),
            AnimalState(3, "sheep", 5, 9, 10),
            AnimalState(9, "wolf", 5, 5, 20),
        ],
    )
    b1 = _board(
        1,
        [
            AnimalState(1, "sheep", 5, 8, 10),
            AnimalState(3, "sheep", 5, 9, 10),
            AnimalState(9, "wolf", 5, 3, 25),
        ],
    )
    b2 = _board(
        2,
        [
            AnimalState(1, "sheep", 5, 8, 10),
            AnimalState(3, "sheep", 5, 9, 10),
            AnimalState(9, "wolf", 5, 2, 24),
        ],
    )
    events = [EventRecord(step=0, kind="call", agent_id=3, species="sheep")]

    lift = alarm_call_survival_effect(
        [b0, b1, b2],
        events,
        threat_radius=3,
        call_radius=2,
        lookback_window=1,
        horizon=2,
    )
    assert lift == pytest.approx(1.0)


def test_evaluate_run_dir_round_trip(tmp_path: Path) -> None:
    b0 = _board(
        0,
        [
            AnimalState(1, "sheep", 2, 2, 10),
            AnimalState(2, "sheep", 3, 2, 10),
            AnimalState(3, "sheep", 4, 2, 10),
            AnimalState(9, "wolf", 8, 8, 20),
            AnimalState(10, "wolf", 8, 9, 20),
        ],
    )
    b1 = _board(
        1,
        [
            AnimalState(1, "sheep", 2, 3, 10),
            AnimalState(3, "sheep", 4, 3, 10),
            AnimalState(9, "wolf", 3, 2, 25),
            AnimalState(10, "wolf", 3, 3, 20),
        ],
    )
    (tmp_path / "ledger.jsonl").write_text(
        "\n".join([b0.to_json(), b1.to_json()]) + "\n", encoding="utf-8"
    )
    events = [
        EventRecord(step=1, kind="death", agent_id=2, species="sheep", cause="eaten", other_id=9),
    ]
    (tmp_path / "events.jsonl").write_text(
        "\n".join(json.dumps(e.__dict__) for e in events) + "\n", encoding="utf-8"
    )

    # Two wolves at kill site: counts as pack hunt for pack_size=2, not for pack_size=3.
    summary_p2 = evaluate_run_dir(tmp_path, pack_size=2, burn_in_frac=0.0)
    assert summary_p2.population.sheep == (3, 2)
    assert not summary_p2.population.extinct
    assert summary_p2.herd_cohesion == pytest.approx(1.0)
    assert summary_p2.pack_hunting_rate == pytest.approx(1.0)

    summary_p3 = evaluate_run_dir(tmp_path, pack_size=3, burn_in_frac=0.0)
    assert summary_p3.pack_hunting_rate == pytest.approx(0.0)
