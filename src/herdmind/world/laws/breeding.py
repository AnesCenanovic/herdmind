"""Breeding: whether an animal has one offspring this step.

``apply(world, animal) -> bool``. The world then gives the child ``child_energy_share``
of the parent's energy.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, pct
from herdmind.world.perception import wrap_delta


def _split(world, a) -> bool:
    t = world.traits(a.species)
    return a.energy >= t.breed_threshold and world.rng.random() < t.breed_chance


def _needs_mate(world, a) -> bool:
    """Like ``split``, but only with a mate: another of its kind it can see (within its
    ``vision``, Manhattan, as perception counts) that is itself at its ``breed_threshold``.

    The mate pays nothing and may breed in the same step on its own roll: there are no
    sexes and no cooldown, so a mate is a condition, not a cost.
    """
    t = world.traits(a.species)
    if a.energy < t.breed_threshold:
        return False
    g = world.spec.grid
    has_mate = any(
        o is not a
        and o.energy >= t.breed_threshold
        and abs(wrap_delta(a.x, o.x, g.width)) + abs(wrap_delta(a.y, o.y, g.height)) <= t.vision
        for o in world.animals(a.species)
    )
    return has_mate and world.rng.random() < t.breed_chance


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
