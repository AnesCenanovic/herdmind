"""Perceptions as text: what an animal senses, rendered without advice.

``render`` and ``parse`` are inverses so the rules brain can read the very text
other brains read; it never gets a side channel into the world.

The wording is final with patch 1.0.5: every final run and both Jev datasets use it.
Changing it changes every brain's input, so it is a shared contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

NONE = "none"  # an empty list of directions
_ROCK = "rock next to you: "
HERE = "here"  # direction of a sighting on the animal's own cell (distance 0)
PLURAL = {"sheep": "sheep", "wolf": "wolves"}  # shared with the briefing's wording


@dataclass(frozen=True)
class Sighting:
    """Nearest thing of one kind within vision, e.g. ``wolf 2 cells north`` or ``wolf here``."""

    kind: str
    distance: int
    direction: str


@dataclass(frozen=True)
class Perception:
    species: str
    energy: int
    grass_here: int | None  # bites on the own cell (a bool reads as 0/1); None: no grazing
    sightings: tuple[Sighting, ...] = ()
    # (species, how many within vision), the animal itself not counted; a count, not a
    # direction, so a brain can tell a lone neighbour from a crowd.
    in_sight: tuple[tuple[str, int], ...] = ()
    grass_max: int = 1  # bites a full cell holds; 1 keeps the plain yes/no wording
    # (radius, species, how many within that radius, Chebyshev so diagonals count), the
    # animal itself not counted. Only radii a law of the world counts at, so worlds whose
    # laws count no neighbours keep the text they always had.
    near: tuple[tuple[int, str, int], ...] = ()
    # Others of the own kind in sight that have enough energy to breed; None when breeding
    # needs no partner, so the line is absent.
    ready_in_sight: int | None = None
    # Directions in which the next cell is rock; None in a world without rock (no line).
    rock_beside: tuple[str, ...] | None = None
    # (species, ((direction, how many), ...)): animals out of sight that moved in the last
    # step; empty in a world without hearing (no lines).
    heard: tuple[tuple[str, tuple[tuple[str, int], ...]], ...] = ()

    def nearest(self, kind: str) -> Sighting | None:
        return next((s for s in self.sightings if s.kind == kind), None)


def render(p: Perception) -> str:
    lines = [f"species: {p.species}", f"energy: {p.energy}"]
    if p.grass_here is not None:
        if p.grass_max == 1:
            lines.append(f"grass here: {'yes' if p.grass_here else 'no'}")
        else:
            lines.append(f"grass here: {p.grass_here} of {p.grass_max}")
    for s in p.sightings:
        if s.direction == HERE:
            lines.append(f"{s.kind} {HERE}")
        else:
            unit = "cell" if s.distance == 1 else "cells"
            lines.append(f"{s.kind} {s.distance} {unit} {s.direction}")
    lines += [f"{PLURAL[kind]} in sight: {n}" for kind, n in p.in_sight]
    for r, kind, n in p.near:
        unit = "cell" if r == 1 else "cells"
        lines.append(f"{PLURAL[kind]} within {r} {unit}: {n}")
    if p.ready_in_sight is not None:
        lines.append(f"{PLURAL[p.species]} in sight ready to breed: {p.ready_in_sight}")
    if p.rock_beside is not None:
        lines.append(_ROCK + (", ".join(p.rock_beside) or NONE))
    for kind, counts in p.heard:
        where = ", ".join(f"{n} {d}" for d, n in counts) or NONE
        lines.append(f"{PLURAL[kind]} heard beyond sight: {where}")
    return "\n".join(lines)


_HEARD = re.compile(r"^(\w+) heard beyond sight: (.+)$")
_SIGHTING = re.compile(r"^(\w+) (\d+) cells? (north|south|east|west)$")
_SIGHTING_HERE = re.compile(rf"^(\w+) {HERE}$")
_BITES = re.compile(r"^(\d+) of (\d+)$")
_IN_SIGHT = re.compile(r"^(\w+) in sight: (\d+)$")
_NEAR = re.compile(r"^(\w+) within (\d+) cells?: (\d+)$")
_READY = re.compile(r"^(\w+) in sight ready to breed: (\d+)$")
_SINGULAR = {plural: kind for kind, plural in PLURAL.items()}


def parse(text: str) -> Perception:
    species, energy, grass, grass_max = "", 0, None, 1
    sightings, in_sight, near, ready = [], [], [], None
    rock, heard = None, []
    for line in text.splitlines():
        if line.startswith("species: "):
            species = line.removeprefix("species: ")
        elif line.startswith("energy: "):
            energy = int(line.removeprefix("energy: "))
        elif line.startswith("grass here: "):
            amount = line.removeprefix("grass here: ")
            if m := _BITES.match(amount):
                grass, grass_max = int(m[1]), int(m[2])
            else:
                grass = amount == "yes"
        elif m := _SIGHTING.match(line):
            sightings.append(Sighting(m[1], int(m[2]), m[3]))
        elif m := _SIGHTING_HERE.match(line):
            sightings.append(Sighting(m[1], 0, HERE))
        elif (m := _IN_SIGHT.match(line)) and m[1] in _SINGULAR:
            in_sight.append((_SINGULAR[m[1]], int(m[2])))
        elif (m := _NEAR.match(line)) and m[1] in _SINGULAR:
            near.append((int(m[2]), _SINGULAR[m[1]], int(m[3])))
        elif (m := _READY.match(line)) and _SINGULAR.get(m[1]) == species:
            ready = int(m[2])
        elif line.startswith(_ROCK):
            where = line.removeprefix(_ROCK)
            rock = () if where == NONE else tuple(where.split(", "))
        elif (m := _HEARD.match(line)) and m[1] in _SINGULAR:
            pairs = [] if m[2] == NONE else [part.split(" ") for part in m[2].split(", ")]
            heard.append((_SINGULAR[m[1]], tuple((d, int(n)) for n, d in pairs)))
        else:
            raise ValueError(f"unparseable perception line: {line!r}")
    return Perception(
        species,
        energy,
        grass,
        tuple(sightings),
        tuple(in_sight),
        grass_max,
        tuple(near),
        ready,
        rock,
        tuple(heard),
    )
