"""The replay embeds every ledger step with its events, and survives hostile text."""

from __future__ import annotations

import json
from pathlib import Path

from herdmind.plots.replay import replay_data, write_replay
from herdmind.world.log import EVENTS_FILE
from tests.plots.conftest import write_run


def test_replay_has_every_step_with_its_events(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path, "a", 0, [(2, 1), (1, 1)])
    event = {"step": 1, "kind": "death", "agent_id": 0, "species": "sheep",
             "cause": "eaten", "other_id": 100}  # fmt: skip
    (run_dir / EVENTS_FILE).write_text(json.dumps(event) + "\n", encoding="utf-8")

    data = replay_data(run_dir)

    assert [s["step"] for s in data["steps"]] == [0, 1]
    assert [len(s["animals"]) for s in data["steps"]] == [3, 2]
    assert data["steps"][0]["animals"][-1] == [100, 1, 0, 0, 5]  # wolf code 1
    assert data["steps"][0]["events"] == []
    assert data["steps"][1]["events"] == [event]


def test_write_replay_escapes_script_close(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path, "a", 0, [(1, 0)])
    event = {"step": 0, "kind": "death", "agent_id": 0, "species": "sheep",
             "cause": "</script><b>", "other_id": -1}  # fmt: skip
    (run_dir / EVENTS_FILE).write_text(json.dumps(event) + "\n", encoding="utf-8")

    html = write_replay(run_dir).read_text(encoding="utf-8")

    assert html.count("</script>") == 1
    assert "__DATA__" not in html
