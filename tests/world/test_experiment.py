import json

import pyarrow.parquet as pq
import pytest

from herdmind.common.run import COMPLETE, FAILED, read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import read_ledger
from herdmind.world.log import DECISION_SCHEMA
from herdmind.world.model import WorldModel
from herdmind.world.spec import WorldSpec


def _lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_run_folder_holds_everything_needed_to_learn_from_it(tmp_path):
    run = run_experiment(WorldSpec(steps=5), tmp_path / "20261129-smoke-x")
    assert run.name == "micro_rules_5st_s0" and run.parent.name == "20261129-smoke-x"
    ledger = read_ledger(run)
    assert len(ledger) == 6
    meta = read_meta(run)
    assert (meta["run"], meta["batch"], meta["world"], meta["variant"]) == (
        "micro_rules_5st_s0",
        "20261129-smoke-x",
        "micro",
        "",
    )
    assert meta["status"] == COMPLETE and meta["steps_done"] == 5 and meta["usage"] == {}
    wolf = meta["brains"]["wolf"]
    assert wolf["brain"] == "rules" and wolf["model_version"] == "rules-0.3.0"
    assert wolf["profile"] == "default" and wolf["params"]["flee_distance"] == 3
    assert len(wolf["params_hash"]) == 8
    assert "always kills" in (run / "world.txt").read_text()
    assert "You are a wolf" in json.loads((run / "briefings.json").read_text())["wolf"]

    decisions = _lines(run / "decisions.jsonl")
    assert decisions and {"state_text", "options", "probs", "chosen"} <= decisions[0].keys()
    assert "briefing" not in decisions[0]  # stored once, in briefings.json
    assert all(d["chosen"] in d["options"] for d in decisions)
    events = _lines(run / "events.jsonl")
    deaths = sum(e["kind"] == "death" for e in events)
    births = sum(e["kind"] == "birth" for e in events)
    assert births - deaths == len(ledger[-1].animals)  # initial animals are step-0 births
    # Every queried animal is logged, including sheep eaten later in the same step.
    alive_at_start = sum(len(b.animals) for b in ledger[:-1])
    assert len(decisions) == alive_at_start


def test_run_exports_decisions_to_parquet_with_run_ids_and_briefing(tmp_path):
    spec = WorldSpec(steps=3, seed=4, world_seed=9)
    run = run_experiment(spec, tmp_path)
    assert run.name == "micro_rules_3st_s4w9"
    table = pq.read_table(run / "decisions.parquet")
    assert table.schema.equals(DECISION_SCHEMA)
    briefings = json.loads((run / "briefings.json").read_text())
    ids = {"world": "micro", "variant": "", "world_seed": 9, "seed": 4}
    ids |= {"batch": tmp_path.name, "run": run.name}
    expected = [
        ids | r | {"briefing": briefings[r["species"]]} for r in _lines(run / "decisions.jsonl")
    ]
    assert expected and table.to_pylist() == expected


def test_overrides_need_a_variant_name_and_show_in_the_run_name(tmp_path):
    tweak = {"species": {"wolf": {"vision": 6}}}
    with pytest.raises(ValueError, match="variant"):
        run_experiment(WorldSpec(steps=1), tmp_path, tweak)
    run = run_experiment(WorldSpec(steps=1), tmp_path, tweak, "far-sight")
    assert run.name == "micro~far-sight_rules_1st_s0"
    assert read_meta(run)["patch"]["overrides"] == tweak


def test_a_crashed_run_is_marked_failed_but_keeps_its_finished_steps(tmp_path, monkeypatch):
    def crash(self):
        raise RuntimeError("brain failed")

    monkeypatch.setattr(WorldModel, "step", crash)
    with pytest.raises(RuntimeError):
        run_experiment(WorldSpec(steps=2, seed=1), tmp_path)
    run = tmp_path / "micro_rules_2st_s1w0"
    meta = read_meta(run)
    assert meta["status"] == FAILED and meta["steps_done"] == 0
    assert (run / "decisions.parquet").exists()


def test_a_failing_export_still_marks_the_run_failed_and_keeps_the_error(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise KeyError("sheep")

    monkeypatch.setattr("herdmind.world.experiment.export_decisions", broken)
    with pytest.raises(KeyError, match="sheep"):
        run_experiment(WorldSpec(steps=1), tmp_path)
    assert read_meta(tmp_path / "micro_rules_1st_s0")["status"] == FAILED
