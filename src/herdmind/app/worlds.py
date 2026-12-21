"""Worlds for the app's builder: presets, catalogue setups, local variants and brains.

The builder starts from a current world (``configs/<world>.yaml``) and sends back only the
numbers that differ from it, as overrides. Those never touch ``configs/*.yaml``: the world
YAMLs belong to balance sessions. Saved, they become a variant in the gitignored
``configs/local/variants/<name>.yaml``, the same overrides file ``sweep.py --variant``
reads. The file's first line names the world it was made from (``# world: islands``), so
the builder can open it again; ``sweep.py`` ignores the comment.

A run made from a builder setup is a current-patch run when it has no overrides, and a
variant run (``<world>~<variant>``) otherwise, as with ``--variant``.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any

from omegaconf import OmegaConf

from herdmind.brains.registry import brain_profiles, make_brains
from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.common.run import check_name_part
from herdmind.plots.replay import Labels, frame, shown_max
from herdmind.world.catalogue import CATALOGUE_DIR, setups
from herdmind.world.laws import FAMILIES
from herdmind.world.ledger import terrain
from herdmind.world.model import WorldModel
from herdmind.world.patch import apply_overrides, current_patch
from herdmind.world.spec import (
    SPECIES,
    GridParams,
    LawsConfig,
    LayoutParams,
    SpeciesTraits,
    WorldSpec,
)

logger = logging.getLogger(__name__)

VARIANTS_DIR = CONFIGS_DIR / "local" / "variants"
_WORLD_LINE = re.compile(r"#\s*world:\s*([A-Za-z0-9-]+)")
_VARIANT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")  # also a valid run-name part
# Paid brains have a spend cap in their profile; the app asks before running one.
SPEND_CAP = "max_cost_usd"


@dataclass(frozen=True)
class Setup:
    """What the builder sends to preview, run or save a world."""

    base: str  # a current world, configs/<base>.yaml
    overrides: dict[str, Any]  # world numbers that differ from the base, nested as in the YAML
    brains: dict[str, dict[str, str]]  # species -> {brain, profile}
    seed: int
    world_seed: int
    steps: int

    @classmethod
    def from_json(cls, body: Mapping[str, Any]) -> Setup:
        """A setup from a request body.

        Raises:
            ValueError: If a field is missing or has the wrong type.
        """
        try:
            setup = cls(
                base=str(body["base"]),
                overrides=dict(body.get("overrides") or {}),
                brains={
                    s: {"brain": str(b["brain"]), "profile": str(b["profile"])}
                    for s, b in dict(body["brains"]).items()
                },
                seed=int(body["seed"]),
                world_seed=int(body["world_seed"]),
                steps=int(body["steps"]),
            )
        except (KeyError, TypeError) as err:
            raise ValueError(f"bad setup: {err}") from err
        if set(setup.brains) != set(SPECIES):
            raise ValueError(f"brains must name {list(SPECIES)}")
        return setup


def world_path(name: str, configs_dir: Path = CONFIGS_DIR) -> Path:
    """``configs/<name>.yaml`` for a current world.

    Raises:
        ValueError: If ``name`` is not a world in ``configs_dir``.
    """
    path = configs_dir / f"{check_name_part(name)}.yaml"
    if not path.is_file():
        raise ValueError(f"no world {name!r}")
    return path


def spec_of(setup: Setup, configs_dir: Path = CONFIGS_DIR) -> WorldSpec:
    """The world a setup runs: its base with the overrides, brains, seeds and steps.

    Raises:
        ValueError: If the base is unknown or the numbers do not make a valid world.
    """
    spec = load_config(world_path(setup.base, configs_dir), WorldSpec)
    try:
        spec = apply_overrides(spec, setup.overrides)
        brains = replace(spec.brains, **{s: dict(b) for s, b in setup.brains.items()})
        return replace(
            spec, brains=brains, seed=setup.seed, world_seed=setup.world_seed, steps=setup.steps
        )
    except Exception as err:  # OmegaConf's errors are not ValueErrors; the page shows the text
        raise ValueError(str(err).splitlines()[0]) from err


def as_dict(spec: WorldSpec) -> dict[str, Any]:
    """A spec as plain data, every number filled in, as the builder edits it."""
    return OmegaConf.to_container(OmegaConf.structured(spec))  # type: ignore[return-value]


def variants(variants_dir: Path = VARIANTS_DIR) -> list[dict[str, Any]]:
    """Every local variant: its name, the world it was made from (if it says) and overrides."""
    out = []
    for path in sorted(variants_dir.glob("*.yaml")) if variants_dir.is_dir() else ():
        text = path.read_text(encoding="utf-8")
        first = text.splitlines()[0] if text else ""
        world = m.group(1) if (m := _WORLD_LINE.match(first)) else None
        try:
            overrides = OmegaConf.to_container(OmegaConf.create(text)) or {}
        except Exception as err:  # one broken file must not hide the builder
            logger.warning("%s: left out of the variants: %s", path, err)
            continue
        out.append({"name": path.stem, "world": world, "overrides": overrides})
    return out


def save_variant(
    name: str,
    setup: Setup,
    overwrite: bool = False,
    variants_dir: Path = VARIANTS_DIR,
    configs_dir: Path = CONFIGS_DIR,
) -> Path:
    """Write ``setup``'s overrides as ``configs/local/variants/<name>.yaml``.

    Raises:
        ValueError: If the name cannot name a run variant, the setup has no overrides or
            makes no valid world, or the file exists and ``overwrite`` is false.
    """
    if not _VARIANT.fullmatch(name):
        raise ValueError("a variant name is lower-case letters, digits and dashes")
    if not setup.overrides:
        raise ValueError("nothing differs from the world: there is no variant to save")
    spec_of(setup, configs_dir)  # fails here, before writing, if the numbers are not a world
    path = variants_dir / f"{name}.yaml"
    if path.exists() and not overwrite:
        raise ValueError(f"a variant named {name!r} exists")
    variants_dir.mkdir(parents=True, exist_ok=True)
    body = OmegaConf.to_yaml(OmegaConf.create(setup.overrides))
    path.write_text(f"# world: {setup.base}\n# saved by the herdmind app\n{body}", encoding="utf-8")
    return path


def _fields(cls: type) -> list[dict[str, Any]]:
    """A params dataclass as a form: each field's name, type and whether it may be empty.

    Read from the dataclass, so a new world number shows up in the builder by itself.
    """
    out = []
    for f in fields(cls):
        kind = str(f.type)
        base = kind.split("|")[0].strip()
        out.append({"key": f.name, "type": base, "nullable": "None" in kind})
    return out


SCHEMA = {
    "grid": _fields(GridParams),
    "layout": _fields(LayoutParams),
    "species": _fields(SpeciesTraits),
    "laws": _fields(LawsConfig),
}


def paid_brains(profiles: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> list[str]:
    """``brain@profile`` of every profile that can spend money: the app asks before running one.

    That is a profile with a spend cap, or one that names such a profile (a hybrid).
    """
    flat = {f"{b}@{p}": params for b, ps in profiles.items() for p, params in ps.items()}
    capped = {name for name, params in flat.items() if SPEND_CAP in params}
    return sorted(n for n, params in flat.items() if n in capped or capped & _named(params))


def _named(params: Mapping[str, Any]) -> set[str]:
    """``brain@profile`` of every other profile that ``params`` refers to."""
    inner = [v for v in params.values() if isinstance(v, Mapping)]
    return {f"{v['brain']}@{v['profile']}" for v in inner if {"brain", "profile"} <= v.keys()}


def worlds(configs_dir: Path = CONFIGS_DIR, catalogue_dir: Path = CATALOGUE_DIR) -> dict[str, Any]:
    """Everything the builder offers: worlds, catalogue setups, variants, brains, law kinds."""
    presets = {
        p.stem: as_dict(load_config(p, WorldSpec)) for p in sorted(configs_dir.glob("*.yaml"))
    }
    profiles = brain_profiles()
    return {
        "patch": current_patch().version,
        "worlds": presets,
        "catalogue": {name: asdict(s) for name, s in setups(catalogue_dir).items()},
        "variants": variants(),
        "brains": profiles,
        "paid": paid_brains(profiles),
        "schema": SCHEMA,
        "laws": {
            family: {k: list(law.needs) for k, law in kinds.items()}
            for family, kinds in FAMILIES.items()
        },  # fmt: skip
    }


def preview(setup: Setup, configs_dir: Path = CONFIGS_DIR) -> dict[str, Any]:
    """The starting map of a setup (step 0), built with random brains so it costs nothing.

    Raises:
        ValueError: If the setup makes no valid world.
    """
    spec = spec_of(setup, configs_dir)
    world = WorldModel(spec, make_brains({s: "random" for s in SPECIES}))
    return {
        "rock": list(terrain(world)),
        "frame": frame(world.board(), [], [], Labels()),
        "max_bites": shown_max(spec.grid.max_bites),
        "barren": spec.grid.bare_slowdown is not None,
    }
