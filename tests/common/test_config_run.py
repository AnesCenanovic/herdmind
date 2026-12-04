import json
from datetime import date

import pytest

from herdmind.common.config import load_config
from herdmind.common.run import (
    BATCH_FILE,
    COMPLETE,
    FAILED,
    RUNNING,
    append_summary,
    batch_name,
    cli_command,
    finish_run,
    open_batch,
    read_meta,
    run_name,
    start_run,
)
from herdmind.world.spec import WorldSpec
from tests.specs import micro_spec

SHARED = {"sheep": ("rules", "default"), "wolf": ("rules", "default")}


def test_unknown_key_fails(tmp_path):
    f = tmp_path / "bad.yaml"
    f.write_text("sead: 1\n")
    with pytest.raises(Exception):  # noqa: B017 - omegaconf's error type is internal
        load_config(f, WorldSpec)


@pytest.mark.parametrize(
    ("args", "want"),
    [
        (("micro", SHARED, 100, 0, 0), "micro_rules_100st_s0"),
        (("herd", SHARED, 300, 3, 3, "flat"), "herd~flat_rules_300st_s3"),
        (
            ("micro", {"sheep": ("rules", "default"), "wolf": ("jev", "default")}, 100, 0, 0),
            "micro_rules+jev_100st_s0",
        ),
        (
            ("micro", {"sheep": ("rules", "calm"), "wolf": ("rules", "calm")}, 50, 4, 9),
            "micro_rules@calm_50st_s4w9",
        ),
    ],
)
def test_run_name(args, want):
    assert run_name(*args) == want


@pytest.mark.parametrize("bad", ["my_world", "a/b", "x~y", ""])
def test_run_name_refuses_parts_that_break_the_fields(bad):
    with pytest.raises(ValueError):
        run_name(bad, SHARED, 1, 0, 0)
    if bad:
        with pytest.raises(ValueError):
            run_name("micro", SHARED, 1, 0, 0, variant=bad)


def test_batch_name_puts_the_date_first_and_checks_its_parts():
    assert (
        batch_name("balance", "pack-grazing", date(2026, 11, 28)) == "20261128-balance-pack-grazing"
    )
    with pytest.raises(ValueError):
        batch_name("misc", "x")
    with pytest.raises(ValueError):
        batch_name("try", "Not_Kebab")


def test_open_batch_creates_then_appends_each_call(tmp_path):
    a = open_batch(tmp_path, "try-jev-api", "first", "run_world.py a")
    b = open_batch(tmp_path, "try-jev-api", "second", "run_world.py b")
    assert a == b and a.name.endswith("-try-jev-api")
    record = json.loads((a / BATCH_FILE).read_text())
    assert record["purpose"] == "try"
    assert [c["why"] for c in record["calls"]] == ["first", "second"]
    with pytest.raises(ValueError):
        open_batch(tmp_path, "try-x", "  ", "cmd")


def test_append_summary_adds_sections(tmp_path):
    append_summary(tmp_path, "sweep a", "| x |")
    path = append_summary(tmp_path, "sweep b", "| y |")
    assert path.read_text() == "## sweep a\n\n| x |\n\n## sweep b\n\n| y |\n\n"


def test_start_and_finish_run_write_the_record(tmp_path):
    spec = micro_spec(seed=7)
    brains = {"sheep": {"brain": "rules", "model_version": "rules-0.3.0"}}
    run = start_run(spec, tmp_path / "b", "micro_rules_100st_s7", {"seed": 7, "brains": brains})
    meta = read_meta(run)
    assert meta["run"] == "micro_rules_100st_s7" and meta["batch"] == "b"
    assert meta["status"] == RUNNING and meta["brains"] == brains and meta["seed"] == 7
    assert isinstance(meta["dirty"], bool) and "mesa" in meta["versions"] and meta["commit"]
    assert (run / "config.yaml").exists()
    with pytest.raises(FileExistsError):  # never on top of another run
        start_run(spec, tmp_path / "b", "micro_rules_100st_s7", {})
    finish_run(run, steps_done=100)
    meta = read_meta(run)
    assert meta["status"] == COMPLETE and meta["steps_done"] == 100 and meta["duration_s"] >= 0
    finish_run(run, FAILED)
    assert read_meta(run)["status"] == FAILED


def test_folders_from_before_the_convention_read_as_complete(tmp_path):
    (tmp_path / "meta.json").write_text(json.dumps({"seed": 0}))
    assert read_meta(tmp_path)["status"] == COMPLETE


def test_cli_command_quotes_arguments_so_it_can_be_pasted():
    cmd = cli_command(["scripts/sweep.py", "configs/micro.yaml", "--why", "wolves starve"])
    assert cmd == "uv run python scripts/sweep.py configs/micro.yaml --why 'wolves starve'"
