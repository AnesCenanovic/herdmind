"""The balance patch: which version of the world numbers a run used, and any local overrides.

The world YAMLs in ``configs/`` *are* the current patch; ``configs/balance/patch.yaml`` only
names it (version, date, summary) so a run can say which numbers it ran on without
copying them. Personal overrides live in the gitignored ``configs/local/overrides.yaml``,
keyed by world name, and apply only when asked for (``--local``): a run uses the current
patch unless something else is stated. A run records both in ``meta.json`` so a run
made with overrides is never mistaken for a current-patch run.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from omegaconf import OmegaConf

from herdmind.common.config import load_config
from herdmind.common.run import check_name_part
from herdmind.world.spec import WorldSpec

logger = logging.getLogger(__name__)

# From this file, not the cwd, like the brain profiles.
CONFIGS_DIR = Path(__file__).parents[3] / "configs"
PATCH_FILE = CONFIGS_DIR / "balance" / "patch.yaml"
OVERRIDES_FILE = CONFIGS_DIR / "local" / "overrides.yaml"
# Run identity, not world numbers: a sweep sets these, an override must not.
RUN_KEYS = frozenset({"name", "description", "steps", "seed", "world_seed"})


@dataclass(frozen=True)
class Patch:
    """The patch manifest. History lives in ``docs/patch-notes.md``."""

    version: str
    date: str
    summary: str
    open: list[str] = field(default_factory=list)  # BAL-NNN entries still open


def current_patch(path: str | Path = PATCH_FILE) -> Patch:
    """Load the committed patch manifest."""
    return load_config(path, Patch)


def load_overrides(world: str, path: str | Path = OVERRIDES_FILE) -> dict[str, Any]:
    """The personal overrides for ``world``; empty if there is no local file or entry.

    Raises:
        ValueError: If the file is not a mapping of world name to mapping.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    data = OmegaConf.to_container(OmegaConf.load(path))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must map world names to overrides")
    entry = data.get(world) or {}
    if not isinstance(entry, dict):
        raise ValueError(f"{path}: overrides for {world!r} must be a mapping")
    return entry


def apply_overrides(spec: WorldSpec, overrides: Mapping[str, Any]) -> WorldSpec:
    """Merge ``overrides`` over ``spec``; unknown keys and bad values fail like the YAML would.

    Raises:
        ValueError: If ``overrides`` touches a run-identity key (name, steps, seeds).
    """
    if not overrides:
        return spec
    bad = RUN_KEYS & set(overrides)
    if bad:
        raise ValueError(f"overrides change world numbers, not {sorted(bad)}")
    logger.warning("%s: overrides active, not a current-patch run: %s", spec.name, dict(overrides))
    merged = OmegaConf.merge(OmegaConf.structured(spec), dict(overrides))
    return OmegaConf.to_object(merged)  # type: ignore[return-value]


def merge_overrides(*layers: Mapping[str, Any]) -> dict[str, Any]:
    """Deep-merge override layers, later ones winning (e.g. personal, then a sweep variant)."""
    merged = OmegaConf.merge(*({} if not layer else dict(layer) for layer in layers))
    return OmegaConf.to_container(merged)  # type: ignore[return-value]


def chosen_overrides(
    world: str,
    use_local: bool = False,
    variant: Mapping[str, Any] | None = None,
    path: str | Path = OVERRIDES_FILE,
) -> dict[str, Any]:
    """The overrides a run applies: none unless the caller asks, so runs default to the patch.

    Args:
        world: World name, the key in the overrides file.
        use_local: Merge the personal ``configs/local/overrides.yaml`` entry (``--local``).
        variant: An explicitly named overrides mapping (``--variant``), merged last.
        path: The personal overrides file.
    """
    local = load_overrides(world, path) if use_local else {}
    if not use_local and load_overrides(world, path):
        logger.info("%s: ignoring %s (pass --local to use it)", world, path)
    return merge_overrides(local, variant or {})


def variant_name(label: str | None, variant_file: str | Path | None, overrides: Mapping) -> str:
    """The variant a run is named by, checked before any folder is written.

    ``--label``, else the variant file's stem, else ``local`` for personal overrides
    alone; empty exactly when there are no overrides, so ``~variant`` in a run name
    always means "not the current patch".

    Raises:
        ValueError: If a label is given without overrides, or the name cannot be part
            of a run name (e.g. a variant file ``my_fix.yaml``: pass ``--label my-fix``).
    """
    if not overrides:
        if label:
            raise ValueError("--label names a variant, but there are no overrides to name")
        return ""
    name = label or (Path(variant_file).stem if variant_file else "local")
    return check_name_part(name)


def patch_record(overrides: Mapping[str, Any], path: str | Path = PATCH_FILE) -> dict[str, Any]:
    """What a run's meta.json keeps about the patch: its version and the overrides applied."""
    return {"version": current_patch(path).version, "overrides": dict(overrides)}
