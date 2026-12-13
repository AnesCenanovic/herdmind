"""The replay embeds every ledger step with its events, and survives hostile text."""

from __future__ import annotations

import json
from pathlib import Path

from herdmind.plots.replay import Labels, frame, replay_data, write_replay
from herdmind.world.ledger import BoardState
from herdmind.world.log import DECISIONS_FILE, EVENTS_FILE
from tests.plots.conftest import write_run


def test_replay_has_every_step_with_its_events(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path, "a", 0, [(2, 1), (1, 1)])
    event = {"step": 1, "kind": "death", "agent_id": 0, "species": "sheep",
             "cause": "eaten", "other_id": 100}  # fmt: skip
    (run_dir / EVENTS_FILE).write_text(json.dumps(event) + "\n", encoding="utf-8")

    data = replay_data(run_dir)

    assert [s["step"] for s in data["steps"]] == [0, 1]
    assert [len(s["animals"]) for s in data["steps"]] == [3, 2]
    most = max(int(v) for s in data["steps"] for row in s["grass"] for v in row)
    assert data["max_bites"] == max(1, most)
    assert data["total_steps"] == 1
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
    assert "__DATA__" not in html and "_COLOR__" not in html


def _decision(step: int, agent_id: int, options: list[str], probs: list[float], chosen: str):
    return {"step": step, "agent_id": agent_id, "species": "sheep", "brain": "rules",
            "model_version": "rules-test", "state_text": "", "options": options,
            "probs": probs, "chosen": chosen, "latency_s": 0.0, "cached": False}  # fmt: skip


def test_frame_shows_the_decisions_made_from_its_board(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path, "a", 0, [(1, 0), (1, 0)])
    lines = [
        _decision(1, 0, ["stay in place", "move north 1 cell"], [0.25, 0.75], "stay in place"),
        _decision(2, 0, ["move north 1 cell", "stay in place"], [1.0, 0.0], "move north 1 cell"),
    ]
    (run_dir / DECISIONS_FILE).write_text(
        "".join(json.dumps(d) + "\n" for d in lines), encoding="utf-8"
    )

    data = replay_data(run_dir)

    assert data["labels"] == ["stay in place", "move north 1 cell"]
    # board 0 with step 1's decision (made from board 0); options keep the brain's order
    assert data["steps"][0]["decisions"] == [[0, [0, 1], [0.25, 0.75], 0]]
    assert data["steps"][1]["decisions"] == [[0, [1, 0], [1.0, 0.0], 1]]


def test_replay_without_decisions_still_renders(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path, "a", 0, [(1, 0)])

    data = replay_data(run_dir)

    assert data["steps"][0]["decisions"] == [] and data["labels"] == []


def test_frame_sends_the_bites_left_on_each_cell() -> None:
    board = BoardState(step=0, regrow=((0, 4, 2),), animals=(), bites=((3, 1, 0),))

    assert frame(board, [], [], Labels())["grass"] == ["310"]
    many = BoardState(step=0, regrow=((0,),), animals=(), bites=((12,),))
    assert frame(many, [], [], Labels())["grass"] == ["9"]  # one character per cell, always
