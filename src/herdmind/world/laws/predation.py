"""Predation: what happens when a wolf ends the moves within reach of a sheep.

Reach is ``laws.kill_radius`` (0: the same cell).
``apply(world, wolf, prey) -> tuple[Animal, ...]``: the wolves that eat the sheep;
empty if it survives. The world splits the wolf ``energy_gain`` evenly among them.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, cells, pct
from herdmind.world.perception import animals_near


def _always_kill(world, wolf, prey) -> tuple:
    return (wolf,)


def _group_odds(world, wolf, prey) -> tuple:
    """Kill chance rises by ``group_effect`` per other wolf, falls by it per other sheep.

    Both counted within ``pack_radius`` of the prey, so grouping helps either side alike.
    """
    r = world.spec.laws.pack_radius
    wolves = len(animals_near(world, "wolf", prey.x, prey.y, radius=r, exclude=wolf))
    sheep = len(animals_near(world, "sheep", prey.x, prey.y, radius=r, exclude=prey))
    chance = world.traits("wolf").predation_success + world.spec.laws.group_effect * (
        wolves - sheep
    )
    return (wolf,) if world.rng.random() < min(1.0, max(0.0, chance)) else ()


def herd_protection(laws, other_sheep: int) -> float:
    """How much a herd lowers the kill chance: nothing below ``herd_min_others`` other sheep."""
    if other_sheep < laws.herd_min_others:
        return 0.0
    return laws.herd_effect + laws.herd_extra_effect * (other_sheep - laws.herd_min_others)


def _herd_odds(world, wolf, prey) -> tuple:
    """Kill chance +``group_effect`` per other wolf; sheep lower it only as a herd.

    Asymmetric because wolves are far fewer than sheep: one sheep more counts for less
    than one wolf more. Both counted within ``pack_radius`` of the prey.
    """
    laws = world.spec.laws
    r = laws.pack_radius
    wolves = len(animals_near(world, "wolf", prey.x, prey.y, radius=r, exclude=wolf))
    sheep = len(animals_near(world, "sheep", prey.x, prey.y, radius=r, exclude=prey))
    chance = (
        world.traits("wolf").predation_success
        + laws.group_effect * wolves
        - herd_protection(laws, sheep)
    )
    return (wolf,) if world.rng.random() < min(1.0, max(0.0, chance)) else ()


def _meet(s) -> str:
    """Kills happen wherever the two end up after moving, whoever moved onto whom."""
    r = s.laws.kill_radius
    where = "on the same cell as a sheep" if r == 0 else f"within {cells(r)} of a sheep"
    return f"A wolf that ends a step {where} "


KINDS = {
    "always_kill": Law(_always_kill, lambda s: _meet(s) + "always kills and eats it."),
    "group_odds": Law(
        _group_odds,
        lambda s: (
            _meet(s)
            + f"kills and eats it with a chance of {pct(s.species.wolf.predation_success)}, "
            f"plus {pct(s.laws.group_effect)} for every other wolf and minus "
            f"{pct(s.laws.group_effect)} for every other sheep within {cells(s.laws.pack_radius)} "
            "of that sheep, never below 0% or above 100%."
        ),
    ),
    "herd_odds": Law(
        _herd_odds,
        lambda s: (
            _meet(s)
            + f"kills and eats it with a chance of {pct(s.species.wolf.predation_success)}, "
            f"plus {pct(s.laws.group_effect)} for every other wolf within "
            f"{cells(s.laws.pack_radius)} of that sheep. For a sheep with at least "
            f"{s.laws.herd_min_others} other sheep within {cells(s.laws.pack_radius)}, that "
            f"chance is {pct(s.laws.herd_effect)} lower, and "
            f"{pct(s.laws.herd_extra_effect)} lower again for every other sheep beyond "
            f"{s.laws.herd_min_others}. The chance is never below 0% or above 100%."
        ),
        needs=("herd_min_others", "herd_effect", "herd_extra_effect"),
    ),
}
