"""What an animal senses, and the torus geometry behind it.

Perception is the world's half of the question engine: it decides *what* an
animal knows; ``encoding/`` decides how that is written down.
"""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
from functools import cache
from typing import TYPE_CHECKING

from herdmind.encoding.actions import DIRECTIONS
from herdmind.encoding.state import HERE, PLURAL, Perception, Sighting

if TYPE_CHECKING:
    import numpy as np

    from herdmind.world.agents import Animal
    from herdmind.world.model import WorldModel
    from herdmind.world.spec import GridParams, LawsConfig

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


@cache
def _crossed(dx: int, dy: int) -> tuple[tuple[int, int], ...]:
    """Cells strictly between (0, 0) and (dx, dy) whose inside the straight line passes through.

    The line joins the two cell centres; touching a corner is not passing through. It is
    plain geometry in exact fractions, with no rounding ties, so the cells are the same
    seen from either end and no direction is favoured.
    """

    def inside(centre: int, d: int) -> tuple[Fraction, Fraction] | None:
        # Share of the way (0..1) during which this coordinate is inside the cell.
        if d == 0:
            return (Fraction(0), Fraction(1)) if centre == 0 else None
        ends = sorted((Fraction(2 * centre - 1, 2 * d), Fraction(2 * centre + 1, 2 * d)))
        return ends[0], ends[1]

    out = []
    for cx in range(min(0, dx), max(0, dx) + 1):
        for cy in range(min(0, dy), max(0, dy) + 1):
            h, v = inside(cx, dx), inside(cy, dy)
            if (cx, cy) in ((0, 0), (dx, dy)) or h is None or v is None:
                continue
            if max(h[0], v[0], Fraction(0)) < min(h[1], v[1], Fraction(1)):
                out.append((cx, cy))
    return tuple(out)


def can_see(world: WorldModel, ax: int, ay: int, dx: int, dy: int) -> bool:
    """Whether no rock lies between ``(ax, ay)`` and the cell ``(dx, dy)`` away from it.

    Range is the caller's business. It works both ways: if A can see B, B can see A.
    """
    if not world.spec.has_rock:
        return True
    g = world.spec.grid
    return not any(
        world.rock[(ay + cy) % g.height, (ax + cx) % g.width] for cx, cy in _crossed(dx, dy)
    )


def _either_way(world: WorldModel, dx: int, dy: int) -> str:
    """``direction``, but an exact diagonal is a coin flip between its two axes."""
    if abs(dx) == abs(dy) and world.rng.integers(2):
        dy = 0
    return direction(dx, dy)


class PositionIndex:
    """The animals of a frozen board by cell, so a nearby search reads only nearby cells.

    Without it every perception scans every animal, so a step costs animals squared;
    with it a perception costs the cells within reach. Build one when the board stops
    changing and drop it when it changes again: the questions of a step are asked
    before anyone moves, and the world keeps one as ``positions`` through the hunt
    (each eaten sheep is taken off with ``remove``) and the disease and breeding rolls.

    ``around`` hands animals back in the order they were given, so code that walks them
    (and draws tie-breaks from the run's RNG as it goes) does exactly what a full scan
    did: runs stay bit-identical to the scan this replaces.
    """

    def __init__(self, animals: Iterable[Animal], grid: GridParams) -> None:
        self.width, self.height = grid.width, grid.height
        self._cells: dict[tuple[int, int], list[tuple[int, Animal]]] = {}
        for order, a in enumerate(animals):
            self._cells.setdefault((a.x, a.y), []).append((order, a))

    def around(self, x: int, y: int, reach: int) -> list[Animal]:
        """Every animal within ``reach`` cells on both axes (a square; callers filter further).

        The square wraps around the torus; a reach wider than the grid visits each
        column or row once.
        """
        xs = {(x + d) % self.width for d in range(-reach, reach + 1)}
        ys = {(y + d) % self.height for d in range(-reach, reach + 1)}
        found = [e for cx in xs for cy in ys for e in self._cells.get((cx, cy), ())]
        return [a for _, a in sorted(found, key=lambda e: e[0])]

    def remove(self, a: Animal) -> None:
        """Take a dead animal off the board; the others keep their order."""
        cell = (a.x, a.y)
        self._cells[cell] = [e for e in self._cells.get(cell, ()) if e[1] is not a]


def animals_near(
    world: WorldModel,
    species: str,
    x: int,
    y: int,
    radius: int = 1,
    exclude: Animal | None = None,
    index: PositionIndex | None = None,
) -> list[Animal]:
    """Animals of ``species`` within ``radius`` cells (Chebyshev, so diagonals count).

    With an ``index`` of the current board only nearby cells are read; the answer and
    its order are the same as without. Without one, the world's ``positions`` index is
    used while a phase keeps one (the laws call this without knowing about indexes),
    and every animal is scanned otherwise.
    """
    g = world.spec.grid
    if index is None:
        index = world.positions
    pool = world.animals(species) if index is None else index.around(x, y, radius)
    return [
        o
        for o in pool
        if o.species == species
        and o is not exclude
        and max(abs(wrap_delta(x, o.x, g.width)), abs(wrap_delta(y, o.y, g.height))) <= radius
    ]


