"""YAML -> frozen dataclass loader. Unknown keys and wrong types fail loudly."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from omegaconf import OmegaConf

T = TypeVar("T")

# From this file, not the cwd, so scripts and tests work from any directory.
REPO_ROOT = Path(__file__).parents[3]
CONFIGS_DIR = REPO_ROOT / "configs"
DEFAULT_PROFILE = "default"  # the brain profile a plain `sheep: rules` means
MIN_SEEDS = 5  # CLAUDE.md: aggregate over at least 5 seeds; fewer is a lead, not a finding


def load_config(path: str | Path, schema: type[T]) -> T:
    """Merge the YAML at ``path`` over ``schema``'s defaults and return a ``schema``."""
    merged = OmegaConf.merge(OmegaConf.structured(schema), OmegaConf.load(path))
    return OmegaConf.to_object(merged)  # type: ignore[return-value]
