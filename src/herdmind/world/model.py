"""Mesa wolf-sheep world on a torus: the step loop.

Each step, every animal gets a Question from the question engine, each brain
answers its species' Questions in one batch call, and the world samples every
action from the returned probabilities. What happens next (kills, breeding,
disease, energy burn) is decided by the world's laws, not hard-coded here.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import mesa
import numpy as np

from herdmind.brains.base import Brain, Decision
from herdmind.common.seeding import make_rng
from herdmind.encoding.actions import Action, actions_for, from_label
from herdmind.encoding.engine import encode
from herdmind.encoding.question import Question
from herdmind.world.agents import Animal
from herdmind.world.describe import briefing
from herdmind.world.laws import make_laws
from herdmind.world.layout import make_layout
from herdmind.world.ledger import BoardState, snapshot
from herdmind.world.log import DecisionRecord, EventRecord, LogSink
from herdmind.world.perception import PositionIndex, animals_near, perceive
from herdmind.world.scenario import ClimateEvent, Scenario
from herdmind.world.spec import SPECIES, SpeciesTraits, WorldSpec


class WorldModel(mesa.Model):
    """One world. With a log, every step's board goes to the ledger (``world/ledger.py``).

    A ``scenario`` schedules events during the run; until its first one, the run is
    identical to the same seeds without it.
    """

    def __init__(
        self,
        spec: WorldSpec,
        brains: Mapping[str, Brain],
        log: LogSink | None = None,
        scenario: Scenario | None = None,
    ) -> None:
        if scenario:
            scenario.check_fits(spec)
        self.rng = make_rng(spec.seed)
        super().__init__(rng=self.rng)
        self.spec, self.brains, self.log = spec, brains, log
        self.event_plan = scenario  # not `self.scenario`: Mesa uses that name
        self.climate: ClimateEvent | None = None  # the spell this step falls in
        # The board by cell, kept only through phases where no one moves or is born
        # (hunt, disease and breeding); ``animals_near`` reads it while it is set.
        self.positions: PositionIndex | None = None
        self.laws = make_laws(spec.laws)
        self.actions = {
            s: actions_for(s, spec.species.of(s).speed, eat_option=not spec.laws.eat_on_arrival)
            for s in SPECIES
        }
        self.briefings = {s: briefing(spec, s) for s in SPECIES}
        self.step_no = 0
        self._lay_out(make_rng(spec.world_seed))
        self._write_board()

    def _lay_out(self, rng: np.random.Generator) -> None:
        g = self.spec.grid
        layout = make_layout(self.spec, rng) if self.spec.layout else None
        if layout:
            self.rock, grassy = layout.rock, layout.grass
        else:
            self.rock = np.zeros((g.height, g.width), dtype=bool)
            grassy = rng.random((g.height, g.width)) < g.grass_fraction
        self.bites = np.where(grassy, g.max_bites, 0)  # grass left on each cell
        # Steps until the next bite grows; 0 means full. Bare cells start mid-regrowth,
        # otherwise they would stay barren forever.
        # Rock has no timer, so nothing ever grows on it.
        self.regrow = np.where(
            grassy | self.rock, 0, rng.integers(1, g.grass_regrow_steps + 1, grassy.shape)
        )
        for s in SPECIES:
            t = self.traits(s)
            for i in range(t.count):
                if layout:
                    x, y = layout.starts[s][i]
                else:
                    x, y = int(rng.integers(g.width)), int(rng.integers(g.height))
                self._event("birth", Animal(self, s, x, y, t.start_energy))  # step 0

    def traits(self, species: str) -> SpeciesTraits:
        return self.spec.species.of(species)

    def animals(self, species: str | None = None) -> list[Animal]:
        return [a for a in self.agents if species in (None, a.species)]

    def is_rock(self, x: int, y: int, dx: int = 0, dy: int = 0) -> bool:
        """Whether the cell ``(dx, dy)`` away from ``(x, y)`` is rock."""
        g = self.spec.grid
        return bool(self.rock[(y + dy) % g.height, (x + dx) % g.width])

    def open_actions(self, a: Animal) -> tuple[Action, ...]:
        """The actions ``a`` can take from where it stands: no move onto or across rock."""
        if not self.spec.has_rock:
            return self.actions[a.species]
        return tuple(
            act
            for act in self.actions[a.species]
            if act.kind != "move"
            or not any(
                self.is_rock(a.x, a.y, *Action("move", act.direction, n).delta)
                for n in range(1, act.distance + 1)
            )
        )

    def step(self) -> None:
        self.step_no += 1
        self._start_events()
        acting = self.animals()
        index = PositionIndex(acting, self.spec.grid)  # the board is frozen until everyone moves
        questions = [
            encode(
                a.unique_id,
                perceive(self, a, index),
                self.open_actions(a),
                self.briefings[a.species],
                self.rng,
            )
            for a in acting
        ]
        decisions = self._decide(acting, questions)
        # Phases, so no outcome depends on who happened to act first:
        # every animal moves, then sheep graze, then wolves hunt on the final positions.
        chosen: list[Action] = []
        for a, q, d in zip(acting, questions, decisions, strict=True):
            if len(d.probs) != len(q.options):  # a missing probability is an error
                raise ValueError(f"{d.brain}: {len(d.probs)} probs for {len(q.options)} options")
            p = np.asarray(d.probs)
            label = q.options[self.rng.choice(len(p), p=p / p.sum())]  # sample, never argmax
            self._log_decision(a, q, d, label)  # every decision, including soon-eaten sheep
            chosen.append(from_label(label))
        for a, action in zip(acting, chosen, strict=True):
            self._move(a, action)
        grazers = [
            a
            for a, action in zip(acting, chosen, strict=True)
            if a.species == "sheep" and (self.spec.laws.eat_on_arrival or action.kind == "eat")
        ]
        for a in self.laws["grazing"].apply(self, grazers):
            self._graze(a)
        wolves = [a for a in acting if a.species == "wolf"]
        self.positions = PositionIndex(self.animals(), self.spec.grid)  # kills update it
        try:
            for i in self.rng.permutation(len(wolves)):
                self._hunt(wolves[i])
        finally:
            self.positions = None
        self._upkeep()
        self._regrow()
        self._write_board()
        if self.log:
            self.log.flush()

    def _start_events(self) -> None:
        """What the scenario does to this step, before anyone looks around."""
        if self.event_plan is None:
            return
        self.climate = self.event_plan.climate_at(self.step_no)
        for e in self.event_plan.arrivals:
            if e.step == self.step_no:
                self.add_animals(e.species, e.count)

    def add_animals(self, species: str, count: int) -> None:
        """Put ``count`` new animals on random open cells (occupied or not), at start energy.

        Rock is left out: no one else ever stands on rock, and an arrival should not either.
        """
        open_ys, open_xs = np.nonzero(~self.rock)
        for _ in range(count):
            c = int(self.rng.integers(len(open_xs)))
            x, y = int(open_xs[c]), int(open_ys[c])
            # Not a "birth": birth counts are about breeding.
            self._event("arrival", Animal(self, species, x, y, self.traits(species).start_energy))

    def _decide(self, acting: Sequence[Animal], questions: Sequence[Question]) -> list[Decision]:
        """One batch call per distinct brain; a brain shared by both species is called once."""
        out: list[Decision | None] = [None] * len(questions)
        for brain in {id(b): b for b in self.brains.values()}.values():
            idx = [i for i, a in enumerate(acting) if self.brains[a.species] is brain]
            if idx:
                for i, d in zip(idx, brain.decide_batch([questions[i] for i in idx]), strict=True):
                    out[i] = d
        return out  # type: ignore[return-value]

    def _move(self, a: Animal, action: Action) -> None:
        g = self.spec.grid
        dx, dy = action.delta
        a.x, a.y = (a.x + dx) % g.width, (a.y + dy) % g.height
        a.moved = action.kind == "move"

    def _graze(self, a: Animal) -> None:
        """Take one bite. A full cell starts regrowing; a regrowing one keeps its timer."""
        if self.bites[a.y, a.x]:
            if self.regrow[a.y, a.x] == 0:
                self.regrow[a.y, a.x] = self.spec.grid.grass_regrow_steps
            self.bites[a.y, a.x] -= 1
            a.energy += self.traits("sheep").energy_gain

    def _regrow(self) -> None:
        """Every cell short of bites grows one back per ``grass_regrow_steps``.

        With ``bare_slowdown`` the timer of an empty cell with no grass beside it only
        ticks every that many steps, so grass creeps outwards but always comes back.
        """
        if self.climate and not self.climate.grass_grows(self.step_no):
            return  # a drought skips ticks, so every timer runs slower by the same factor
        g = self.spec.grid
        growing = self.regrow > 0
        if g.bare_slowdown is not None and self.step_no % g.bare_slowdown:
            grass = self.bites > 0
            beside = [np.roll(grass, n, axis) for n in (1, -1) for axis in (0, 1)]
            growing &= grass | np.logical_or.reduce(beside)
        self.regrow[growing] -= 1
        grown = growing & (self.regrow == 0)
        self.bites[grown] += 1
        self.regrow[grown & (self.bites < g.max_bites)] = g.grass_regrow_steps  # the next bite

    def _hunt(self, wolf: Animal) -> None:
        """A wolf with sheep within ``kill_radius`` (0: its own cell) tries one; the law decides.

        The law names who eats; the kill's energy is split evenly among them, the
        killer (named first) taking the remainder, so a shared kill feeds no more in total.
        """
        prey = animals_near(self, "sheep", wolf.x, wolf.y, radius=self.spec.laws.kill_radius)
        if not prey:
            return
        target = prey[int(self.rng.integers(len(prey)))]
        eaters = self.laws["predation"].apply(self, wolf, target)
        if eaters:
            self._kill(target, "eaten", other_id=wolf.unique_id)
            share, rest = divmod(self.traits("wolf").energy_gain, len(eaters))
            for i, w in enumerate(eaters):
                w.energy += share + (rest if i == 0 else 0)

    def _upkeep(self) -> None:
        """Energy burn, then disease and breeding, judged on one snapshot of the survivors.

        Deciding first and applying after means a death or birth earlier in the
        list cannot change what a later animal's laws see.
        """
        extra = self.climate.extra_metabolism if self.climate else 0
        for a in self.animals():
            a.energy -= self.laws["metabolism"].apply(self, a) + extra
            if a.energy <= 0:
                self._kill(a, "starved")
        survivors = self.animals()
        self.positions = PositionIndex(survivors, self.spec.grid)  # the snapshot, by cell
        try:
            sick = [a for a in survivors if self.laws["disease"].apply(self, a)]
            sick_ids = {a.unique_id for a in sick}
            breeders = [
                a
                for a in survivors
                if a.unique_id not in sick_ids and self.laws["breeding"].apply(self, a)
            ]
        finally:
            self.positions = None
        for a in sick:
            self._kill(a, "disease")
        for a in breeders:
            child_energy = math.floor(a.energy * self.spec.laws.child_energy_share)
            a.energy -= child_energy
            child = Animal(self, a.species, a.x, a.y, child_energy)
            self._event("birth", child, other_id=a.unique_id)

    def _kill(self, a: Animal, cause: str, other_id: int = -1) -> None:
        a.remove()
        if self.positions is not None:
            self.positions.remove(a)
        self._event("death", a, cause=cause, other_id=other_id)

    def _event(self, kind: str, a: Animal, cause: str = "", other_id: int = -1) -> None:
        if self.log:
            self.log.event(EventRecord(self.step_no, kind, a.unique_id, a.species, cause, other_id))

    def _log_decision(self, a: Animal, q: Question, d: Decision, chosen: str) -> None:
        if self.log:
            self.log.decision(
                DecisionRecord(
                    step=self.step_no,
                    agent_id=a.unique_id,
                    species=a.species,
                    brain=d.brain,
                    model_version=d.model_version,
                    state_text=q.state_text,
                    options=q.options,
                    probs=d.probs,
                    chosen=chosen,
                    latency_s=d.latency_s,
                    cached=d.cached,
                )
            )

    def board(self) -> BoardState:
        """The exact board right now."""
        return snapshot(self)

    def _write_board(self) -> None:
        if self.log:
            self.log.board(self.board())
