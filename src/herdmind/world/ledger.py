"""The ledger: the exact board after every step (step 0 = start), in ``ledger.jsonl``.

It is the one record of how the world looked, for replays, a UI and world
metrics. It holds the board, not RNG state, so it shows a run but cannot resume one.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from herdmind.world.model import WorldModel

logger = logging.getLogger(__name__)

GRASS, BARE = "#", "."
LEDGER_FILE = "ledger.jsonl"
ROCK, OPEN = "^", "."
TERRAIN_FILE = "terrain.json"  # rock never changes, so it is written once, not per step


@dataclass(frozen=True)
class AnimalState:
    agent_id: int
    species: str
    x: int
    y: int
    energy: int


@dataclass(frozen=True)
class BoardState:
    """The whole board after ``step``. Grid rows are indexed by y (north at the top)."""

    step: int
    regrow: tuple[tuple[int, ...], ...]  # steps until the next bite grows; 0 = full
    animals: tuple[AnimalState, ...]  # living animals, sorted by id
    bites: tuple[tuple[int, ...], ...]  # grass left on each cell

    @property
    def grass(self) -> tuple[str, ...]:
        """One string per row, "#" any grass and "." bare; derived, so the ledger stores it once."""
        return tuple("".join(GRASS if v else BARE for v in row) for row in self.bites)

    def count(self, species: str) -> int:
        return sum(a.species == species for a in self.animals)

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, line: str) -> BoardState:
        return cls.from_dict(json.loads(line))

    @classmethod
    def from_dict(cls, d: dict) -> BoardState:
        regrow = tuple(tuple(r) for r in d["regrow"])
        # Ledgers from before partial grass have no bites: one bite, there when regrow is 0.
        bites = d.get("bites")
        if bites is None:
            bites = [[int(v == 0) for v in r] for r in regrow]
        return cls(
            step=d["step"],
            regrow=regrow,
            animals=tuple(AnimalState(**a) for a in d["animals"]),
            bites=tuple(tuple(r) for r in bites),
        )


def snapshot(world: WorldModel) -> BoardState:
    """Freeze the world as it is right now."""
    return BoardState(
        step=world.step_no,
        regrow=tuple(tuple(int(v) for v in row) for row in world.regrow),
        animals=tuple(
            AnimalState(a.unique_id, a.species, a.x, a.y, a.energy)
            for a in sorted(world.animals(), key=lambda a: a.unique_id)
        ),
        bites=tuple(tuple(int(v) for v in row) for row in world.bites),
    )


def terrain(world: WorldModel) -> tuple[str, ...]:
    """One string per row, "^" rock and "." open; empty for a world without rock."""
    if not world.spec.has_rock:
        return ()
    return tuple("".join(ROCK if v else OPEN for v in row) for row in world.rock)


def read_terrain(run_dir: str | Path) -> tuple[str, ...]:
    """``terrain`` of a run folder; empty if it has no ``terrain.json`` (no rock)."""
    path = Path(run_dir) / TERRAIN_FILE
    return tuple(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else ()


def read_ledger(run_dir: str | Path) -> list[BoardState]:
    """Every step's board from a run folder, in step order."""
    return [BoardState.from_dict(d) for d in read_jsonl(Path(run_dir) / LEDGER_FILE)]


def read_jsonl(path: Path) -> Iterator[dict]:
    """Yield the records of a JSON-lines log; a cut-off last line (killed run) is dropped.

    Every run log is read through here, so a killed run reads the same in each of them.

    Raises:
        json.JSONDecodeError: If a line other than the last is damaged.
    """
    with path.open(encoding="utf-8") as f:
        line = f.readline()
        while line:
            following = f.readline()
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    if following:  # damage in the middle is not a killed run
                        raise
                    logger.warning("%s: dropped a cut-off last line", path)
            line = following
