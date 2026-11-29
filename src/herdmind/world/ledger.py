"""The ledger: the exact board after every step (step 0 = start), in ``ledger.jsonl``.

It is the one record of how the world looked, for replays, a UI and world
metrics. It holds the board, not RNG state, so it shows a run but cannot resume one.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from herdmind.world.model import WorldModel

GRASS, BARE = "#", "."
LEDGER_FILE = "ledger.jsonl"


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
        d = json.loads(line)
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


def read_ledger(run_dir: str | Path) -> list[BoardState]:
    """Every step's board from a run folder, in step order."""
    lines = (Path(run_dir) / LEDGER_FILE).read_text(encoding="utf-8").splitlines()
    return [BoardState.from_json(line) for line in lines]
