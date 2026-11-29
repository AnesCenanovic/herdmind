import json

from herdmind.common.run import FAILED, RUNNING, finish_run
from herdmind.plots.runs import find_runs, group_by_name, load_run
from tests.plots.conftest import write_run


def _batch(runs_dir):
    return next(runs_dir.iterdir())


def test_find_runs_loads_name_seed_and_boards(runs_dir):
    runs = find_runs(runs_dir)
    assert sorted((r.name, r.seed) for r in runs) == [("a", 0), ("a", 1), ("b", 0)]
    a0 = next(r for r in runs if (r.name, r.seed) == ("a", 0))
    assert [b.count("sheep") for b in a0.boards] == [4, 6, 2]
    assert a0.commit and isinstance(a0.dirty, bool)


def test_find_runs_reads_one_batch_or_every_batch(runs_dir):
    batch = _batch(runs_dir)  # before adding a second batch: iterdir order is arbitrary on Linux
    write_run(runs_dir / "20261130-smoke-other", "c", 0, [(1, 0)])
    assert len(find_runs(batch)) == 3
    assert len(find_runs(runs_dir)) == 4


def test_find_runs_filters_by_name_or_group_and_skips_non_runs(runs_dir):
    (_batch(runs_dir) / "figures").mkdir()  # an output folder next to runs is not a run
    assert {r.name for r in find_runs(runs_dir, ["b"])} == {"b"}
    assert {r.name for r in find_runs(runs_dir, ["a_rules_2st"])} == {"a"}
    assert len(find_runs(runs_dir)) == 3


def test_group_by_name_groups_the_seeds_of_one_setup(runs_dir):
    groups = group_by_name(find_runs(runs_dir))
    batch = _batch(runs_dir).name
    assert {k: len(v) for k, v in groups.items()} == {
        f"{batch}/a_rules_2st": 2,
        f"{batch}/b_rules_1st": 1,
    }


def test_the_same_setup_in_two_batches_stays_two_groups(runs_dir):
    write_run(runs_dir / "20261130-eval-rerun", "a", 0, [(4, 1), (6, 2), (2, 3)])
    sizes = sorted(len(g) for k, g in group_by_name(find_runs(runs_dir)).items() if "a_rules" in k)
    assert sizes == [1, 2]  # seed 0 is not counted twice in one mean


def test_load_run_single_folder(runs_dir):
    assert load_run(_batch(runs_dir) / "b_rules_1st_s0").name == "b"


def test_find_runs_skips_runs_that_did_not_complete(runs_dir):
    finish_run(_batch(runs_dir) / "b_rules_1st_s0", FAILED)
    assert {r.name for r in find_runs(runs_dir)} == {"a"}
    meta_path = _batch(runs_dir) / "a_rules_2st_s1" / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta_path.write_text(json.dumps(meta | {"status": RUNNING}))  # killed outright
    assert [r.seed for r in find_runs(runs_dir)] == [0]
