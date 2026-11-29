"""The world in plain English, for people (UI, run folders) and for brains."""

from __future__ import annotations

from herdmind.encoding.state import PLURAL
from herdmind.world.laws import make_laws
from herdmind.world.laws.base import cells, pct
from herdmind.world.spec import SPECIES, SpeciesTraits, WorldSpec

_FOOD = {"sheep": "grass", "wolf": "sheep"}


def describe_species(species: str, t: SpeciesTraits) -> list[str]:
    name = PLURAL[species].capitalize()
    return [
        f"{name} start with {t.start_energy} energy and burn {t.metabolism} energy per step.",
        f"{name} move up to {cells(t.speed)} per step in a straight line and see up to "
        f"{cells(t.vision)} away, counted along rows and columns.",
        f"{name} gain {t.energy_gain} energy for each {_FOOD[species]} they eat.",
        f"{name} with at least {t.breed_threshold} energy breed with a "
        f"{pct(t.breed_chance)} chance per step.",
    ]


def _brain(spec: WorldSpec, species: str) -> str:
    c = spec.brains.of(species)
    return f"{c.brain} ({c.profile} profile)"


def _grazing_fact(spec: WorldSpec) -> str:
    """How sheep eat; the original sentence when grass is all-or-nothing and eating a choice."""
    g = spec.grid
    where = (
        "Sheep eat the grass on the cell where they end each step, whether they moved or stayed"
        if spec.laws.eat_on_arrival
        else "Sheep eat grass on their own cell"
    )
    if g.max_bites == 1:
        return f"{where}; eaten grass grows back after {g.grass_regrow_steps} steps."
    return (
        f"{where}. A cell holds up to {g.max_bites} bites of grass; each time a sheep eats "
        f"it takes one bite, and a cell short of bites grows one back every "
        f"{g.grass_regrow_steps} steps."
    )


def _world_facts(spec: WorldSpec) -> list[str]:
    g = spec.grid
    return [
        f"The world is a {g.width} by {g.height} grid whose edges wrap around.",
        _grazing_fact(spec),
        "An animal whose energy reaches 0 dies.",
        "Each step, all animals move at once; then sheep eat, then wolves hunt.",
        'Distances "within N cells" include the diagonal cells.',
        *(d for law in make_laws(spec.laws).values() if (d := law.describe(spec))),
        *(line for s in SPECIES for line in describe_species(s, spec.species.of(s))),
    ]


def briefing(spec: WorldSpec, species: str) -> str:
    """What every animal of ``species`` is told about its world and its goal."""
    goal = spec.species.of(species).goal
    return "\n".join([*_world_facts(spec), f"You are a {species}. Your goal: {goal}."])


def describe_world(spec: WorldSpec) -> str:
    """The full declaration in English, including what the animals are not told."""
    counts = ", ".join(f"{spec.species.of(s).count} {PLURAL[s]}" for s in SPECIES)
    header = [f"World: {spec.name}"]
    if spec.description:
        header.append(spec.description)
    return "\n".join(
        [
            *header,
            f"It starts with {counts} and runs for {spec.steps} steps.",
            f"Layout seed {spec.world_seed}, run seed {spec.seed}.",
            f"Brains: sheep use {_brain(spec, 'sheep')}, wolves use {_brain(spec, 'wolf')}.",
            *_world_facts(spec),
            *(f"Goal of {PLURAL[s]}: {spec.species.of(s).goal}." for s in SPECIES),
        ]
    )
