"""App batches are demo batches; changed numbers run only as a saved variant."""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import pytest

from herdmind.app import jobs
from herdmind.app.worlds import Setup

RANDOM = {"sheep": {"brain": "random", "profile": "default"},
          "wolf": {"brain": "rules", "profile": "default"}}  # fmt: skip
PLAIN = jobs.JobRequest(Setup("micro", {}, RANDOM, 0, 0, 2), 2, "app-test", "a look", "")
CHANGED = {"species": {"wolf": {"count": 7}}}


@pytest.fixture(autouse=True)
def _one_variant(monkeypatch: pytest.MonkeyPatch) -> None:
    saved = [{"name": "wolves7", "world": "micro", "overrides": CHANGED}]
    monkeypatch.setattr(jobs, "variants", lambda: saved)


def test_sweep_command_redoes_the_batch() -> None:
    req = replace(PLAIN, setup=replace(PLAIN.setup, overrides=CHANGED), variant="wolves7")
    cmd = jobs.sweep_command(req)
    assert cmd.startswith("uv run python scripts/sweep.py configs/micro.yaml --batch demo-app-test")
    assert "--brains sheep=random wolf=rules" in cmd
    assert cmd.endswith("--variant configs/local/variants/wolves7.yaml")


@pytest.mark.parametrize(
    "req",
    [
        replace(PLAIN, slug="Bad Slug"),
        replace(PLAIN, seeds=0),
        replace(PLAIN, why=" "),
        replace(PLAIN, setup=replace(PLAIN.setup, overrides=CHANGED)),  # loose overrides
        replace(
            PLAIN,
            setup=replace(PLAIN.setup, overrides={"species": {"wolf": {"count": 8}}}),
            variant="wolves7",
        ),  # not what the variant says
    ],  # fmt: skip
)
def test_check_refuses(req: jobs.JobRequest) -> None:
    with pytest.raises(ValueError):
        jobs.check(req)


def test_check_takes_a_saved_variant() -> None:
    jobs.check(replace(PLAIN, setup=replace(PLAIN.setup, overrides=CHANGED), variant="wolves7"))


def test_a_batch_runs_every_seed(tmp_path: Path) -> None:
    j = jobs.Jobs(tmp_path)
    job = j.start(PLAIN)
    assert job.batch.endswith("-demo-app-test")
    deadline = time.monotonic() + 30
    while job.status == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
    [view] = j.view()
    assert (view["status"], view["done"], view["error"]) == ("complete", 2, "")
