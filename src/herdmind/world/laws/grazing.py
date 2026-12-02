"""Grazing: the order in which the sheep that eat this step take the grass on their cell.

``apply(world, grazers) -> list[Animal]``. Each grazer takes one bite in this order, so
when several sheep eat on one cell only the bites that run out are contested: with
``max_bites`` 1 the first gets the cell's grass, with more bites the last ones may go without.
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
            if s.grid.max_bites == 1
            else "When several sheep eat on the same cell in one step, they take one bite "
            "each in random order; once the cell runs out of bites, the rest get none."
        ),
    ),
}
