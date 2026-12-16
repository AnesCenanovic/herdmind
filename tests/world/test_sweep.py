"""Sweep summaries against a hand-built run folder, and a tiny real sweep."""

from __future__ import annotations

import json
import math

import pytest

from herdmind.world.ledger import LEDGER_FILE, AnimalState, BoardState
from herdmind.world.log import EVENTS_FILE
from herdmind.world.sweep import (
    aggregate,
    brain_set_choices,
    check_brain_sets,
    comparison_report,
    run_comparison,
    run_summary,
    run_sweep,
    sweep_report,
)
from tests.specs import micro_spec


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
        micro_spec(steps=2), [0, 1], tmp_path, {"species": {"wolf": {"vision": 6}}}, "vision6"
    )
    metas = [json.loads((r / "meta.json").read_text()) for r in runs]
    assert [m["seed"] for m in metas] == [0, 1]
    assert "world_seed: 1" in (runs[1] / "config.yaml").read_text()
    report = sweep_report(runs)
    assert "'vision': 6" in report and runs[1].name in report and "| wolf_end |" in report


@pytest.mark.parametrize(
    ("brain_set", "choices"),
    [
        ("rules", ["sheep=rules", "wolf=rules"]),
        ("rules+jev", ["sheep=rules", "wolf=jev"]),
        ("rules@calm+random", ["sheep=rules:calm", "wolf=random"]),
    ],
)
def test_brain_sets_use_the_run_name_notation(brain_set: str, choices: list[str]) -> None:
    assert brain_set_choices(brain_set) == choices


@pytest.mark.parametrize(
    "bad", ["", "rules+", "a+b+c", "@calm", "rules+@calm", "rules@", "rules@calm@x"]
)
def test_malformed_brain_sets_fail(bad: str) -> None:
    with pytest.raises(ValueError):
        brain_set_choices(bad)


def test_comparison_runs_each_set_on_the_same_seeds_and_reports_side_by_side(tmp_path) -> None:
    groups = run_comparison(micro_spec(steps=2), ["random", "rules+random"], [0, 1], tmp_path)

    assert list(groups) == ["random", "rules+random"]
    assert [r.name for r in groups["random"]] == ["micro_random_2st_s0", "micro_random_2st_s1"]
    assert groups["rules+random"][0].name == "micro_rules+random_2st_s0"
    for runs in groups.values():
        assert [json.loads((r / "meta.json").read_text())["seed"] for r in runs] == [0, 1]
    # same seeds, same starting map: step 0 is identical under every brain set
    first = [(runs[0] / LEDGER_FILE).read_text().splitlines()[0] for runs in groups.values()]
    assert first[0] == first[1]
    report = comparison_report(groups)
    assert "| stat | random | rules+random |" in report and "### rules+random" in report


@pytest.mark.parametrize(
    "sets", [["rules", "rules"], ["rules", "rules+rules"], ["rules@default+jev", "rules+jev"]]
)
def test_sets_that_run_the_same_brains_are_refused_before_any_run(tmp_path, sets) -> None:
    with pytest.raises(ValueError, match="same brains"):
        run_comparison(micro_spec(steps=1), sets, [0], tmp_path)
    assert not any(tmp_path.iterdir())


def test_check_brain_sets_keeps_distinct_sets() -> None:
    assert check_brain_sets(["rules", "rules@calm", "rules+jev"]) == {
        "rules": ["sheep=rules", "wolf=rules"],
        "rules@calm": ["sheep=rules:calm", "wolf=rules:calm"],
        "rules+jev": ["sheep=rules", "wolf=jev"],
    }
