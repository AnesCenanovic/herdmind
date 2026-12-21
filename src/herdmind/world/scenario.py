"""Scenarios: events scheduled in the middle of a run (drought, ice age, new wolves).

A scenario (``configs/scenarios/<name>.yaml``) is laid over any current world. It changes
no world number, so the world stays the current patch, but the run is not a plain run of
it: it is named ``<world>~<scenario>`` and its meta.json records the whole scenario.

Events are not announced. The briefing is written once per run and states the world's
normal laws, so an animal meets a drought only through what it perceives (bare cells, less
energy). While an event lasts, the briefing's regrowth time or energy burn is therefore
out of date; say so when reporting scenario results.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.common.run import check_name_part
from herdmind.encoding.state import PLURAL
from herdmind.world.spec import SPECIES, WorldSpec

SCENARIOS_DIR = CONFIGS_DIR / "scenarios"


@dataclass(frozen=True)
class ClimateEvent:
    """A spell of harder conditions: a drought slows the grass, an ice age also costs energy."""

    start: int  # first step it applies to
    duration: int  # steps it lasts
    grass_slowdown: int  # regrowth timers tick only every this many steps (1 = normal)
    extra_metabolism: int  # energy every animal burns per step on top of its law (0 = normal)

    def __post_init__(self) -> None:
        if min(self.start, self.duration, self.grass_slowdown) < 1 or self.extra_metabolism < 0:
            raise ValueError(
                "start, duration and grass_slowdown must be at least 1, extra_metabolism 0"
            )

    def active(self, step: int) -> bool:
        """Whether ``step`` falls inside the spell."""
        return self.start <= step < self.start + self.duration

    def grass_grows(self, step: int) -> bool:
        """Whether regrowth timers tick on ``step``, which must be inside the spell."""
        return (step - self.start + 1) % self.grass_slowdown == 0


@dataclass(frozen=True)
class ArrivalEvent:
    """Animals added on random cells at the start of a step, with their start energy."""

    step: int
    species: str
    count: int

    def __post_init__(self) -> None:
        if self.species not in SPECIES:
            raise ValueError(f"unknown species {self.species!r}; known: {SPECIES}")
        if min(self.step, self.count) < 1:
            raise ValueError("step and count must be at least 1")


@dataclass(frozen=True)
class Scenario:
    """A named schedule of events. The YAML states both lists, empty ones included."""

    name: str
    about: str
    climate: list[ClimateEvent]
    arrivals: list[ArrivalEvent]

    def __post_init__(self) -> None:
        check_name_part(self.name)  # it becomes part of the run name
        if not (self.climate or self.arrivals):
            raise ValueError(f"scenario {self.name!r} has no events")
        for a, b in pairwise(sorted(self.climate, key=lambda e: e.start)):
            if b.start < a.start + a.duration:
                raise ValueError(f"climate events overlap at step {b.start}")

    def climate_at(self, step: int) -> ClimateEvent | None:
        """The spell ``step`` falls in, if any; spells never overlap."""
        return next((e for e in self.climate if e.active(step)), None)

    def check_fits(self, spec: WorldSpec) -> None:
        """Refuse a run too short for an event, which would then silently never happen.

        Raises:
            ValueError: If an event starts after the run's last step.
        """
        starts = [e.start for e in self.climate] + [e.step for e in self.arrivals]
        if max(starts) > spec.steps:
            raise ValueError(
                f"scenario {self.name!r} has an event at step {max(starts)}, "
                f"but the run ends at step {spec.steps}"
            )

    def describe(self) -> list[str]:
        """The schedule in plain English, for people only: the animals are not told."""
        out = [f"Scenario: {self.name} (not announced to the animals)."]
        for e in self.climate:
            effects = []
            if e.grass_slowdown > 1:
                effects.append(f"grass grows back {e.grass_slowdown} times slower")
            if e.extra_metabolism:
                effects.append(f"every animal burns {e.extra_metabolism} more energy per step")
            what = " and ".join(effects) or "nothing changes"
            out.append(f"Steps {e.start} to {e.start + e.duration - 1}: {what}.")
        out += [f"Step {e.step}: {e.count} {PLURAL[e.species]} arrive." for e in self.arrivals]
        return out


def load_scenario(name: str, scenarios_dir: str | Path = SCENARIOS_DIR) -> Scenario:
    """Load ``<scenarios_dir>/<name>.yaml``.

    Raises:
        ValueError: If the scenario's ``name`` is not its file name.
    """
    scenario = load_config(Path(scenarios_dir) / f"{name}.yaml", Scenario)
    if scenario.name != name:
        raise ValueError(f"{name}.yaml: name {scenario.name!r} must be the file name")
    return scenario
