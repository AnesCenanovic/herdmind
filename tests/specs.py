"""Test worlds. The spec has no defaults for world numbers, so tests start from micro."""

from __future__ import annotations

from dataclasses import replace
from functools import cache
from pathlib import Path

from herdmind.common.config import load_config
from herdmind.world.spec import WorldSpec

MICRO = Path(__file__).parents[1] / "configs" / "micro.yaml"


@cache
def _micro() -> WorldSpec:
    return load_config(MICRO, WorldSpec)


def micro_spec(**changes: object) -> WorldSpec:
    """The shipped micro world with top-level fields replaced, e.g. ``micro_spec(steps=3)``."""
    return replace(_micro(), **changes)
