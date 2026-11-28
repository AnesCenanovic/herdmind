"""Predation: what happens when a wolf and a sheep share a cell after the moves.

``apply(world, wolf, prey) -> bool``: True if the sheep dies.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, cells, pct
from herdmind.world.perception import count_near


def _always_kill(world, wolf, prey) -> bool:
    return True


def _chance(world, wolf, prey) -> bool:
    return world.rng.random() < world.traits("wolf").predation_success


def _pack(world, wolf, prey) -> bool:
    wolves = count_near(world, "wolf", prey.x, prey.y, radius=world.spec.laws.pack_radius)
    return wolves >= world.spec.laws.pack_size and _chance(world, wolf, prey)


# Kills happen wherever the two share a cell after moving, whoever moved onto whom.
_MEET = "A wolf that ends a step on the same cell as a sheep "
KINDS = {
    "always_kill": Law(_always_kill, lambda s: _MEET + "always kills and eats it."),
    "chance": Law(
        _chance,
        lambda s: _MEET + f"kills and eats it {pct(s.species.wolf.predation_success)} of the time.",
    ),
    "pack": Law(
        _pack,
        lambda s: (
            _MEET + "can only kill it when at least "
            f"{s.laws.pack_size} wolves are within {cells(s.laws.pack_radius)} of the sheep, "
            "and then succeeds "
            f"{pct(s.species.wolf.predation_success)} of the time."
        ),
    ),
}
