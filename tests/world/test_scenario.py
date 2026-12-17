"""Scheduled events: hand-counted effects, and no effect at all before they start."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from omegaconf import MissingMandatoryValue

from herdmind.brains.registry import make_brains
from herdmind.common.run import read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.log import read_events
from herdmind.world.model import WorldModel
from herdmind.world.scenario import (
    SCENARIOS_DIR,
    ArrivalEvent,
    ClimateEvent,
    Scenario,
    load_scenario,
)
from herdmind.world.sweep import run_comparison, run_summary, run_sweep, sweep_report
from tests.specs import micro_spec

RULES = make_brains({"sheep": "rules", "wolf": "rules"})
NAMES = sorted(p.stem for p in SCENARIOS_DIR.glob("*.yaml"))


def _scenario(climate=(), arrivals=(), name="test"):
    return Scenario(name, "a test", list(climate), list(arrivals))


def _empty_world(scenario, steps=20, **grid):
    """A world with no animals, so only the scenario and the grass move."""
    base = micro_spec(steps=steps)
    species = dataclasses.replace(
        base.species,
        sheep=dataclasses.replace(base.species.sheep, count=0),
        wolf=dataclasses.replace(base.species.wolf, count=0),
    )
    spec = micro_spec(steps=steps, species=species, grid=dataclasses.replace(base.grid, **grid))
    return WorldModel(spec, RULES, scenario=scenario)


@pytest.mark.parametrize("name", NAMES)
def test_shipped_scenarios_load(name):
    assert load_scenario(name).describe()[0].startswith(f"Scenario: {name}")


def test_drought_slows_regrowth_by_its_factor_and_then_ends():
    # One bite grows per 2 ticks. Steps 3-8 tick every 3rd step (5 and 8). Ticks fall on
    # steps 1, 2, 5, 8, 9, 10, so bites appear after steps 2, 8 and 10.
    w = _empty_world(_scenario([ClimateEvent(3, 6, 3, 0)]), grass_regrow_steps=2, max_bites=3)
    w.bites[:], w.regrow[:] = 0, 2
    seen = []
    for _ in range(10):
        w.step()
        assert np.all(w.bites == w.bites[0, 0])
        seen.append(int(w.bites[0, 0]))
    assert seen == [0, 1, 1, 1, 1, 1, 1, 2, 2, 3]


def test_ice_age_burns_extra_energy_only_while_it_lasts():
    # Arrives at step 1 with start energy, burns metabolism each step and 2 more on steps 2-3.
    s = _scenario([ClimateEvent(2, 2, 1, 2)], [ArrivalEvent(1, "wolf", 1)])
    w = _empty_world(s)
    t = w.traits("wolf")
    energy = []
    for _ in range(4):
        w.step()
        energy.append(t.start_energy - w.animals("wolf")[0].energy)
    m = t.metabolism
    assert energy == [m, 2 * m + 2, 3 * m + 4, 4 * m + 4]


def test_runs_are_identical_until_the_first_event():
    spec = micro_spec(steps=12, seed=3)
    s = _scenario([ClimateEvent(9, 2, 1, 5)])
    plain, hit = WorldModel(spec, RULES), WorldModel(spec, RULES, scenario=s)
    for step in range(1, 10):
        plain.step()
        hit.step()
        assert (plain.board() == hit.board()) == (step < 9)


def test_arrivals_never_land_on_rock():
    w = _empty_world(None)
    w.rock[:] = True
    w.rock[3, 5] = w.rock[7, 1] = False  # only two open cells
    w.add_animals("wolf", 40)
    assert {(a.x, a.y) for a in w.animals()} == {(5, 3), (1, 7)}


def test_a_comparison_runs_the_scenario_under_every_brain_set(tmp_path):
    s = _scenario(arrivals=[ArrivalEvent(2, "wolf", 2)], name="influx")
    groups = run_comparison(micro_spec(steps=2), ["random", "rules"], [0, 1], tmp_path, scenario=s)
    for runs in groups.values():
        for run in runs:
            assert read_meta(run)["scenario"]["name"] == "influx"
            assert run_summary(run)["wolf_arrivals"] == 2


def test_arrivals_are_logged_as_arrivals_and_not_counted_as_births(tmp_path):
    s = _scenario(arrivals=[ArrivalEvent(2, "wolf", 3)], name="influx")
    run = run_experiment(micro_spec(steps=2), tmp_path, scenario=s)
    arrived = [e for e in read_events(run) if e.kind == "arrival"]
    assert [(e.step, e.species) for e in arrived] == [(2, "wolf")] * 3
    assert run_summary(run)["wolf_arrivals"] == 3 and run_summary(run)["sheep_arrivals"] == 0
    assert run_summary(run)["wolf_births"] == sum(
        e.kind == "birth" and e.species == "wolf" and e.step > 0 for e in read_events(run)
    )


def test_run_is_named_and_recorded_by_its_scenario(tmp_path):
    s = _scenario([ClimateEvent(1, 1, 2, 0)], name="dry")
    run = run_sweep(micro_spec(steps=2), [0], tmp_path, scenario=s)[0]
    meta = read_meta(run)
    assert run.name == "micro~dry_rules_2st_s0" and meta["variant"] == "dry"
    assert meta["scenario"] == dataclasses.asdict(s) and meta["patch"]["overrides"] == {}
    assert "Steps 1 to 1: grass grows back 2 times slower." in (run / "world.txt").read_text()
    assert "Scenario" not in (run / "briefings.json").read_text()  # not announced
    assert "scenario: dry (a test)" in sweep_report([run])


def test_bad_combinations_fail_before_a_folder_exists(tmp_path):
    s = _scenario([ClimateEvent(5, 1, 2, 0)])
    with pytest.raises(ValueError, match="ends at step 4"):
        run_experiment(micro_spec(steps=4), tmp_path, scenario=s)
    with pytest.raises(ValueError, match="without overrides"):
        run_experiment(micro_spec(), tmp_path, {"grid": {"max_bites": 1}}, "x", s)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("build", "match"),
    [
        (lambda: _scenario(), "no events"),
        (lambda: _scenario([ClimateEvent(1, 5, 2, 0), ClimateEvent(5, 1, 2, 0)]), "overlap"),
        (lambda: ClimateEvent(0, 1, 1, 0), "at least 1"),
        (lambda: ArrivalEvent(1, "fox", 1), "unknown species"),
        (lambda: _scenario(arrivals=[ArrivalEvent(1, "wolf", 1)], name="a_b"), "run name part"),
    ],
)
def test_bad_scenarios_are_rejected(build, match):
    with pytest.raises(ValueError, match=match):
        build()


def test_scenario_file_must_match_its_name_and_state_both_lists(tmp_path):
    arrivals = "arrivals: [{step: 1, species: wolf, count: 1}]\n"
    (tmp_path / "a.yaml").write_text("name: b\nabout: x\nclimate: []\n" + arrivals)
    with pytest.raises(ValueError, match="must be the file name"):
        load_scenario("a", tmp_path)
    (tmp_path / "c.yaml").write_text("name: c\nabout: x\n" + arrivals)
    with pytest.raises(MissingMandatoryValue):
        load_scenario("c", tmp_path)
