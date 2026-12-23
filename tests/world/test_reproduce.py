"""Rerunning a run from its folder: a seeded run must come out the same, line by line."""

from __future__ import annotations

import json

from herdmind.common.run import read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.log import DECISIONS_FILE, EVENTS_FILE
from herdmind.world.reproduce import first_difference, reproduce, run_dirs, why_not_rerun
from tests.specs import micro_spec


def _run(tmp_path, **changes):
    return run_experiment(micro_spec(steps=4, **changes), tmp_path / "20261222-try-x")


def test_a_seeded_run_reproduces(tmp_path):
    run = _run(tmp_path, seed=3, world_seed=3)
    result = reproduce(run, tmp_path / "work")
    assert result.same, result.reason
    assert run_dirs(run.parent) == [run] and run_dirs(run) == [run]


def test_a_changed_event_is_found_with_its_line_and_step(tmp_path):
    run = _run(tmp_path)
    lines = (run / EVENTS_FILE).read_text(encoding="utf-8").splitlines()
    first_later = next(i for i, x in enumerate(lines) if json.loads(x)["step"] > 0)
    rec = json.loads(lines[first_later])
    rec["agent_id"] += 1000
    lines[first_later] = json.dumps(rec)
    (run / EVENTS_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = reproduce(run, tmp_path / "work")
    assert not result.same and not result.skipped
    assert result.reason == (
        f"{EVENTS_FILE}: first difference on line {first_later + 1} (step {rec['step']})"
    )


def test_timing_and_cache_flags_are_not_compared(tmp_path):
    run = _run(tmp_path)
    copy = tmp_path / "copy.jsonl"
    rows = [json.loads(x) for x in (run / DECISIONS_FILE).read_text(encoding="utf-8").splitlines()]
    for r in rows:
        r["latency_s"], r["cached"] = 99.0, not r.get("cached")
    copy.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    copy = copy.rename(tmp_path / DECISIONS_FILE)
    assert first_difference(run / DECISIONS_FILE, copy) == ""
    rows[-1]["probs"] = list(reversed(rows[-1]["probs"]))
    copy.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert "first difference" in first_difference(run / DECISIONS_FILE, copy)


def test_a_shorter_file_is_a_difference(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text('{"step": 1}\n{"step": 2}\n', encoding="utf-8")
    b.write_text('{"step": 1}\n', encoding="utf-8")
    assert first_difference(a, b) == "a.jsonl: 2 lines recorded, 1 in the rerun"


def test_only_complete_runs_on_the_current_patch_are_rerun(tmp_path):
    meta = read_meta(_run(tmp_path))
    version = meta["patch"]["version"]
    assert why_not_rerun(meta, version) == ""
    assert "only the current patch 9.9.9" in why_not_rerun(meta, "9.9.9")
    assert "not complete" in why_not_rerun({**meta, "status": "failed"}, version)


def test_an_old_patch_run_is_reported_not_rerun(tmp_path):
    run = _run(tmp_path)
    meta = read_meta(run) | {"patch": {"version": "0.0.1", "overrides": {}}}
    (run / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    result = reproduce(run, tmp_path / "work")
    assert result.skipped and not result.same and "patch 0.0.1" in result.reason
    assert not (tmp_path / "work").exists()  # nothing was rerun


def _edit(run, file, change):
    from omegaconf import OmegaConf

    cfg = OmegaConf.load(run / file) if file.endswith(".yaml") else None
    if cfg is not None:
        change(cfg)
        OmegaConf.save(cfg, run / file)
    else:
        meta = json.loads((run / file).read_text(encoding="utf-8"))
        change(meta)
        (run / file).write_text(json.dumps(meta), encoding="utf-8")


def test_a_decider_run_is_skipped_not_different(tmp_path):
    run = _run(tmp_path)
    _edit(run, "config.yaml", lambda c: setattr(c.brains, "sheep", "decider"))
    result = reproduce(run, tmp_path / "work")
    assert result.skipped and "decider" in result.reason


def test_a_changed_profile_is_named_before_any_rerun(tmp_path):
    run = _run(tmp_path)
    _edit(run, "meta.json", lambda m: m["brains"]["wolf"].update(params_hash="00000000"))
    result = reproduce(run, tmp_path / "work")
    assert not result.same and result.reason == "the rules profile 'default' changed since the run"
    assert not (tmp_path / "work").exists()


def test_a_corrupt_line_is_a_difference_not_a_crash(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text('{"step": 1}\n{"step": 2', encoding="utf-8")
    b.write_text('{"step": 1}\n{"step": 2}\n', encoding="utf-8")
    assert first_difference(a, b) == "a.jsonl: line 2 is not valid JSON"
    broken = tmp_path / "run"
    broken.mkdir()
    (broken / "meta.json").write_text("{", encoding="utf-8")
    assert reproduce(broken, tmp_path / "work").reason.startswith("cannot read the run")
