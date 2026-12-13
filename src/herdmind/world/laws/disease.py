"""Disease: whether an animal dies of illness this step.

``apply(world, animal) -> bool``: True if it dies.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law, cells, fine_pct
from herdmind.world.perception import animals_near


def _none(world, a) -> bool:
    return False


def disease_chance(laws, neighbours: int) -> float:
    """Chance to die this step with ``neighbours`` others of the own kind near; at most 1."""
    return min(1.0, laws.disease_base + laws.disease_per_neighbour * neighbours)


def _contagious(world, a) -> bool:
    """The same law for both species; it weighs most where a kind crowds together."""
    laws = world.spec.laws
    near = animals_near(world, a.species, a.x, a.y, radius=laws.contagion_radius, exclude=a)
    return world.rng.random() < disease_chance(laws, len(near))


KINDS = {
    "none": Law(_none, lambda s: "There is no disease."),
    "contagious": Law(
        _contagious,
        lambda s: (
            f"Each step, every animal dies of disease with a chance of "
            f"{fine_pct(s.laws.disease_base)}, plus {fine_pct(s.laws.disease_per_neighbour)} "
            f"for every other animal of its kind within {cells(s.laws.contagion_radius)} of it."
        ),
        needs=("disease_base", "disease_per_neighbour", "contagion_radius"),
    ),
}
