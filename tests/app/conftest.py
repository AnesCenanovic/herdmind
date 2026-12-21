"""App tests reuse the fake run folders of the plots tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from herdmind.common.run import open_batch
from herdmind.world.log import EVENTS_FILE
from tests.plots.conftest import _no_git, write_run  # noqa: F401 (_no_git is an autouse fixture)


def write_events(run_dir: Path, events: list[dict]) -> None:
    lines = [json.dumps({"cause": "", "other_id": -1} | e) for e in events]
    (run_dir / EVENTS_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def runs_dir(tmp_path: Path) -> Path:
    """One logged batch with two seeds of world "a", and one older folder with no batch.json."""
    d = tmp_path / "runs"
    batch = open_batch(d, "try-smoke", "two seeds", "cmd")
    for seed in (0, 1):
        run = write_run(batch, "a", seed, [(2, 1), (2, 1), (2, 1)])
        write_events(run, [
            {"step": 0, "kind": "birth", "agent_id": 1, "species": "sheep"},
            {"step": 0, "kind": "birth", "agent_id": 2, "species": "sheep"},
            {"step": 0, "kind": "birth", "agent_id": 9, "species": "wolf"},
            {"step": 1, "kind": "birth", "agent_id": 3, "species": "sheep", "other_id": 1},
            {"step": 2, "kind": "death", "agent_id": 1, "species": "sheep", "cause": "eaten"},
            {"step": 2, "kind": "death", "agent_id": 2, "species": "sheep", "cause": "eaten"},
            {"step": 2, "kind": "death", "agent_id": 9, "species": "wolf", "cause": "starved"},
        ] if seed == 0 else [
            {"step": 0, "kind": "birth", "agent_id": 1, "species": "sheep"},
            {"step": 0, "kind": "birth", "agent_id": 9, "species": "wolf"},
        ])  # fmt: skip
    (d / "old-folder").mkdir()
    return d
