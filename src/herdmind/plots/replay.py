"""Replay a run as one self-contained HTML file, built from its ledger, events and decisions.

The ledger already records the exact board after every step, so a replay needs
no new log: this module only compacts it (grass + animals, no regrow timers),
adds each animal's next decision, and embeds it in a page with a play button and
a step slider. The file opens offline in any browser, so it can be attached to a
PR or shown in a demo. The same page, fed frame by frame, is the live view
(``demo/live.py``).

Frame ``s`` pairs board ``s`` with the decisions of step ``s + 1``: those were made
from exactly that board, so hovering an animal shows what it is about to do, and
the next frame shows what it did. The last frame of a run has no decisions.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict
from pathlib import Path

from herdmind.plots.style import SPECIES_COLORS
from herdmind.world.ledger import BoardState, read_ledger, read_terrain
from herdmind.world.log import DECISIONS_FILE, read_decisions, read_events

REPLAY_FILE = "replay.html"
TEMPLATE = Path(__file__).with_name("replay.html")  # the viewer page; __DATA__ marks the frames
SPECIES_CODE = {"sheep": 0, "wolf": 1}
MAX_LEVEL = 9  # a cell's grass is sent as one digit; more bites than this look full
PROB_DIGITS = 3  # shown as percentages; full precision stays in decisions.jsonl


class Labels:
    """Option labels as small integers, so a frame does not repeat "move north 1 cell"."""

    def __init__(self, labels: Iterable[str] = ()) -> None:
        self.names: list[str] = []
        self._ids: dict[str, int] = {}
        for label in labels:
            self.id(label)

    def id(self, label: str) -> int:
        if label not in self._ids:
            self._ids[label] = len(self.names)
            self.names.append(label)
        return self._ids[label]


def frame(
    board: BoardState,
    events: Iterable[Mapping],
    decisions: Iterable[Mapping],
    labels: Labels,
) -> dict:
    """One step as the page draws it.

    Args:
        board: The board after step ``board.step``.
        events: Births and deaths of that step, as event records.
        decisions: Decision records of step ``board.step + 1`` (made from this board);
            empty for the last step of a run.
        labels: Shared label table; new option labels are added to it.

    Returns:
        ``{"step", "grass", "animals", "events", "decisions"}``. An animal is
        ``[id, species code, x, y, energy]``; a decision is
        ``[id, option label ids, probs, chosen label id]`` with probs aligned to the
        options as the brain saw them (shuffled), and ``chosen`` the sampled option.
        ``grass`` is one string per row, a digit per cell: the bites left on it.
    """
    return {
        "step": board.step,
        "grass": ["".join(str(min(v, MAX_LEVEL)) for v in row) for row in board.bites],
        # Animals and decisions as short lists: a 100-step micro run is about 1 MB
        "animals": [
            [a.agent_id, SPECIES_CODE[a.species], a.x, a.y, a.energy] for a in board.animals
        ],
        "events": [dict(e) for e in events],
        "decisions": [
            [
                d["agent_id"],
                [labels.id(o) for o in d["options"]],
                [round(p, PROB_DIGITS) for p in d["probs"]],
                labels.id(d["chosen"]),
            ]
            for d in decisions
        ],
    }


def replay_data(run_dir: str | Path) -> dict:
    """The compact per-step record the page draws: grass rows, animals, events, decisions."""
    run_dir = Path(run_dir)
    events: dict[int, list[dict]] = {}
    for e in read_events(run_dir):
        events.setdefault(e.step, []).append(asdict(e))
    decisions: dict[int, list[dict]] = {}
    path = run_dir / DECISIONS_FILE
    for d in read_decisions(path) if path.is_file() else ():
        decisions.setdefault(d["step"], []).append(d)
    labels = Labels()
    boards = read_ledger(run_dir)
    steps = [
        frame(b, events.get(b.step, []), decisions.get(b.step + 1, []), labels) for b in boards
    ]
    return {
        "run": run_dir.name,
        "labels": labels.names,
        "steps": steps,
        "rock": read_terrain(run_dir),
        "live": False,
        "total_steps": boards[-1].step,
        # The fullest cell seen: older ledgers do not say how much a cell can hold.
        "max_bites": shown_max(max((v for b in boards for row in b.bites for v in row), default=1)),
    }


def shown_max(max_bites: int) -> int:
    """The digit the page draws as a full cell."""
    return max(1, min(max_bites, MAX_LEVEL))


def page(data: Mapping) -> str:
    """The viewer page with ``data`` embedded (``replay_data`` or a live view's first frame)."""
    # "</" inside the JSON would close the script tag early
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    for species, color in SPECIES_COLORS.items():  # the colours the figures use
        html = html.replace(f"__{species.upper()}_COLOR__", color)
    return html.replace("__DATA__", payload)


def write_replay(run_dir: str | Path) -> Path:
    """Write ``replay.html`` into the run folder and return its path."""
    run_dir = Path(run_dir)
    out = run_dir / REPLAY_FILE
    out.write_text(page(replay_data(run_dir)), encoding="utf-8")
    return out
