import json

import pyarrow.parquet as pq
import pytest

from herdmind.common.seeding import make_rng
from herdmind.distill import dataset
from herdmind.distill.dataset import (
    CARD_FILE,
    DatasetConfig,
    DistillRow,
    build_dataset,
    dedupe,
    label_shares,
    load_dataset_rows,
    load_rows,
    split_by_run,
)
from herdmind.world.experiment import run_experiment
from herdmind.world.scenario import ClimateEvent, Scenario
from tests.specs import micro_spec


def _write_run(run_dir, records, briefings=None):
    briefings = {"sheep": "You are a sheep."} if briefings is None else briefings
    run_dir.mkdir()
    text = "".join(json.dumps(r) + "\n" for r in records)
    (run_dir / "decisions.jsonl").write_text(text, encoding="utf-8")
    if briefings:
        (run_dir / "briefings.json").write_text(json.dumps(briefings), encoding="utf-8")
    return run_dir


def _record(**over):
    rec = {
        "species": "sheep",
        "state_text": "wolf 2 cells north",
        "options": ["stay", "move north"],
        "probs": [0.25, 0.75],
    }
    return {**rec, **over}


def test_rows_from_a_real_run_carry_briefing_state_and_teacher_distribution(tmp_path):
    run = run_experiment(micro_spec(steps=3), tmp_path)
    logged = [json.loads(x) for x in (run / "decisions.jsonl").read_text().splitlines()]
    rows = load_rows(run, limit=10_000, rng=make_rng(0))
    assert len(rows) == len(logged)
    by_key = {(r.context, r.options): r for r in rows}
    briefings = json.loads((run / "briefings.json").read_text())
    first = logged[0]
    row = by_key[
        (f"{briefings[first['species']]}\n\n{first['state_text']}", tuple(first["options"]))
    ]
    assert row.probs == tuple(first["probs"])


def test_limit_and_seed_pick_a_reproducible_subset(tmp_path):
    records = [_record(state_text=f"state {i}") for i in range(20)]
    run = _write_run(tmp_path / "run", records)
    a = load_rows(run, limit=5, rng=make_rng(1))
    assert len(a) == 5 and len({r.context for r in a}) == 5
    assert a == load_rows(run, limit=5, rng=make_rng(1))
    assert a != load_rows(run, limit=5, rng=make_rng(2))


def test_briefing_logged_with_the_decision_wins_over_the_run_file(tmp_path):
    records = [_record(briefing="You are a sheep."), _record(state_text="grass here")]
    run = _write_run(tmp_path / "run", records, {"sheep": "Old briefing."})
    contexts = {r.context for r in load_rows(run, limit=2, rng=make_rng(0))}
    assert contexts == {"You are a sheep.\n\nwolf 2 cells north", "Old briefing.\n\ngrass here"}


def test_teacher_argmax_is_the_hard_label():
    assert DistillRow("ctx", ("a", "b", "c"), (0.2, 0.5, 0.3)).teacher_argmax == 1


def test_missing_probability_is_an_error(tmp_path):
    run = _write_run(tmp_path / "run", [_record(probs=[1.0])])
    with pytest.raises(ValueError, match="1 probs for 2 options"):
        load_rows(run, limit=1, rng=make_rng(0))


def test_empty_run_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="no decisions"):
        load_rows(_write_run(tmp_path / "run", []), limit=1, rng=make_rng(0))


