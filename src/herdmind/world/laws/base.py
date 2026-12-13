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
    # Optional ``LawsConfig`` numbers this law reads; the spec rejects a world that leaves one out.
    needs: tuple[str, ...] = ()


def pct(p: float) -> str:
    return f"{p:.0%}"


def fine_pct(p: float) -> str:
    """Like ``pct`` but keeps small chances readable: 0.0015 is ``0.15%``, not ``0%``."""
    return f"{p * 100:.3g}%"


def cells(n: int) -> str:
    """``1 cell`` / ``2 cells``, so briefings follow the configured radius."""
    return f"{n} cell" if n == 1 else f"{n} cells"
