"""World metrics against hand-computed boards and series."""

from __future__ import annotations

import math

import pytest

from herdmind.eval.world import (
    aggregate,
    coexistence_steps,
    cohesion,
    count_peaks,
    extinction_step,
    mean_cohesion,
    metrics_table,
    pack_kills,
    pack_summary,
    predator_lag,
    run_metrics,
    world_metrics,
)
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import AnimalState, BoardState
from herdmind.world.log import EventRecord, read_events
from herdmind.world.spec import WorldSpec

W = H = 10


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
    assert count_peaks([0, 5, 1, 6, 0]) == 2  # rise = max(1, 0.2 * 6) = 1.2
    assert count_peaks([10, 11, 10, 11, 10]) == 0  # wobbles of 1 < rise 2.2
    assert count_peaks([9, 5, 1]) == 0  # the start is never a peak
    assert count_peaks([]) == 0


def test_predator_lag_finds_the_shift():
    sheep = [1, 2, 3, 2, 1, 2, 3, 2, 1]
    wolves = [3, 2, 1, 2, 3, 2, 1, 2, 3]  # wolves[t] = sheep[t - 2]
    lag, r = predator_lag(sheep, wolves, max_lag=3)
    assert lag == 2 and r == pytest.approx(1.0)
    assert all(math.isnan(v) for v in predator_lag([4, 4, 4, 4], [1, 2, 3, 4]))
    # Two populations that only decline together are not a cycle: detrended, they are flat.
    assert all(
        math.isnan(v) for v in predator_lag(list(range(20, 0, -1)), list(range(10, 0, -1)) * 2)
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
    m = world_metrics(cycling, [], WorldSpec())
    assert (m["sheep_peaks"], m["wolf_peaks"]) == (3, 2) and m["predator_lag"] >= 0
    flat_wolves = [_counts_board(t, s, 2) for t, s in enumerate(sheep)]
    m = world_metrics(flat_wolves, [], WorldSpec())
    assert m["wolf_peaks"] == 0 and math.isnan(m["predator_lag"]) and m["kills"] == 0


def test_aggregate_skips_nan_and_counts_runs():
    out = aggregate([{"a": 1.0, "b": math.nan}, {"a": 3.0, "b": 2.0}])
    assert out["a"] == pytest.approx((2.0, math.sqrt(2), 2))
    assert out["b"][0] == 2.0 and math.isnan(out["b"][1]) and out["b"][2] == 1
    assert aggregate([]) == {}


def test_run_metrics_reads_a_real_run_folder(tmp_path):
    run = run_experiment(WorldSpec(steps=30), tmp_path)
    m = run_metrics(run)
    eaten = sum(e.cause == "eaten" for e in read_events(run))
    assert m["coexistence_steps"] <= 30 and m["kills"] == eaten > 0
    assert "| sheep_cohesion |" in metrics_table([run])
