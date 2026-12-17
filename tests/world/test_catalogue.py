"""Catalogue setups resolve to current worlds and run into one demo batch with its report."""

from __future__ import annotations

from dataclasses import replace

import pytest

from herdmind.brains.registry import make_brains
from herdmind.common.config import MIN_SEEDS
from herdmind.common.run import SUMMARY_FILE
from herdmind.plots.replay import REPLAY_FILE
from herdmind.world.catalogue import run_setup, setup_spec, setups
from herdmind.world.scenario import ClimateEvent, Scenario, load_scenario

SETUPS = setups()


def test_launch_setups_exist() -> None:
    assert {
        "micro-rules",
        "micro-random",
        "herd-rules",
        "herd-random",
        "baseline-rules",
        "baseline-random",
        "islands-rules",
        "islands-random",
        "micro-jev",
    } <= set(SETUPS)


@pytest.mark.parametrize("name", sorted(SETUPS))
def test_setup_resolves_to_a_current_world_and_known_brains(name: str) -> None:
    setup = SETUPS[name]
    spec = setup_spec(setup)  # fails if the world is retired or a brain choice is malformed

    assert spec.name == setup.world and spec.steps == setup.steps
    assert {s: b for s, (b, _) in spec.brain_choices().items()} == {
        s: b.partition(":")[0] for s, b in setup.brains.items()
    }
    make_brains(spec.brain_choices())  # unknown brain or profile fails here; no network


def test_run_setup_writes_tables_figure_and_replay_once(tmp_path) -> None:
    setup = replace(SETUPS["micro-rules"], seeds=2, steps=3)

    batch = run_setup("micro-rules", setup, tmp_path, "test")

    assert batch.name.endswith("-demo-micro-rules")
    assert len(list(batch.glob(f"*/{REPLAY_FILE}"))) == 1
    assert list((batch / "figures").glob("*.png"))
    summary = (batch / SUMMARY_FILE).read_text(encoding="utf-8")
    assert "patch:" in summary and "coexistence_steps" in summary
    # Seeded, so today's batch is the result: a second call returns it without rerunning.
    assert run_setup("micro-rules", setup, tmp_path, "again") == batch
    assert summary == (batch / SUMMARY_FILE).read_text(encoding="utf-8")
    # ...but not for a changed setup, which would otherwise show a stale result.
    with pytest.raises(FileExistsError, match="delete it to rerun"):
        run_setup("micro-rules", replace(setup, steps=4), tmp_path, "changed")


def test_setups_have_enough_seeds_for_mean_and_std() -> None:
    assert all(s.seeds >= MIN_SEEDS for s in SETUPS.values())


def test_a_changed_scenario_is_not_served_from_todays_batch(tmp_path, monkeypatch) -> None:
    setup = replace(SETUPS["micro-rules"], seeds=1, steps=3, scenario="dry")
    dry = Scenario("dry", "a test", [ClimateEvent(1, 2, 4, 0)], [])
    monkeypatch.setattr("herdmind.world.catalogue.load_scenario", lambda *_: dry)
    batch = run_setup("micro-dry", setup, tmp_path, "test")
    assert run_setup("micro-dry", setup, tmp_path, "again") == batch
    drier = replace(dry, climate=[ClimateEvent(1, 2, 9, 0)])
    monkeypatch.setattr("herdmind.world.catalogue.load_scenario", lambda *_: drier)
    with pytest.raises(FileExistsError, match="delete it to rerun"):
        run_setup("micro-dry", setup, tmp_path, "changed")


def test_setup_scenarios_exist_and_fit_their_runs() -> None:
    used = [s for s in SETUPS.values() if s.scenario]
    assert used
    for s in used:
        load_scenario(s.scenario).check_fits(setup_spec(s))
