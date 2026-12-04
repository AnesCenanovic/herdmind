"""Each law variant on a tiny hand-placed world."""

import dataclasses

from herdmind.encoding.actions import Action
from herdmind.world.agents import Animal
from herdmind.world.describe import briefing
from herdmind.world.model import WorldModel
from herdmind.world.spec import LawsConfig, Species, SpeciesTraits, WorldSpec
from tests.world.test_model import ScriptedBrain, UniformBrain


def _world(laws=None, sheep=None, wolf=None):
    laws = laws or LawsConfig()
    sp = Species(
        sheep=sheep or SpeciesTraits(count=0, start_energy=10, breed_chance=0.0),
        wolf=wolf or SpeciesTraits(count=0, start_energy=20, energy_gain=15, breed_chance=0.0),
    )
    b = UniformBrain()
    return WorldModel(WorldSpec(species=sp, laws=laws), {"sheep": b, "wolf": b})


def _place(w, species, x, y, energy=10):
    return Animal(w, species, x, y, energy)


def test_always_kill():
    w = _world()
    sheep, wolf = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    w._hunt(wolf)
    assert sheep not in w.animals() and wolf.energy == 35


def test_chance_with_zero_success_never_kills():
    wolf_t = SpeciesTraits(count=0, start_energy=20, predation_success=0.0, breed_chance=0.0)
    w = _world(LawsConfig(predation="chance"), wolf=wolf_t)
    sheep, wolf = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    w._hunt(wolf)
    assert sheep in w.animals()


def test_pack_needs_enough_wolves():
    w = _world(LawsConfig(predation="pack", pack_size=2))
    sheep, wolf = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    w._hunt(wolf)
    assert sheep in w.animals()  # alone
    _place(w, "wolf", 6, 6, 20)  # diagonal neighbour counts
    w._hunt(wolf)
    assert sheep not in w.animals()


def test_needs_mate_breeding():
    eager = SpeciesTraits(count=0, start_energy=10, breed_threshold=5, breed_chance=1.0)
    w = _world(LawsConfig(breeding="needs_mate"), sheep=eager)
    w.bites[:] = 0
    lone = _place(w, "sheep", 0, 0)
    assert not w.laws["breeding"].apply(w, lone)
    _place(w, "sheep", 1, 0)
    assert w.laws["breeding"].apply(w, lone)


def test_fatal_disease_and_movement_metabolism():
    sick = SpeciesTraits(count=0, start_energy=10, disease_chance=1.0, breed_chance=0.0)
    w = _world(LawsConfig(disease="fatal", metabolism="movement"), sheep=sick)
    a = _place(w, "sheep", 0, 0)
    assert w.laws["disease"].apply(w, a)
    a.moved = 2
    assert w.laws["metabolism"].apply(w, a) == 3  # 1 per step + 1 per cell


def test_speed_moves_several_cells():
    fast = dataclasses.replace(SpeciesTraits(count=0, start_energy=20), speed=3)
    w = _world(wolf=fast)
    wolf = _place(w, "wolf", 0, 0, 20)
    w._move(wolf, Action("move", "west", 3))
    assert (wolf.x, wolf.y, wolf.moved) == (17, 0, 3)


def test_pack_counts_wolves_where_they_end_up():
    """A wolf next to the sheep that walks away is no pack member, whatever the turn order."""
    for b_choice, survives in (("move east 1 cell", True), ("stay in place", False)):
        w = _world(LawsConfig(predation="pack", pack_size=2))
        w.bites[:] = 0
        sheep = _place(w, "sheep", 5, 5)
        a, b = _place(w, "wolf", 5, 5, 20), _place(w, "wolf", 6, 6, 20)
        w.brains = dict.fromkeys(("sheep", "wolf"), ScriptedBrain({b.unique_id: b_choice}))
        w.step()
        assert (sheep in w.animals()) is survives and a in w.animals()


def test_pack_share_splits_the_kill_among_the_pack():
    """Energy is conserved: 15 split over two wolves is 8 for the killer and 7 for the helper."""
    w = _world(LawsConfig(predation="pack_share", pack_size=2))
    sheep, killer = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    w._hunt(killer)
    assert sheep in w.animals() and killer.energy == 20  # alone: no kill
    helper, far = _place(w, "wolf", 6, 6, 20), _place(w, "wolf", 10, 10, 20)
    w._hunt(killer)
    assert sheep not in w.animals()
    assert (killer.energy, helper.energy, far.energy) == (28, 27, 20)