def counted_radii(laws: LawsConfig) -> tuple[int, ...]:
    """Radii at which this world's laws count neighbours, so an animal can sense those counts.

    ``herd_odds`` and ``group_odds`` turn on the animals within ``pack_radius`` of the prey,
    and ``contagious`` on the others of a kind within ``contagion_radius``.

    The counts are centred on the perceiving animal. For a sheep that is exactly what
    ``herd_odds`` counts around it as prey; a wolf's count only approximates the herd around
    the sheep it targets. Radii are Chebyshev, like the laws, while "in sight" is Manhattan
    vision, so a diagonal neighbour can be within 1 cell yet out of sight when vision is 1.
    """
    radii = set()
    if laws.predation in ("herd_odds", "group_odds"):
        radii.add(laws.pack_radius)
    if laws.disease == "contagious":
        radii.add(laws.contagion_radius)
    return tuple(sorted(radii))


def ready_mates(world: WorldModel, a: Animal, index: PositionIndex | None = None) -> int:
    """How many others of ``a``'s kind it can see that are at their ``breed_threshold``.

    Uses the world's ``positions`` index while a phase keeps one, like ``animals_near``.
    """
    t, g = world.traits(a.species), world.spec.grid
    if index is None:
        index = world.positions
    pool = world.animals(a.species) if index is None else index.around(a.x, a.y, t.vision)
    n = 0
    for o in pool:
        if o is a or o.species != a.species or o.energy < t.breed_threshold:
            continue
        dx, dy = wrap_delta(a.x, o.x, g.width), wrap_delta(a.y, o.y, g.height)
        n += abs(dx) + abs(dy) <= t.vision and can_see(world, a.x, a.y, dx, dy)
    return n


def perceive(world: WorldModel, a: Animal, index: PositionIndex | None = None) -> Perception:
    """Nearest thing of each kind, and how many of each species, within vision (Manhattan).

    Rock hides what is behind it. With ``hearing``, animals out of sight that moved in the
    last step are counted by rough direction; an exact diagonal is a coin flip, so neither
    axis is favoured, and directions are listed in random order.

    An animal on the same cell is seen as ``here``: sharing a cell is what the
    predation laws turn on. Grass on the own cell is
    reported by ``grass_here`` instead, so it is not a sighting.

    Equally near things of one kind are a tie, and the run's RNG picks among them with
    equal chance. Keeping the first one found made the scan order a bias: grass was
    scanned north first, so tied grass was always reported north, and Jev's sheep (which
    follow the reported grass) drifted north (docs/research/perception-tiebreak.md).

    ``index`` is the board's ``PositionIndex``; the world passes one per step so a step
    does not scan every animal once per animal. Without it one is built for this call.
    """
    g, r = world.spec.grid, world.traits(a.species).vision
    hearing = world.traits(a.species).hearing
    if index is None:
        index = PositionIndex(world.animals(), g)
    best: dict[str, Sighting] = {}
    ties: dict[str, int] = {}  # how many equally near things of each kind were seen so far
    seen = dict.fromkeys(PLURAL, 0)  # both species always, so the text keeps one shape
    heard = {kind: dict.fromkeys(DIRECTIONS, 0) for kind in PLURAL}

    def consider(kind: str, x: int, y: int) -> None:
        dx, dy = wrap_delta(a.x, x, g.width), wrap_delta(a.y, y, g.height)
        dist = abs(dx) + abs(dy)
        if dist > r or not can_see(world, a.x, a.y, dx, dy):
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
        way = HERE
        if dist:
            fair = world.spec.fair_diagonals
            way = _either_way(world, dx, dy) if fair else direction(dx, dy)
        best[kind] = Sighting(kind, dist, way)

    def listen(o: Animal) -> None:
        dx, dy = wrap_delta(a.x, o.x, g.width), wrap_delta(a.y, o.y, g.height)
        dist = abs(dx) + abs(dy)
        if not o.moved or dist > hearing or (dist <= r and can_see(world, a.x, a.y, dx, dy)):
            return
        heard[o.species][_either_way(world, dx, dy)] += 1

    for o in index.around(a.x, a.y, r):
        if o is not a:
            consider(o.species, o.x, o.y)
    if hearing is not None:
        for o in index.around(a.x, a.y, max(r, hearing)):
            if o is not a:
                listen(o)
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
        (radius, kind, len(animals_near(world, kind, a.x, a.y, radius, exclude=a, index=index)))
        for radius in counted_radii(laws)
        for kind in PLURAL
    )
    ready = ready_mates(world, a, index) if laws.breeding == "needs_mate" else None
    rock_beside, sounds = None, ()
    if world.spec.has_rock or hearing is not None:
        compass = [list(DIRECTIONS)[i] for i in world.rng.permutation(len(DIRECTIONS))]
        if world.spec.has_rock:
            rock_beside = tuple(d for d in compass if world.is_rock(a.x, a.y, *DIRECTIONS[d]))
        if hearing is not None:
            sounds = tuple(
                (kind, tuple((d, by[d]) for d in compass if by[d])) for kind, by in heard.items()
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
        rock_beside,
        sounds,
    )
