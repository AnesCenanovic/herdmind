"""Hand-written baseline brain: fixed heuristics turned into probabilities.

Weights are soft (never zero) so the world still samples and runs stay
stochastic like the model brains. It reads only the Question's perception
text and option labels; it ignores the briefing, because its policy is fixed
by hand and does not adapt to a world's laws. Its numbers live in
``configs/brains/rules/<profile>.yaml`` (see ``RulesParams``), not here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from herdmind.brains.base import Decision
from herdmind.encoding.actions import Action, from_label
from herdmind.encoding.question import Question
from herdmind.encoding.state import Perception, parse

_AWAY = {"north": "south", "south": "north", "east": "west", "west": "east"}


@dataclass(frozen=True)
class RulesParams:
    """The rules brain's policy numbers; no defaults, so a profile YAML must set them all.

    Weights are relative, for actions the heuristic favours / allows / discourages.
    """

    high_weight: float
    mid_weight: float
    low_weight: float
    flee_distance: int  # sheep flee a wolf at most this many cells away
    hungry_energy: int  # sheep eat when grass is here and energy is below this

    def __post_init__(self) -> None:
        # Soft weights keep every option possible, so the world still samples.
        if not all(w > 0 for w in (self.high_weight, self.mid_weight, self.low_weight)):
            raise ValueError("rules weights must be positive")  # `not > 0` also rejects NaN
        if self.flee_distance < 0 or self.hungry_energy < 0:
            raise ValueError("flee_distance and hungry_energy must be >= 0")


def _weights(p: Perception, actions: Sequence[Action], cfg: RulesParams) -> list[float]:
    target, reach, eat = None, None, cfg.low_weight  # reach None: any distance toward target
    if p.species == "sheep":
        wolf, grass = p.nearest("wolf"), p.nearest("grass")
        if wolf and wolf.distance <= cfg.flee_distance:
            target = _AWAY[wolf.direction]
        elif p.grass_here and p.energy < cfg.hungry_energy:
            eat = cfg.high_weight
        elif grass:
            target, reach = grass.direction, grass.distance
    elif prey := p.nearest("sheep"):
        target, reach = prey.direction, prey.distance
    out = []
    for a in actions:
        if a.kind == "eat":
            out.append(eat)
        elif a.direction == target and (reach is None or a.distance <= reach):
            out.append(cfg.high_weight)
        else:
            out.append(cfg.mid_weight)
    return out


class RulesBrain:
    """Sheep flee close wolves, eat when hungry, else head for grass; wolves chase."""

    name: str = "rules"
    model_version: str = "rules-0.2.0"

    def __init__(self, params: RulesParams, profile: str) -> None:
        """Build from a loaded profile; ``profile`` is its name, kept for the run record."""
        self.params, self.profile = params, profile

    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]:
        out = []
        for q in questions:
            raw = _weights(parse(q.state_text), [from_label(o) for o in q.options], self.params)
            total = sum(raw)
            out.append(Decision(tuple(r / total for r in raw), 0.0, self.name, self.model_version))
        return out