def test_plain_pack_still_feeds_only_the_killer():
    w = _world(LawsConfig(predation="pack", pack_size=2))
    _place(w, "sheep", 5, 5)
    killer, helper = _place(w, "wolf", 5, 5, 20), _place(w, "wolf", 6, 6, 20)
    w._hunt(killer)
    assert (killer.energy, helper.energy) == (35, 20)


def test_grazing_order_laws():
    """acting_order keeps the oldest sheep first; random_order lets either win a shared cell."""
    w = _world(LawsConfig(grazing="acting_order"))
    a, b = _place(w, "sheep", 0, 0), _place(w, "sheep", 0, 0)
    assert all(w.laws["grazing"].apply(w, [a, b]) == [a, b] for _ in range(20))
    w = _world(LawsConfig(grazing="random_order"))
    a, b = _place(w, "sheep", 0, 0), _place(w, "sheep", 0, 0)
    firsts = set()
    for _ in range(50):
        order = w.laws["grazing"].apply(w, [a, b])
        assert sorted(order, key=id) == sorted([a, b], key=id)
        firsts.add(order[0].unique_id)
    assert firsts == {a.unique_id, b.unique_id}


def test_existing_worlds_unchanged_by_new_laws():
    """Golden values for micro, herd and pack-hunters (patch 1.0.0 numbers, rules-0.4.0 brain).

    If this fails, a law change altered a world: that needs a patch bump, not a new pin.
    Re-pinned once for a perception change, not a law change: animals now see others on
    their own cell ("wolf here") and rules-0.3.0 reacts to it. Re-pinned for patch 1.0.0,
    which changed micro's numbers and added herd (BAL-006, BAL-004); pack-hunters kept its pin.
    """
    from pathlib import Path

    from herdmind.brains.registry import make_brains
    from herdmind.common.config import load_config

    configs = Path(__file__).parents[2] / "configs"
    golden = {
        "micro": (104, 10, 1757, 348),
        "herd": (112, 9, 2038, 360),
        "pack-hunters": (5, 0, 48, 385),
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
        w = _world(LawsConfig(grazing="random_order"))
        sheep = [_place(w, "sheep", 0, 0) for _ in range(6)]
        orders.append([a.unique_id for a in w.laws["grazing"].apply(w, sheep)])
    assert orders[0] == orders[1]
    assert orders[0] != sorted(orders[0])  # it did shuffle (seeded, so this cannot flake)


def test_kill_radius_reaches_neighbouring_cells():
    """0 (the default) is the same cell only; 1 adds the 8 neighbours, diagonals included."""
    for radius, dist, killed in ((0, 1, False), (1, 1, True), (1, 2, False)):
        w = _world(LawsConfig(kill_radius=radius))
        sheep, wolf = _place(w, "sheep", 5 + dist, 5 + dist), _place(w, "wolf", 5, 5, 20)
        w._hunt(wolf)
        assert (sheep not in w.animals()) is killed, (radius, dist)


def _odds_world(extra_wolves, extra_sheep):
    """predation_success 0.5 and group_effect 0.5: one net wolf makes 100 %, one net sheep 0 %."""
    wolf_t = SpeciesTraits(count=0, start_energy=20, predation_success=0.5, breed_chance=0.0)
    w = _world(LawsConfig(predation="group_odds", group_effect=0.5), wolf=wolf_t)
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
    s = WorldSpec(laws=LawsConfig(predation="group_odds", group_effect=0.1, kill_radius=1))
    text = briefing(s, "wolf")
    assert "A wolf that ends a step within 1 cell of a sheep kills and eats it" in text
    assert "plus 10% for every other wolf and minus 10% for every other sheep" in text


def test_random_order_wording_follows_bites():
    one = WorldSpec(laws=LawsConfig(grazing="random_order"))
    assert "gets all of its grass" in briefing(one, "sheep")
    three = dataclasses.replace(one, grid=dataclasses.replace(one.grid, max_bites=3))
    text = briefing(three, "sheep")
    assert "gets all of its grass" not in text and "take one bite each in random order" in text


def test_pack_share_wording_names_the_killer_when_reach_is_longer():
    same = WorldSpec(laws=LawsConfig(predation="pack_share"))
    assert "the wolf on the sheep's cell gets any remainder" in briefing(same, "wolf")
    reach = WorldSpec(laws=LawsConfig(predation="pack_share", kill_radius=1))
    assert "the killer gets any remainder" in briefing(reach, "wolf")
