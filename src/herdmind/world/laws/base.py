"""The shape every law shares: what it does, and how to say it in English."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Law:
    """One named rule. ``apply`` takes the world first; other arguments depend on the family."""

    apply: Callable[..., Any]
    describe: Callable[[Any], str]


def pct(p: float) -> str:
    return f"{p:.0%}"


def cells(n: int) -> str:
    """``1 cell`` / ``2 cells``, so briefings follow the configured radius."""
    return f"{n} cell" if n == 1 else f"{n} cells"
