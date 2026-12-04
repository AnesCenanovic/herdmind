"""The world declaration: one YAML file describes a whole world.

Traits say *how much* (energy, speed, chances); laws say *what happens* and read
the traits, so numbers stay tweakable and logic stays swappable.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from typing import Any

from herdmind.brains.registry import DEFAULT_PROFILE
from herdmind.world.laws import FAMILIES

SPECIES = ("sheep", "wolf")
# Options per animal: 4 * speed moves + stay (+ eat for sheep); speed 3 gives a sheep 14.
MAX_SPEED = 3


@dataclass(frozen=True)
class GridParams:
    width: int = 20
    height: int = 20
    grass_fraction: float = 0.5  # share of cells with grass at the start
    grass_regrow_steps: int = 10  # steps for a cell to grow back one bite
    max_bites: int = 1  # bites a full cell holds; each eat takes one (1 = all-or-nothing)

    def __post_init__(self) -> None:
        if min(self.width, self.height, self.grass_regrow_steps, self.max_bites) < 1:
            raise ValueError("width, height, grass_regrow_steps and max_bites must be at least 1")
        if not 0.0 <= self.grass_fraction <= 1.0:
            raise ValueError(f"grass_fraction must be in [0, 1], got {self.grass_fraction}")


@dataclass(frozen=True)
class SpeciesTraits:
    """Per-species numbers. Laws decide which of them matter in a given world."""

    count: int
    start_energy: int
    metabolism: int = 1  # energy burned per step
    speed: int = 1  # most cells crossed in one step
    vision: int = 4  # how far it sees (cells, Manhattan)
    energy_gain: int = 6  # per grass eaten (sheep) or sheep eaten (wolf)
    breed_threshold: int = 20  # "eagerness": energy needed before breeding
    breed_chance: float = 0.1  # per step, once over the threshold
    disease_chance: float = 0.0  # per step; used only by a disease law
    predation_success: float = 1.0  # per kill attempt; used only by predators
    # Shown verbatim to brains: an end ("stay alive"), never a strategy.
    goal: str = "stay alive and have offspring"

    def __post_init__(self) -> None:
        if not 1 <= self.speed <= MAX_SPEED:
            raise ValueError(f"speed must be 1..{MAX_SPEED}, got {self.speed}")
        for name in ("breed_chance", "disease_chance", "predation_success"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be in [0, 1], got {getattr(self, name)}")
        if self.count < 0 or self.start_energy <= 0 or self.vision < 0:
            raise ValueError("count >= 0, start_energy > 0 and vision >= 0 are required")
        if self.breed_threshold < 2:  # below 2 a child would be born with 0 energy
            raise ValueError(f"breed_threshold must be at least 2, got {self.breed_threshold}")


def _sheep() -> SpeciesTraits:
    return SpeciesTraits(count=40, start_energy=10, energy_gain=6, breed_threshold=20)


def _wolf() -> SpeciesTraits:
    return SpeciesTraits(
        count=8, start_energy=20, energy_gain=15, breed_threshold=40, breed_chance=0.05
    )


@dataclass(frozen=True)
class Species:
    sheep: SpeciesTraits = field(default_factory=_sheep)
    wolf: SpeciesTraits = field(default_factory=_wolf)

    def of(self, species: str) -> SpeciesTraits:
        return getattr(self, species)


@dataclass(frozen=True)
class LawsConfig:
    """Which variant of each law family holds. Kinds live in ``world/laws/``."""

    predation: str = "always_kill"
    pack_size: int = 2  # used by predation: pack
    # predation: pack, pack_share, group_odds — animals this close to the sheep count
    pack_radius: int = 1
    # predation: group_odds — kill chance +this per other wolf, -this per other sheep near the prey
    group_effect: float = 0.0
    kill_radius: int = 0  # a wolf can kill a sheep this many cells away (0 = same cell only)
    breeding: str = "split"
    mate_radius: int = 1  # breeding: needs_mate — a mate must be this close
    child_energy_share: float = 0.5  # share of the parent's energy the offspring takes
    disease: str = "none"
    contagion_radius: int = 1  # disease: contagious — neighbours this close raise the chance
    metabolism: str = "flat"
    move_cost: int = 1  # metabolism: movement — extra energy per cell moved
    grazing: str = "acting_order"
    # Sheep eat on the cell they end each step on, so there is no "eat" option.
    eat_on_arrival: bool = False

    def __post_init__(self) -> None:
        if self.pack_size < 1:
            raise ValueError(f"pack_size must be at least 1, got {self.pack_size}")
        for name in ("pack_radius", "mate_radius", "contagion_radius"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1, got {getattr(self, name)}")
        if self.kill_radius < 0:
            raise ValueError(f"kill_radius must be at least 0, got {self.kill_radius}")
        if not 0.0 <= self.group_effect <= 1.0:
            raise ValueError(f"group_effect must be in [0, 1], got {self.group_effect}")
        if not 0 < self.child_energy_share < 1:
            raise ValueError(f"child_energy_share must be in (0, 1), got {self.child_energy_share}")
        if self.move_cost < 0:
            raise ValueError(f"move_cost must be at least 0, got {self.move_cost}")
        for family, kinds in FAMILIES.items():
            kind = getattr(self, family)
            if kind not in kinds:
                raise ValueError(f"unknown {family} law {kind!r}; known: {sorted(kinds)}")


@dataclass(frozen=True)
class BrainChoice:
    """A brain and the profile (``configs/brains/<brain>/<profile>.yaml``) it loads."""

    brain: str = "rules"
    profile: str = DEFAULT_PROFILE

    def __post_init__(self) -> None:
        if not (isinstance(self.brain, str) and isinstance(self.profile, str)):
            raise TypeError(f"brain and profile must be strings, got {self}")


def _choice(value: object) -> BrainChoice:
    if isinstance(value, BrainChoice):
        return value
    if isinstance(value, str):
        return BrainChoice(value)
    if isinstance(value, Mapping):
        return BrainChoice(**value)  # an unknown key raises TypeError
    raise TypeError(f"a brain is a name or {{brain, profile}}, got {value!r}")


@dataclass(frozen=True)
class BrainsConfig:
    """Per species ``rules`` (profile ``default``) or ``{brain: rules, profile: <name>}``.

    Fields are ``Any`` because OmegaConf structured configs cannot type a
    str-or-dataclass union. They keep the form written in the YAML (so it merges
    and saves as written); ``__post_init__`` validates it and ``of`` normalises it.
    """

    sheep: Any = "rules"
    wolf: Any = "rules"

    def __post_init__(self) -> None:
        for f in fields(self):
            self.of(f.name)

    def of(self, species: str) -> BrainChoice:
        """The brain and profile ``species`` uses, whichever form the YAML wrote."""
        return _choice(getattr(self, species))


@dataclass(frozen=True)
class WorldSpec:
    """A whole world. ``world_seed`` fixes the starting map, ``seed`` everything after."""

    name: str = "micro"
    description: str = ""
    steps: int = 100
    seed: int = 0
    world_seed: int = 0
    grid: GridParams = field(default_factory=GridParams)
    species: Species = field(default_factory=Species)
    laws: LawsConfig = field(default_factory=LawsConfig)
    brains: BrainsConfig = field(default_factory=BrainsConfig)

    def __post_init__(self) -> None:
        share = self.laws.child_energy_share
        for f in fields(self.species):
            threshold = getattr(self.species, f.name).breed_threshold
            if math.floor(threshold * share) < 1:  # the child would be born dead
                raise ValueError(
                    f"{f.name}: breed_threshold {threshold} with child_energy_share {share} "
                    "gives a child 0 energy"
                )

    def brain_choices(self) -> dict[str, tuple[str, str]]:
        """Species -> ``(brain, profile)``, the form ``make_brains`` takes."""
        choices = {f.name: self.brains.of(f.name) for f in fields(self.brains)}
        return {s: (c.brain, c.profile) for s, c in choices.items()}


def with_brains(spec: WorldSpec, choices: Sequence[str]) -> WorldSpec:
    """``spec`` with brains swapped per ``species=brain[:profile]`` (e.g. ``wolf=jev``).

    Brains are not world numbers, so this is not a balance override: the run stays a
    current-patch run, and meta.json records the brains it used.

    Raises:
        ValueError: If a choice is not ``species=brain[:profile]``.
        TypeError: If the species is unknown.
    """
    swaps = {}
    for choice in choices:
        species, sep, brain = choice.partition("=")
        if not (sep and species and brain):
            raise ValueError(f"expected species=brain[:profile], got {choice!r}")
        name, _, profile = brain.partition(":")
        swaps[species] = {"brain": name, "profile": profile or DEFAULT_PROFILE}
    return replace(spec, brains=replace(spec.brains, **swaps))
