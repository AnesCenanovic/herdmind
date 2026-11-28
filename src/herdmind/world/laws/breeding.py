"""Breeding: whether an animal has one offspring this step.

``apply(world, animal) -> bool``. The world then gives the child ``child_energy_share``
of the parent's energy.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, cells, pct
from herdmind.world.perception import count_near


def _split(world, a) -> bool:
    t = world.traits(a.species)
    return a.energy >= t.breed_threshold and world.rng.random() < t.breed_chance


def _needs_mate(world, a) -> bool:
    has_mate = (
        count_near(world, a.species, a.x, a.y, radius=world.spec.laws.mate_radius, exclude=a) > 0
    )
    return has_mate and _split(world, a)


def _child(s) -> str:
    return f"The offspring takes {pct(s.laws.child_energy_share)} of the parent's energy."


KINDS = {
    "split": Law(
        _split,
        lambda s: "An animal with enough energy may have one offspring on its own. " + _child(s),
    ),
    "needs_mate": Law(
        _needs_mate,
        lambda s: (
            "An animal with enough energy may have one offspring, but only while "
            f"another animal of its kind is within {cells(s.laws.mate_radius)}. " + _child(s)
        ),
    ),
}
