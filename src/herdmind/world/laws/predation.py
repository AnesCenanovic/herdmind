"""Predation: what happens when a wolf and a sheep share a cell after the moves.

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


# Kills happen wherever the two share a cell after moving, whoever moved onto whom.
_MEET = "A wolf that ends a step on the same cell as a sheep "


def _pack_text(s) -> str:
    return (
        _MEET + f"can only kill it when at least {s.laws.pack_size} wolves are within "
        f"{cells(s.laws.pack_radius)} of the sheep, and then succeeds "
        f"{pct(s.species.wolf.predation_success)} of the time."
    )


KINDS = {
    "always_kill": Law(_always_kill, lambda s: _MEET + "always kills and eats it."),
    "chance": Law(
        _chance,
        lambda s: _MEET + f"kills and eats it {pct(s.species.wolf.predation_success)} of the time.",
    ),
    "pack": Law(_pack, _pack_text),
    "pack_share": Law(
        _pack_share,
        lambda s: (
            _pack_text(s) + f" The {s.species.wolf.energy_gain} energy of the kill is split "
            f"evenly among all wolves within {cells(s.laws.pack_radius)} of the sheep; "
            "the wolf on the sheep's cell gets any remainder."
        ),
    ),
}
