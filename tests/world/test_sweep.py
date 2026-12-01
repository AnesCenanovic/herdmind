"""Sweep summaries against a hand-built run folder, and a tiny real sweep."""

from __future__ import annotations

import json
import math

from herdmind.world.ledger import LEDGER_FILE, AnimalState, BoardState
from herdmind.world.log import EVENTS_FILE
from herdmind.world.spec import WorldSpec
from herdmind.world.sweep import aggregate, run_summary, run_sweep, sweep_report


def _board(step: int, sheep: int, wolves: int) -> str:
    animals = [AnimalState(i, "sheep", 0, 0, 5) for i in range(sheep)]
    animals += [AnimalState(100 + i, "wolf", 0, 0, 5) for i in range(wolves)]
    return BoardState(step, ((0,),), tuple(animals), ((1,),)).to_json()


def test_run_summary_counts_by_hand(tmp_path) -> None:
    (tmp_path / LEDGER_FILE).write_text(
        "\n".join([_board(0, 3, 1), _board(1, 4, 1), _board(2, 2, 0)])
    )
    events = [
        {"step": 0, "kind": "birth", "agent_id": 0, "species": "sheep"},  # initial, ignored
        {"step": 1, "kind": "birth", "agent_id": 3, "species": "sheep"},
        {"step": 2, "kind": "death", "agent_id": 3, "species": "sheep", "cause": "eaten"},
        {"step": 2, "kind": "death", "agent_id": 2, "species": "sheep", "cause": "starved"},
        {"step": 2, "kind": "death", "agent_id": 100, "species": "wolf", "cause": "starved"},
    ]
    (tmp_path / EVENTS_FILE).write_text("\n".join(json.dumps(e) for e in events))
    s = run_summary(tmp_path)
    assert (s["sheep_end"], s["sheep_min"], s["sheep_peak"], s["sheep_births"]) == (2, 2, 4, 1)
    assert (s["sheep_eaten"], s["sheep_starved"], s["sheep_extinct"]) == (1, 1, 0.0)
    assert (s["wolf_end"], s["wolf_starved"], s["wolf_extinct"]) == (0, 1, 1.0)


def test_aggregate_mean_and_sample_std() -> None:
    stats = aggregate([{"x": 1.0}, {"x": 3.0}])
    assert stats["x"] == (2.0, math.sqrt(2.0))
    assert math.isnan(aggregate([{"x": 1.0}])["x"][1])


def test_sweep_moves_both_seeds_and_reports(tmp_path) -> None:
    runs = run_sweep(
        WorldSpec(steps=2), [0, 1], tmp_path, {"species": {"wolf": {"vision": 6}}}, "vision6"
    )
    metas = [json.loads((r / "meta.json").read_text()) for r in runs]
    assert [m["seed"] for m in metas] == [0, 1]
    assert "world_seed: 1" in (runs[1] / "config.yaml").read_text()
    report = sweep_report(runs)
    assert "'vision': 6" in report and runs[1].name in report and "| wolf_end |" in report
