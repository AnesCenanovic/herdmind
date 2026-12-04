"""Metabolism: how much energy an animal burns this step.

``apply(world, animal) -> int``.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law


def _flat(world, a) -> int:
    return world.traits(a.species).metabolism


KINDS = {
    "flat": Law(_flat, lambda s: "Animals burn the same energy every step, whatever they do."),
}
