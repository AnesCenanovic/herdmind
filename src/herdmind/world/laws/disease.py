"""Disease: whether an animal dies of illness this step.

``apply(world, animal) -> bool``: True if it dies.
"""

from __future__ import annotations

from herdmind.world.laws.base import Law


def _none(world, a) -> bool:
    return False


KINDS = {
    "none": Law(_none, lambda s: "There is no disease."),
}
