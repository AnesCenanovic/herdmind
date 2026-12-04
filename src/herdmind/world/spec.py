"""The world declaration: one YAML file describes a whole world.

Traits say *how much* (energy, speed, chances); laws say *what happens* and read
the traits, so numbers stay tweakable and logic stays swappable. World numbers and law
kinds have no defaults here: every world YAML states them all, so the YAML is the one
place a number lives and a code change cannot move a world silently.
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
    width: int
    height: int
    grass_fraction: float  # share of cells with grass at the start
    grass_regrow_steps: int  # steps for a cell to grow back one bite
    max_bites: int  # bites a full cell holds; each eat takes one (1 = all-or-nothing)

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
    metabolism: int  # energy burned per step
    speed: int  # most cells crossed in one step
    vision: int  # how far it sees (cells, Manhattan)
    energy_gain: int  # per grass eaten (sheep) or sheep eaten (wolf)
    breed_threshold: int  # "eagerness": energy needed before breeding
    breed_chance: float  # per step, once over the threshold
    predation_success: float  # per kill attempt; used only by predators
    # Shown verbatim to brains: an end ("stay alive"), never a strategy.
    goal: str

    def __post_init__(self) -> None:
        if not 1 <= self.speed <= MAX_SPEED:
            raise ValueError(f"speed must be 1..{MAX_SPEED}, got {self.speed}")
        for name in ("breed_chance", "predation_success"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be in [0, 1], got {getattr(self, name)}")
        if self.count < 0 or self.start_energy <= 0 or self.vision < 0:
            raise ValueError("count >= 0, start_energy > 0 and vision >= 0 are required")
        if self.metabolism < 0 or self.energy_gain < 0:
            raise ValueError("metabolism and energy_gain must be at least 0")
        if self.breed_threshold < 2:  # below 2 a child would be born with 0 energy
            raise ValueError(f"breed_threshold must be at least 2, got {self.breed_threshold}")


@dataclass(frozen=True)
class Species:
    sheep: SpeciesTraits
    wolf: SpeciesTraits

    def of(self, species: str) -> SpeciesTraits:
        return getattr(self, species)


@dataclass(frozen=True)
class LawsConfig:
    """Which variant of each law family holds. Kinds live in ``world/laws/``."""

    predation: str
    # predation: group_odds — animals this close to the sheep count; also the world metrics radius
    pack_radius: int
    # predation: group_odds and herd_odds — kill chance +this per other wolf near the prey;
    # group_odds also -this per other sheep near the prey
    group_effect: float
    kill_radius: int  # a wolf can kill a sheep this many cells away (0 = same cell only)
    breeding: str
    child_energy_share: float  # share of the parent's energy the offspring takes
    disease: str
    metabolism: str
    grazing: str
    # Sheep eat on the cell they end each step on, so there is no "eat" option.
    eat_on_arrival: bool
    # Numbers only some laws read (each law's ``needs``); a world whose laws do not read
    # one leaves it out, so adding a law here never changes how other worlds resolve.
    # predation: herd_odds — a sheep with at least this many other sheep near it is a herd
    herd_min_others: int | None = None
    # predation: herd_odds — a herd lowers the kill chance by this at herd_min_others others,
    herd_effect: float | None = None
    # and by this more for every other sheep beyond herd_min_others
    herd_extra_effect: float | None = None
    # breeding: needs_mate — a mate (also over its breed_threshold) must be this close
    mate_radius: int | None = None
    # disease: contagious — chance to die per step = disease_base + disease_per_neighbour
    # × (others of its kind within contagion_radius), at most 1
    disease_base: float | None = None
    disease_per_neighbour: float | None = None
    contagion_radius: int | None = None

    def __post_init__(self) -> None:
        if self.pack_radius < 1:
            raise ValueError(f"pack_radius must be at least 1, got {self.pack_radius}")
        if self.kill_radius < 0:
            raise ValueError(f"kill_radius must be at least 0, got {self.kill_radius}")
        if not 0.0 <= self.group_effect <= 1.0:
            raise ValueError(f"group_effect must be in [0, 1], got {self.group_effect}")
        if not 0 < self.child_energy_share < 1:
            raise ValueError(f"child_energy_share must be in (0, 1), got {self.child_energy_share}")
        for family, kinds in FAMILIES.items():
            kind = getattr(self, family)
            if kind not in kinds:
                raise ValueError(f"unknown {family} law {kind!r}; known: {sorted(kinds)}")
            missing = [n for n in kinds[kind].needs if getattr(self, n) is None]
            if missing:
                raise ValueError(f"{family} law {kind!r} needs {missing}")
        for name in ("herd_effect", "herd_extra_effect", "disease_base", "disease_per_neighbour"):
            value = getattr(self, name)
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1], got {value}")
        for name in ("herd_min_others", "mate_radius", "contagion_radius"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be at least 0, got {value}")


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


@dataclass(frozen=True, kw_only=True)
class WorldSpec:
    """A whole world. ``world_seed`` fixes the starting map, ``seed`` everything after.

    Only ``description`` and ``brains`` have defaults: neither is a world number, and
    brains are swapped per run anyway (``with_brains``).
    """

    name: str
    description: str = ""
    steps: int
    seed: int
    world_seed: int
    grid: GridParams
    species: Species
    laws: LawsConfig
    brains: BrainsConfig = field(default_factory=BrainsConfig)

    def __post_init__(self) -> None:
        if self.steps < 1 or min(self.seed, self.world_seed) < 0:
            raise ValueError("steps must be at least 1, seed and world_seed at least 0")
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
