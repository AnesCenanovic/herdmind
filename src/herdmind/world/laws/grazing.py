"""Grazing: the order in which sheep that chose "eat" take the grass on their cell.

``apply(world, grazers) -> list[Animal]``. Grass is all-or-nothing per cell, so when
several sheep eat on one cell, the first in this order gets it all.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law


def _acting_order(world, grazers) -> list:
    return list(grazers)


def _random_order(world, grazers) -> list:
    return [grazers[i] for i in world.rng.permutation(len(grazers))]


KINDS = {
    # The original order (oldest sheep first); unsaid, so existing briefings stay unchanged.
    "acting_order": Law(_acting_order, lambda s: ""),
    "random_order": Law(
        _random_order,
        lambda s: (
            "When several sheep eat on the same cell in one step, one of them, "
            "chosen at random, gets all of its grass."
        ),
    ),
}
