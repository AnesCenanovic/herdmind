import dataclasses

import pytest

from herdmind.brains.base import Decision
from herdmind.brains.registry import make_brain, make_brains
from herdmind.brains.uniform import RandomBrain
from herdmind.world.model import WorldModel
from herdmind.world.spec import Species
from tests.specs import micro_spec

RULES = make_brains({"sheep": "rules", "wolf": "rules"})


class UniformBrain(RandomBrain):
    """Random brain that records batch sizes; uniform, so argmax would always pick option 0."""

    def __init__(self) -> None:
        self.calls: list[int] = []

    def decide_batch(self, questions):
        self.calls.append(len(questions))
        return super().decide_batch(questions)


class ScriptedBrain:
    """Fake brain: probability 1 on a scripted label per agent, else on staying put."""

    name = "scripted"

    def __init__(self, script: dict[int, str]) -> None:
        self.script = script

    def decide_batch(self, questions):
        out = []
        for q in questions:
            want = self.script.get(q.agent_id, "stay in place")
            out.append(Decision(tuple(float(o == want) for o in q.options), 0.0, self.name, "v0"))
        return out


def _run(spec, steps=30, brains=RULES):
    w = WorldModel(spec, brains)
    for _ in range(steps):
        w.step()
    return w


def _positions(w):
    return sorted((a.species, a.x, a.y) for a in w.animals())


def test_same_seeds_same_board():
    assert _run(micro_spec(seed=3)).board() == _run(micro_spec(seed=3)).board()


def test_world_seed_fixes_the_map_and_seed_the_history():
    a, b = micro_spec(world_seed=1, seed=1), micro_spec(world_seed=1, seed=2)
    assert _positions(WorldModel(a, RULES)) == _positions(WorldModel(b, RULES))
    assert _run(a).board() != _run(b).board()
    other_map = micro_spec(world_seed=2, seed=1)
    assert _positions(WorldModel(a, RULES)) != _positions(WorldModel(other_map, RULES))


def test_board_stays_sane():
    board = _run(micro_spec(seed=1)).board()
    g = micro_spec().grid
    assert board.step == 30 and len(board.grass) == g.height
    assert all(0 <= a.x < g.width and 0 <= a.y < g.height and a.energy > 0 for a in board.animals)


def test_wrong_number_of_probs_is_an_error():
    class ShortBrain(UniformBrain):
        def decide_batch(self, questions):
            return [Decision((0.5, 0.5), 0.0, "short", "v0") for _ in questions]

    b = ShortBrain()
    with pytest.raises(ValueError, match="2 probs for"):
        WorldModel(micro_spec(), {"sheep": b, "wolf": b}).step()


def _solo_sheep(**traits):
    t = dataclasses.replace(micro_spec().species.sheep, count=1, start_energy=1000, breed_chance=0)
    return micro_spec(
        species=Species(
            sheep=dataclasses.replace(t, **traits), wolf=dataclasses.replace(t, count=0)
        )
    )


def test_actions_are_sampled_not_argmax():
    b = UniformBrain()
    w = WorldModel(_solo_sheep(), {"sheep": b, "wolf": b})
    seen = set()
    for _ in range(40):
        a = w.animals("sheep")[0]
        before = (a.x, a.y)
        w.step()
        seen.add((a.x - before[0], a.y - before[1]))
    assert len(seen) > 2  # several different moves, not option 0 every time


def test_each_brain_gets_one_batch_per_step():
    sheep_b, wolf_b = UniformBrain(), UniformBrain()
    w = WorldModel(micro_spec(), {"sheep": sheep_b, "wolf": wolf_b})
    w.step()
    assert sheep_b.calls == [60] and wolf_b.calls == [12]
    shared = UniformBrain()
    WorldModel(micro_spec(), {"sheep": shared, "wolf": shared}).step()
    assert shared.calls == [72]


def test_sheep_eats_grass_and_it_regrows():
    b = UniformBrain()
    w = WorldModel(_solo_sheep(), {"sheep": b, "wolf": b})
    sheep = w.animals("sheep")[0]
    w.bites[sheep.y, sheep.x] = 1
    w.regrow[sheep.y, sheep.x] = 0
    w._graze(sheep)
    assert sheep.energy == 1003 and w.bites[sheep.y, sheep.x] == 0
    assert w.regrow[sheep.y, sheep.x] == w.spec.grid.grass_regrow_steps


def test_breeding_splits_energy_and_starvation_kills():
    b = UniformBrain()
    w = WorldModel(
        _solo_sheep(count=2, start_energy=10, breed_threshold=5, breed_chance=1.0),
        {"sheep": b, "wolf": b},
    )
    w.step()  # both sheep are above the threshold and breed with probability 1
    assert len(w.animals("sheep")) == 4
    starving = WorldModel(_solo_sheep(count=3, start_energy=1), {"sheep": b, "wolf": b})
    starving.bites[:] = 0  # nothing to eat, so energy 1 -> 0 and they starve
    starving.step()
    assert starving.animals("sheep") == []


def test_bare_cells_regrow():
    w = WorldModel(micro_spec(world_seed=2), RULES)
    bare = w.bites == 0
    assert bare.any() and (w.regrow[bare] > 0).all()


def test_make_brain_rejects_unknown_name():
    with pytest.raises(ValueError):
        make_brain("nope")


def _grazing_world(max_bites=3, eat_on_arrival=True):
    spec = _solo_sheep()
    return dataclasses.replace(
        spec,
        grid=dataclasses.replace(spec.grid, max_bites=max_bites, grass_fraction=1.0),
        laws=dataclasses.replace(spec.laws, eat_on_arrival=eat_on_arrival),
    )


def test_eat_on_arrival_drops_the_eat_option_and_grazes_where_the_sheep_lands():
    w = WorldModel(_grazing_world(), {})
    sheep = w.animals("sheep")[0]
    w.brains = dict.fromkeys(
        ("sheep", "wolf"), ScriptedBrain({sheep.unique_id: "move east 1 cell"})
    )
    assert "eat" not in {a.kind for a in w.actions["sheep"]}
    w.step()
    # Full world, 3 bites a cell: it lands, takes one bite, burns 1 energy.
    assert w.bites[sheep.y, sheep.x] == 2 and sheep.energy == 1000 + 3 - 1
    assert w.regrow[sheep.y, sheep.x] == w.spec.grid.grass_regrow_steps - 1  # regrew 1 step


def test_partial_grass_regrows_one_bite_at_a_time_and_keeps_a_running_timer():
    w = WorldModel(_grazing_world(), {})
    sheep = w.animals("sheep")[0]
    y, x, steps = sheep.y, sheep.x, w.spec.grid.grass_regrow_steps
    w._graze(sheep)
    w.regrow[y, x] = 3  # mid-regrowth
    w._graze(sheep)  # a regrowing cell keeps its timer
    assert (w.bites[y, x], w.regrow[y, x]) == (1, 3)
    for _ in range(3):
        w._regrow()
    assert (w.bites[y, x], w.regrow[y, x]) == (2, steps)  # one bite back, the next one started
    for _ in range(steps):
        w._regrow()
    assert (w.bites[y, x], w.regrow[y, x]) == (3, 0)  # full: the timer stops


def test_briefing_states_how_sheep_eat():
    plain = _grazing_world(max_bites=1, eat_on_arrival=False)
    default = WorldModel(plain, RULES).briefings["sheep"]
    assert "Sheep eat grass on their own cell; eaten grass grows back after 15 steps." in default
    partial = WorldModel(_grazing_world(), RULES).briefings["sheep"]
    assert "where they end each step" in partial and "up to 3 bites" in partial
