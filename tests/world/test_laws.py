"""Each law variant on a tiny hand-placed world."""

import dataclasses

from herdmind.encoding.actions import Action
from herdmind.world.agents import Animal
from herdmind.world.describe import briefing
from herdmind.world.model import WorldModel
from herdmind.world.spec import Species, WorldSpec
from tests.specs import micro_spec
from tests.world.test_model import UniformBrain

MICRO = micro_spec()


def _laws(**changes):
    return dataclasses.replace(MICRO.laws, **changes)


def _traits(species, **changes):
    return dataclasses.replace(MICRO.species.of(species), count=0, breed_chance=0.0, **changes)


def _world(laws=None, sheep=None, wolf=None):
    sp = Species(sheep=sheep or _traits("sheep", start_energy=10), wolf=wolf or _traits("wolf"))
    b = UniformBrain()
    return WorldModel(micro_spec(species=sp, laws=laws or MICRO.laws), {"sheep": b, "wolf": b})


def _place(w, species, x, y, energy=10):
    return Animal(w, species, x, y, energy)


def test_always_kill():
    w = _world()
    sheep, wolf = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    w._hunt(wolf)
    assert sheep not in w.animals() and wolf.energy == 35


def test_speed_moves_several_cells():
    fast = _traits("wolf", speed=3)
    w = _world(wolf=fast)
    wolf = _place(w, "wolf", 0, 0, 20)
    w._move(wolf, Action("move", "west", 3))
    assert (wolf.x, wolf.y) == (22, 0)  # wraps on micro's 25 columns


def test_random_order_lets_either_sheep_win_a_shared_cell():
    w = _world(_laws(grazing="random_order"))
    a, b = _place(w, "sheep", 0, 0), _place(w, "sheep", 0, 0)
    firsts = set()
    for _ in range(50):
        order = w.laws["grazing"].apply(w, [a, b])
        assert sorted(order, key=id) == sorted([a, b], key=id)
        firsts.add(order[0].unique_id)
    assert firsts == {a.unique_id, b.unique_id}


def test_existing_worlds_unchanged_by_new_laws():
    """Golden values for micro and herd (patch 1.0.0 numbers, rules-0.4.0 brain).

    If this fails, a law change altered a world: that needs a patch bump, not a new pin.
    Re-pinned once for a perception change, not a law change: animals now see others on
    their own cell ("wolf here") and rules-0.3.0 reacts to it. Re-pinned for patch 1.0.0,
    which changed micro's numbers and added herd (BAL-006, BAL-004). pack-hunters was retired
    in 1.0.1 with the law code only it used; micro and herd kept their pins.
    """
    from pathlib import Path

    from herdmind.brains.registry import make_brains
    from herdmind.common.config import load_config

    configs = Path(__file__).parents[2] / "configs"
    golden = {
        "micro": (104, 10, 1757, 348),
        "herd": (112, 9, 2038, 360),
    }
    for world, expected in golden.items():
        spec = load_config(configs / f"{world}.yaml", WorldSpec)
        m = WorldModel(spec, make_brains(spec.brain_choices()))
        for _ in range(30):
            m.step()
        got = (
            len(m.animals("sheep")),
            len(m.animals("wolf")),
            sum(a.energy for a in m.animals()),
            int((m.bites > 0).sum()),
        )
        assert got == expected, world


def test_random_order_is_deterministic_under_a_seed():
    orders = []
    for _ in range(2):
        w = _world(_laws(grazing="random_order"))
        sheep = [_place(w, "sheep", 0, 0) for _ in range(6)]
        orders.append([a.unique_id for a in w.laws["grazing"].apply(w, sheep)])
    assert orders[0] == orders[1]
    assert orders[0] != sorted(orders[0])  # it did shuffle (seeded, so this cannot flake)


def test_kill_radius_reaches_neighbouring_cells():
    """0 is the same cell only; 1 adds the 8 neighbours, diagonals included."""
    for radius, dist, killed in ((0, 1, False), (1, 1, True), (1, 2, False)):
        w = _world(_laws(kill_radius=radius))
        sheep, wolf = _place(w, "sheep", 5 + dist, 5 + dist), _place(w, "wolf", 5, 5, 20)
        w._hunt(wolf)
        assert (sheep not in w.animals()) is killed, (radius, dist)


def _odds_world(extra_wolves, extra_sheep):
    """predation_success 0.5 and group_effect 0.5: one net wolf makes 100 %, one net sheep 0 %."""
    wolf_t = _traits("wolf", predation_success=0.5)
    w = _world(_laws(predation="group_odds", group_effect=0.5), wolf=wolf_t)
    prey, hunter = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    for i in range(extra_wolves):
        _place(w, "wolf", 4, 4 + i, 20)
    for i in range(extra_sheep):
        _place(w, "sheep", 6, 4 + i)
    _place(w, "sheep", 9, 9)  # out of pack_radius: never counts
    return w, prey, hunter


def test_group_odds_is_symmetric_in_wolves_and_sheep():
    for wolves, sheep, killed in ((1, 0, True), (0, 1, False), (2, 2, None), (2, 1, True)):
        w, prey, hunter = _odds_world(wolves, sheep)
        outcomes = {bool(w.laws["predation"].apply(w, hunter, prey)) for _ in range(30)}
        # Balanced groups keep the 50 % base chance, so both outcomes show up (seeded).
        assert outcomes == ({True, False} if killed is None else {killed}), (wolves, sheep)


def test_new_predation_wording():
    s = micro_spec(laws=_laws(predation="group_odds", group_effect=0.1, kill_radius=1))
    text = briefing(s, "wolf")
    assert "A wolf that ends a step within 1 cell of a sheep kills and eats it" in text
    assert "plus 10% for every other wolf and minus 10% for every other sheep" in text


def test_random_order_wording_follows_bites():
    one = micro_spec(grid=dataclasses.replace(MICRO.grid, max_bites=1))
    assert "gets all of its grass" in briefing(one, "sheep")
    three = dataclasses.replace(one, grid=dataclasses.replace(one.grid, max_bites=3))
    text = briefing(three, "sheep")
    assert "gets all of its grass" not in text and "take one bite each in random order" in text