def test_cut_off_last_line_of_a_killed_run_is_dropped(tmp_path):
    run = _write_run(tmp_path / "run", [_record()])
    with (run / "decisions.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"species": "sh')  # the run died mid-write
    assert len(load_rows(run, limit=10, rng=make_rng(0))) == 1


# --- item 41: building the dataset from many runs ---------------------------------


def _drow(seed=0, state="wolf 2 cells north", options=("stay", "move north"), probs=(0.2, 0.8)):
    return {
        "world": "micro",
        "seed": seed,
        "batch": "b",
        "run": f"r{seed}",
        "step": 1,
        "species": "sheep",
        "briefing": "You are a sheep.",
        "state_text": state,
        "options": list(options),
        "probs": list(probs),
        "model_version": "teacher-1",
    }


def test_dedupe_drops_repeated_requests_but_keeps_other_option_orders():
    a = _drow()
    reordered = _drow(options=("move north", "stay"), probs=(0.7, 0.3))
    assert dedupe([a, _drow(), reordered]) == [a, reordered]


def test_split_is_by_run_seed_and_val_never_repeats_a_train_state():
    reordered = _drow(seed=4, options=("move north", "stay"), probs=(0.7, 0.3))
    rows = [_drow(seed=0), _drow(seed=1, state="grass here"), reordered, _drow(seed=4, state="x")]
    splits = split_by_run(rows, val_seeds=[4])
    assert [r["seed"] for r in splits["train"]] == [0, 1]
    # seed 4 saw seed 0's state with its options reordered: still seen in training, dropped
    assert [r["state_text"] for r in splits["val"]] == ["x"]


def test_label_shares_against_a_hand_count():
    rows = [_drow(probs=(0.9, 0.1)), _drow(probs=(0.2, 0.8)), _drow(probs=(0.1, 0.9))]
    assert label_shares(rows) == {"sheep": {"move north": 2 / 3, "stay": 1 / 3}}


def _cfg(batch, **changes):
    fields = dict(name="t", batches=(batch.name,), teacher="rules", target_rows=10)
    fields |= dict(val_seeds=(4,), rare_share=0.02, seed=0)
    return DatasetConfig(**(fields | changes))


def _batch(tmp_path, seeds=(0, 4)):
    batch = tmp_path / "runs" / "20260101-test-data"
    for s in seeds:
        run_experiment(micro_spec(steps=3, seed=s, world_seed=s), batch)
    return batch


def test_build_writes_disjoint_splits_a_card_and_loadable_rows(tmp_path):
    batch = _batch(tmp_path)
    cfg = _cfg(batch)
    out = build_dataset(cfg, batch.parent, tmp_path / "data")
    card = json.loads((out / CARD_FILE).read_text())
    assert card["rows"]["train"] == 10  # capped at the target
    assert card["rows"]["unique"] <= card["rows"]["teacher_decisions"]
    assert len(card["sources"]) == 2 and card["patch"]
    train = pq.read_table(out / "train.parquet").to_pylist()
    val = pq.read_table(out / "val.parquet").to_pylist()
    assert {r["seed"] for r in train} == {0} and {r["seed"] for r in val} == {4}
    rows = load_dataset_rows(out / "train.parquet")
    assert len(rows) == 10 and rows[0].context.startswith(train[0]["briefing"])
    assert "# Data card: t" in (out / "data_card.md").read_text()


def test_build_is_deterministic(tmp_path):
    batch = _batch(tmp_path, seeds=(0,))
    cfg = _cfg(batch, target_rows=5)
    a = build_dataset(cfg, batch.parent, tmp_path / "a")
    b = build_dataset(cfg, batch.parent, tmp_path / "b")
    assert (a / "train.parquet").read_bytes() == (b / "train.parquet").read_bytes()


def test_build_without_teacher_rows_fails_loudly(tmp_path):
    batch = _batch(tmp_path, seeds=(0,))
    with pytest.raises(ValueError, match="no 'jev' decisions"):
        build_dataset(_cfg(batch, teacher="jev"), batch.parent, tmp_path)


def test_a_briefing_change_mid_collection_is_refused(tmp_path, monkeypatch):
    batch = _batch(tmp_path, seeds=(0, 4))
    real = dataset._teacher_rows
    calls = []

    def changed_briefing(path, teacher):
        rows = real(path, teacher)
        calls.append(path)
        if len(calls) == 2:  # the second run saw another briefing
            for r in rows:
                r["briefing"] = r["briefing"] + " (reworded)"
        return rows

    monkeypatch.setattr(dataset, "_teacher_rows", changed_briefing)
    cfg = _cfg(batch)
    with pytest.raises(ValueError, match="more than one briefing"):
        build_dataset(cfg, batch.parent, tmp_path / "data")


def test_a_drought_run_cannot_slip_into_a_plain_dataset(tmp_path):
    batch = _batch(tmp_path, seeds=(0,))
    drought = Scenario("drought", "dry", [ClimateEvent(1, 2, 4, 0)], [])
    run_experiment(micro_spec(steps=3, seed=4, world_seed=4), batch, scenario=drought)
    with pytest.raises(ValueError, match="mix scenarios"):
        build_dataset(_cfg(batch), batch.parent, tmp_path / "data")
