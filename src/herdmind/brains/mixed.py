"""Hybrid worlds: a share of the animals decides with one brain, the rest with another.

Registered as ``mixed``, so a hybrid world is picked by config like any other brain
(``wolf: {brain: mixed, profile: jev-20-rules}``) and the world never learns that an
animal's neighbour is run by a different model.

A hybrid population is its own scenario. It is neither a teacher nor a student result,
and not a way to save money (``docs/research/jev-cost.md``, section 7).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from herdmind.brains.base import Brain, Decision
from herdmind.common.config import DEFAULT_PROFILE
from herdmind.encoding.question import Question

GOLDEN_RATIO = (math.sqrt(5) - 1) / 2


@dataclass(frozen=True)
class PartParams:
    """One of the two brains being mixed, and the profile it loads."""

    brain: str
    profile: str = DEFAULT_PROFILE


@dataclass(frozen=True)
class MixedParams:
    """``share`` of the animals use ``model``; the others use ``rest``."""

    share: float
    model: PartParams
    rest: PartParams

    def __post_init__(self) -> None:
        # At 0 or 1 the run is not hybrid, and its name would hide that.
        if not 0 < self.share < 1:
            raise ValueError(f"share must be between 0 and 1 (exclusive), got {self.share}")
        # Logs and metrics tell brains apart by name, so two profiles of one would be pooled.
        if self.model.brain == self.rest.brain:
            raise ValueError(f"model and rest are the same brain: {self.model.brain}")


def on_model(agent_id: int, share: float) -> bool:
    """Whether the animal ``agent_id`` is one of the ``share`` that use the model.

    It depends on the id alone, so an animal keeps its brain for life, and a newborn
    (a new id) is assigned afresh instead of inheriting its parent's: the share stays a
    setting of the world, not something selection moves at birth. Multiples of the golden
    ratio spread evenly over [0, 1), so any run of consecutive ids (a species' starting
    animals) holds close to the share, where a coin flip could give a small pack none.
    """
    return (agent_id * GOLDEN_RATIO) % 1.0 < share


class MixedBrain:
    """Routes each question to one of two brains by the animal's id.

    Each Decision is the answering brain's own, untouched: its ``brain`` and
    ``model_version`` say who decided, so logs, latency and cost stay per real brain.
    """

    name: str = "mixed"

    def __init__(self, params: MixedParams, profile: str, model: Brain, rest: Brain) -> None:
        self.params, self.profile = params, profile
        self.parts: dict[str, Brain] = {"model": model, "rest": rest}

    @property
    def model_version(self) -> str:
        """Both brains' pinned versions, since a hybrid run needs both to be repeated."""
        model, rest = (p.model_version for p in self.parts.values())  # type: ignore[attr-defined]
        return f"{model}*{self.params.share:g}+{rest}"

    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]:
        """One batch call per brain that has animals this step; answers in question order."""
        chosen = [on_model(q.agent_id, self.params.share) for q in questions]
        answers = {}
        for uses_model, brain in zip((True, False), self.parts.values(), strict=True):
            mine = [q for q, c in zip(questions, chosen, strict=True) if c is uses_model]
            decisions = brain.decide_batch(mine) if mine else []
            if len(decisions) != len(mine):
                raise ValueError(f"{brain.name}: {len(decisions)} decisions for {len(mine)}")
            answers[uses_model] = iter(decisions)
        return [next(answers[c]) for c in chosen]
