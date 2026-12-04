"""Breeding: whether an animal has one offspring this step.

``apply(world, animal) -> bool``. The world then gives the child ``child_energy_share``
of the parent's energy.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, pct


def _split(world, a) -> bool:
    t = world.traits(a.species)
    return a.energy >= t.breed_threshold and world.rng.random() < t.breed_chance


def _child(s) -> str:
    return f"The offspring takes {pct(s.laws.child_energy_share)} of the parent's energy."


KINDS = {
    "split": Law(
        _split,
        lambda s: "An animal with enough energy may have one offspring on its own. " + _child(s),
    ),
}
