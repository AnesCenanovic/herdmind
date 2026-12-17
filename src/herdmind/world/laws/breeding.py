"""Breeding: whether an animal has one offspring this step.

``apply(world, animal) -> bool``. The world then gives the child ``child_energy_share``
of the parent's energy.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, pct
from herdmind.world.perception import ready_mates


def _split(world, a) -> bool:
    t = world.traits(a.species)
    return a.energy >= t.breed_threshold and world.rng.random() < t.breed_chance


def _needs_mate(world, a) -> bool:
    """Like ``split``, but only with a mate: another of its kind it can see that is itself
    at its ``breed_threshold`` (``ready_mates``, the count the animal is told).

    The mate pays nothing and may breed in the same step on its own roll: there are no
    sexes and no cooldown, so a mate is a condition, not a cost.
    """
    t = world.traits(a.species)
    if a.energy < t.breed_threshold or not ready_mates(world, a):
        return False  # no mate, no draw
    return world.rng.random() < t.breed_chance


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
            "An animal with enough energy may have one offspring only while another animal "
            "of its kind that it can see also has enough energy to breed. "
            "That partner loses no energy and may have its own offspring in the same step. "
            + _child(s)
        ),
    ),
}
