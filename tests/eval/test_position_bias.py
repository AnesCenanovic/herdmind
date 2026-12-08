"""Position bias read back from run folders, checked against hand-computed means."""

from __future__ import annotations

import json

import pytest

from herdmind.common.config import MIN_SEEDS
from herdmind.eval.position_bias import position_bias_table, run_position_bias
from herdmind.world.log import DECISIONS_FILE


def _run(tmp_path, name, rows):
    d = tmp_path / name
    d.mkdir()
    lines = [json.dumps({"species": s, "probs": p}) for s, p in rows]
    (d / DECISIONS_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d


def test_run_mean_per_species_and_slot(tmp_path):
    # sheep: first-slot excess 0.30 and 0.10, mean 0.20; last-slot -0.20 and -0.15, mean -0.175.
    d = _run(
        tmp_path,
        "r",
        [
            ("sheep", [0.55, 0.2, 0.2, 0.05]),
            ("sheep", [0.35, 0.3, 0.25, 0.1]),
            ("wolf", [0.5, 0.5]),
        ],
    )
    got = run_position_bias(d)
    assert got[("sheep", "first")] == pytest.approx(0.20)
    assert got[("sheep", "last")] == pytest.approx(-0.175)
    assert got[("wolf", "first")] == pytest.approx(0.0)


def test_table_is_mean_and_std_over_runs(tmp_path):
    # Two runs with first-slot excess 0.1 and 0.3: mean 0.2, sample std 0.1414.
    a = _run(tmp_path, "a", [("wolf", [0.6, 0.4])])
    b = _run(tmp_path, "b", [("wolf", [0.8, 0.2])])
    assert "| wolf | first | +0.2000 ± 0.1414 | 2 |" in position_bias_table([a, b]).splitlines()


def test_fewer_than_min_seeds_warns_and_one_run_has_no_std(tmp_path, caplog):
    one = _run(tmp_path, "one", [("wolf", [0.6, 0.4])])
    with caplog.at_level("WARNING"):
        table = position_bias_table([one])
    assert "a lead, not a finding" in caplog.text
    assert "| wolf | first | +0.1000 ± nan | 1 |" in table.splitlines()


def test_min_seeds_runs_do_not_warn(tmp_path, caplog):
    runs = [_run(tmp_path, f"s{i}", [("wolf", [0.5, 0.5])]) for i in range(MIN_SEEDS)]
    with caplog.at_level("WARNING"):
        position_bias_table(runs)
    assert "a lead" not in caplog.text
