"""What an animal senses, and the torus geometry behind it.

Perception is the world's half of the question engine: it decides *what* an
animal knows; ``encoding/`` decides how that is written down.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from herdmind.encoding.state import HERE, PLURAL, Perception, Sighting

if TYPE_CHECKING:
    import numpy as np

    from herdmind.world.agents import Animal
    from herdmind.world.model import WorldModel
    from herdmind.world.spec import LawsConfig

_KIND_ORDER = {"wolf": 0, "sheep": 1, "grass": 2}


def wrap_delta(a: int | np.ndarray, b: int | np.ndarray, size: int) -> int | np.ndarray:
    """Shortest signed step from a to b on a ring of ``size``; ints or numpy arrays.

    The one torus distance for the whole repo (perception and the world metrics), so
    "near" means the same everywhere. A tie on an even ring goes the positive way.
    """
    half = (size - 1) // 2
    return (b - a + half) % size - half


def direction(dx: int, dy: int) -> str:
    # Lossy on purpose: diagonals collapse onto the longer axis; ties go vertical.
    if abs(dy) >= abs(dx):
        return "south" if dy > 0 else "north"
    return "east" if dx > 0 else "west"


def animals_near(
    world: WorldModel,
    species: str,
    x: int,
    y: int,
    radius: int = 1,
    exclude: Animal | None = None,
) -> list[Animal]:
    """Animals of ``species`` within ``radius`` cells (Chebyshev, so diagonals count)."""
    g = world.spec.grid
    return [
        o
        for o in world.animals(species)
        if o is not exclude
        and max(abs(wrap_delta(x, o.x, g.width)), abs(wrap_delta(y, o.y, g.height))) <= radius
    ]


def counted_radii(laws: LawsConfig) -> tuple[int, ...]:
    """Radii at which this world's laws count neighbours, so an animal can sense those counts.

    ``herd_odds`` turns on the sheep within ``pack_radius`` of the prey and ``contagious`` on
    the others of a kind within ``contagion_radius``. ``group_odds`` is left out on purpose:
    the herd world's text stays as its Jev logs recorded it.

    The counts are centred on the perceiving animal. For a sheep that is exactly what
    ``herd_odds`` counts around it as prey; a wolf's count only approximates the herd around
    the sheep it targets. Radii are Chebyshev, like the laws, while "in sight" is Manhattan
    vision, so a diagonal neighbour can be within 1 cell yet out of sight when vision is 1.
    """
    radii = set()
    if laws.predation == "herd_odds":
        radii.add(laws.pack_radius)
    if laws.disease == "contagious":
        radii.add(laws.contagion_radius)
    return tuple(sorted(radii))


def perceive(world: WorldModel, a: Animal) -> Perception:
    """Nearest thing of each kind, and how many of each species, within vision (Manhattan).

    An animal on the same cell is seen as ``here``: sharing a cell is what the
    predation laws turn on. Grass on the own cell is
    reported by ``grass_here`` instead, so it is not a sighting.

    Equally near things of one kind are a tie, and the run's RNG picks among them with
    equal chance. Keeping the first one found made the scan order a bias: grass was
    scanned north first, so tied grass was always reported north, and Jev's sheep (which
    follow the reported grass) drifted north (docs/research/perception-tiebreak.md).
    """
    g, r = world.spec.grid, world.traits(a.species).vision
    best: dict[str, Sighting] = {}
    ties: dict[str, int] = {}  # how many equally near things of each kind were seen so far
    seen = dict.fromkeys(PLURAL, 0)  # both species always, so the text keeps one shape

    def consider(kind: str, x: int, y: int) -> None:
        dx, dy = wrap_delta(a.x, x, g.width), wrap_delta(a.y, y, g.height)
        dist = abs(dx) + abs(dy)
        if dist > r:
            return
        if kind in seen:
            seen[kind] += 1
        if kind in best and dist > best[kind].distance:
            return
        if kind in best and dist == best[kind].distance:
            ties[kind] += 1
            # Reservoir sampling: the n-th tied thing replaces the pick with chance 1/n,
            # so each of them is reported with equal chance whatever the scan order.
            if world.rng.integers(ties[kind]):
                return
        else:
            ties[kind] = 1
        best[kind] = Sighting(kind, dist, direction(dx, dy) if dist else HERE)

    for o in world.animals():
        if o is not a:
            consider(o.species, o.x, o.y)
    if a.species == "sheep":
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                x, y = (a.x + dx) % g.width, (a.y + dy) % g.height
                if (dx, dy) != (0, 0) and world.bites[y, x]:
                    consider("grass", x, y)
    sightings = tuple(sorted(best.values(), key=lambda s: _KIND_ORDER[s.kind]))
    grass_here = int(world.bites[a.y, a.x]) if a.species == "sheep" else None
    laws = world.spec.laws
    near = tuple(
        (radius, kind, len(animals_near(world, kind, a.x, a.y, radius=radius, exclude=a)))
        for radius in counted_radii(laws)
        for kind in PLURAL
    )
    ready = None
    if laws.breeding == "needs_mate":
        # A copy of the test in world/laws/breeding.py `_needs_mate` (own kind, in sight,
        # at its breed_threshold); the law is balance-owned, so keep the two in step.
        t = world.traits(a.species)
        ready = sum(
            o is not a
            and o.energy >= t.breed_threshold
            and abs(wrap_delta(a.x, o.x, g.width)) + abs(wrap_delta(a.y, o.y, g.height)) <= r
            for o in world.animals(a.species)
        )
    return Perception(
        a.species,
        a.energy,
        grass_here,
        sightings,
        tuple(seen.items()),
        world.spec.grid.max_bites,
        near,
        ready,
    )
