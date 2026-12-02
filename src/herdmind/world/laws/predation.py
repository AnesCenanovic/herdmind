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


def _chance(world, wolf, prey) -> tuple:
    return (wolf,) if world.rng.random() < world.traits("wolf").predation_success else ()


def _pack_members(world, prey) -> list:
    return animals_near(world, "wolf", prey.x, prey.y, radius=world.spec.laws.pack_radius)


def _pack(world, wolf, prey) -> tuple:
    if len(_pack_members(world, prey)) < world.spec.laws.pack_size:
        return ()
    return _chance(world, wolf, prey)


def _pack_share(world, wolf, prey) -> tuple:
    """Like ``pack``, but every wolf that counted toward the pack eats; the killer first."""
    pack = _pack_members(world, prey)
    if len(pack) < world.spec.laws.pack_size or not _chance(world, wolf, prey):
        return ()
    return (wolf, *(o for o in pack if o is not wolf))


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


def _meet(s) -> str:
    """Kills happen wherever the two end up after moving, whoever moved onto whom."""
    r = s.laws.kill_radius
    where = "on the same cell as a sheep" if r == 0 else f"within {cells(r)} of a sheep"
    return f"A wolf that ends a step {where} "


def _pack_text(s) -> str:
    return (
        _meet(s) + f"can only kill it when at least {s.laws.pack_size} wolves are within "
        f"{cells(s.laws.pack_radius)} of the sheep, and then succeeds "
        f"{pct(s.species.wolf.predation_success)} of the time."
    )


KINDS = {
    "always_kill": Law(_always_kill, lambda s: _meet(s) + "always kills and eats it."),
    "chance": Law(
        _chance,
        lambda s: (
            _meet(s) + f"kills and eats it {pct(s.species.wolf.predation_success)} of the time."
        ),
    ),
    "pack": Law(_pack, _pack_text),
    "pack_share": Law(
        _pack_share,
        lambda s: (
            _pack_text(s) + f" The {s.species.wolf.energy_gain} energy of the kill is split "
            f"evenly among all wolves within {cells(s.laws.pack_radius)} of the sheep; "
            + ("the wolf on the sheep's cell" if s.laws.kill_radius == 0 else "the killer")
            + " gets any remainder."
        ),
    ),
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
}
