"""The generated starting map: rock ridges, grass islands, and loosely grouped animals.

A world with a ``layout`` block starts here instead of with everything scattered
uniformly. Only ``world_seed`` drives it. Ridges, islands and groups land anywhere on the
torus with equal chance, so no place or compass direction is favoured; the same rules
place both species, apart from herds starting on grass and wolves out of their sight.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from herdmind.encoding.actions import DIRECTIONS
from herdmind.world.perception import wrap_delta

if TYPE_CHECKING:
    from herdmind.world.spec import LayoutParams, WorldSpec

MAX_TRIES = 200  # maps drawn before giving up; a world that needs more has impossible numbers
_HEADINGS = tuple(DIRECTIONS.values())

Cell = tuple[int, int]  # (x, y)


@dataclass(frozen=True)
class Layout:
    """A starting map; the arrays are indexed ``[y, x]``."""

    rock: np.ndarray
    grass: np.ndarray
    starts: dict[str, list[Cell]]


def make_layout(spec: WorldSpec, rng: np.random.Generator) -> Layout:
    """Draw maps until one has all walkable cells connected and room for the wolves.

    Raises:
        ValueError: If no map out of ``MAX_TRIES`` fits.
    """
    p = spec.layout
    if p is None:
        raise ValueError(f"world {spec.name!r} has no layout block")
    for _ in range(MAX_TRIES):
        rock = _ridges(p, spec.grid.width, spec.grid.height, rng)
        if rock is None or not connected(~rock):
            continue
        grass = _islands(p, ~rock, spec.grid.grass_fraction, rng)
        sheep = _place(p, spec.species.sheep.count, p.sheep_groups, ~rock, grass, rng)
        free = ~rock
        for x, y in sheep:
            free &= _offsets(x, y, rock.shape, _manhattan) >= p.wolf_gap
        if spec.species.wolf.count and not free.any():
            continue
        wolves = _place(p, spec.species.wolf.count, p.wolf_groups, free, free, rng)
        return Layout(rock, grass, {"sheep": sheep, "wolf": wolves})
    raise ValueError(
        f"no valid map in {MAX_TRIES} tries: lower layout.rock_fraction or layout.wolf_gap, "
        "or raise layout.ridge_turn"
    )


def connected(walkable: np.ndarray) -> bool:
    """Whether every walkable cell can be reached from every other, one step at a time."""
    cells = np.argwhere(walkable)
    if not len(cells):
        return False
    height, width = walkable.shape
    todo, seen = [tuple(cells[0])], {tuple(cells[0])}
    while todo:
        y, x = todo.pop()
        for dx, dy in _HEADINGS:
            nxt = ((y + dy) % height, (x + dx) % width)
            if walkable[nxt] and nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return len(seen) == len(cells)


def _ridges(
    p: LayoutParams, width: int, height: int, rng: np.random.Generator
) -> np.ndarray | None:
    """Random walks that mostly keep their heading and never turn back, so rock forms lines.

    None if a walk gets stuck on rock it already laid (one that never turns circles its row).
    """
    rock = np.zeros((height, width), dtype=bool)
    total = round(p.rock_fraction * rock.size)
    for i in range(p.ridges):
        target = total * (i + 1) // p.ridges
        x, y = int(rng.integers(width)), int(rng.integers(height))
        dx, dy = _HEADINGS[rng.integers(len(_HEADINGS))]
        for _ in range(rock.size):  # far more steps than a ridge needs
            if rock.sum() >= target:
                break
            rock[y, x] = True
            if rng.random() < p.ridge_turn:
                side = 1 if rng.random() < 0.5 else -1  # left or right, equally likely
                dx, dy = dy * side, dx * side
            x, y = (x + dx) % width, (y + dy) % height
    return rock if rock.sum() >= total else None


def _manhattan(dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
    return np.abs(dx) + np.abs(dy)


def _offsets(x: int, y: int, shape: tuple[int, int], norm=np.hypot) -> np.ndarray:
    """Every cell's distance from ``(x, y)`` on the torus."""
    height, width = shape
    dx = wrap_delta(x, np.arange(width), width)
    dy = wrap_delta(y, np.arange(height), height)
    return norm(dx[None, :], dy[:, None])


def _pick(mask: np.ndarray, rng: np.random.Generator, weights: np.ndarray | None = None) -> Cell:
    """A random cell of ``mask``, uniform or by ``weights``."""
    cells = np.argwhere(mask)
    p = None
    if weights is not None:
        w = weights[mask]  # same row-major order as argwhere
        p = w / w.sum()
    y, x = cells[rng.choice(len(cells), p=p)]
    return int(x), int(y)


def _islands(
    p: LayoutParams, walkable: np.ndarray, fraction: float, rng: np.random.Generator
) -> np.ndarray:
    """Grass on the ``fraction`` of walkable cells nearest an island centre, rough-edged."""
    centres = [_pick(walkable, rng) for _ in range(p.grass_islands)]
    dist = np.min([_offsets(x, y, walkable.shape) for x, y in centres], axis=0)
    dist = np.where(walkable, dist + rng.normal(0.0, p.grass_roughness, dist.shape), np.inf)
    grass = np.zeros(walkable.size, dtype=bool)
    grass[np.argsort(dist, axis=None)[: round(fraction * walkable.sum())]] = True
    return grass.reshape(walkable.shape)


def _place(
    p: LayoutParams,
    count: int,
    groups: int,
    allowed: np.ndarray,
    centres_on: np.ndarray,
    rng: np.random.Generator,
) -> list[Cell]:
    """Cells for ``count`` animals: a share alone anywhere, the rest near a group's centre."""
    if not count:
        return []
    alone = round(p.loner_share * count)
    centres = [
        _pick(centres_on if centres_on.any() else allowed, rng) for _ in range(min(groups, count))
    ]
    out = [_pick(allowed, rng) for _ in range(alone)]
    for _ in range(count - alone):
        x, y = centres[rng.integers(len(centres))]
        near = _offsets(x, y, allowed.shape)
        out.append(_pick(allowed, rng, np.exp(-((near / p.group_spread) ** 2) / 2)))
    return out
