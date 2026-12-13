"""Each law variant on a tiny hand-placed world."""

import dataclasses
from pathlib import Path

from herdmind.common.config import load_config
from herdmind.encoding.actions import Action
from herdmind.world.agents import Animal
from herdmind.world.describe import briefing
from herdmind.world.laws.disease import disease_chance
from herdmind.world.laws.predation import herd_protection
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
    in 1.0.1 with the law code only it used; micro and herd kept their pins. Re-pinned for a
    second perception change: equally near sightings are now picked with the run's RNG
    instead of by scan order (docs/research/perception-tiebreak.md).
    """
    from pathlib import Path

    from herdmind.brains.registry import make_brains
    from herdmind.common.config import load_config

    configs = Path(__file__).parents[2] / "configs"
    golden = {
        "micro": (102, 11, 2067, 332),
        "herd": (116, 9, 2023, 318),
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


BASELINE = load_config(Path(__file__).parents[2] / "configs" / "baseline.yaml", WorldSpec)


def test_herd_protection_starts_at_the_herd_size():
    """baseline: nothing below 4 other sheep, 5 % at 4, then 1 % more per sheep."""
    laws = BASELINE.laws
    got = [round(herd_protection(laws, n), 10) for n in (0, 3, 4, 5, 9)]
    assert got == [0.0, 0.0, 0.05, 0.06, 0.1]


def _herd_world(other_wolves, other_sheep, base=0.5):
    wolf_t = _traits("wolf", predation_success=base)
    w = _world(BASELINE.laws, wolf=wolf_t)
    prey, hunter = _place(w, "sheep", 5, 5), _place(w, "wolf", 5, 5, 20)
    for i in range(other_wolves):
        _place(w, "wolf", 4, 4 + i % 3, 20)
    for i in range(other_sheep):
        _place(w, "sheep", 6, 4 + i % 3)
    _place(w, "sheep", 9, 9)  # out of pack_radius: never counts
    _place(w, "wolf", 9, 9, 20)
    return w, prey, hunter


def test_herd_odds_hand_computed_chances():
    """Kill rate over many draws matches 0.5 + 0.1 * wolves - herd protection, clamped."""
    cases = {
        (0, 0): 0.5,
        (2, 0): 0.7,
        (0, 3): 0.5,  # 3 other sheep: no herd yet
        (0, 4): 0.45,
        (0, 6): 0.43,
        (2, 6): 0.63,
    }
    for (wolves, sheep), expected in cases.items():
        w, prey, hunter = _herd_world(wolves, sheep)
        kills = sum(bool(w.laws["predation"].apply(w, hunter, prey)) for _ in range(4000))
        assert abs(kills / 4000 - expected) < 0.03, (wolves, sheep, kills)


def test_herd_odds_clamps_to_certain_kill():
    w, prey, hunter = _herd_world(6, 0)  # 0.5 + 0.6 > 1
    assert all(w.laws["predation"].apply(w, hunter, prey) for _ in range(50))


def _mate_world():
    sheep_t = dataclasses.replace(_traits("sheep"), breed_chance=1.0)
    return _world(BASELINE.laws, sheep=sheep_t)


def test_needs_mate_requires_a_partner_over_its_threshold_nearby():
    """A mate counts within the sheep's vision (4, Manhattan); sheep breed_threshold 20.

    breed_chance is 1 here, so the mate is the only condition.
    """
    w = _mate_world()
    a = _place(w, "sheep", 5, 5, 25)
    assert not w.laws["breeding"].apply(w, a)  # alone
    partner = _place(w, "sheep", 7, 7, 19)  # Manhattan 4: in sight
    assert not w.laws["breeding"].apply(w, a)  # partner below its threshold
    _place(w, "sheep", 8, 7, 25)  # Manhattan 5: out of sight
    assert not w.laws["breeding"].apply(w, a)  # a ready sheep, but not in sight
    partner.energy = 20
    assert w.laws["breeding"].apply(w, a)  # partner in sight at its threshold
    a.energy = 19
    assert not w.laws["breeding"].apply(w, a)  # the breeder itself is below
    wolf = _place(w, "wolf", 5, 5, 99)
    assert not w.laws["breeding"].apply(w, wolf)  # sheep are no mates for a wolf


def test_needs_mate_costs_the_partner_nothing():
    no_disease = dataclasses.replace(BASELINE.laws, disease="none")
    w = _world(no_disease, sheep=dataclasses.replace(_traits("sheep"), breed_chance=1.0))
    a, b = _place(w, "sheep", 5, 5, 31), _place(w, "sheep", 5, 5, 22)
    w._upkeep()  # after the burn 30 and 21: both breed, each pays only for its own offspring
    assert (a.energy, b.energy) == (15, 11)
    assert len(w.animals("sheep")) == 4


def test_disease_chance_counts_neighbours_of_the_own_kind():
    laws = BASELINE.laws  # base 0.0005, 0.00025 per neighbour
    assert [round(disease_chance(laws, n), 10) for n in (0, 1, 4)] == [0.0005, 0.00075, 0.0015]
    hot = dataclasses.replace(laws, disease_base=0.0, disease_per_neighbour=0.5)
    assert disease_chance(hot, 3) == 1.0  # clamped

    w = _world(hot)
    lone = _place(w, "sheep", 5, 5)
    assert not any(w.laws["disease"].apply(w, lone) for _ in range(200))  # 0 neighbours
    _place(w, "wolf", 5, 5, 20)  # another species never counts
    _place(w, "sheep", 7, 7)  # 2 cells away never counts
    assert not any(w.laws["disease"].apply(w, lone) for _ in range(200))
    _place(w, "sheep", 6, 4)
    n = 4000
    sick = sum(w.laws["disease"].apply(w, lone) for _ in range(n))
    assert abs(sick / n - 0.5) < 0.03  # one neighbour: 50 %


def test_new_laws_need_their_numbers():
    import pytest

    for change, missing in (
        ({"predation": "herd_odds"}, "herd_min_others"),
        ({"disease": "contagious"}, "disease_base"),
    ):
        with pytest.raises(ValueError, match=missing):
            _laws(**change)
    with pytest.raises(ValueError, match="disease_base"):
        dataclasses.replace(BASELINE.laws, disease_base=1.5)


def test_baseline_briefing_states_the_new_laws():
    text = briefing(BASELINE, "sheep")
    assert "with a chance of 50%, plus 10% for every other wolf within 1 cell" in text
    assert "For a sheep with at least 4 other sheep within 1 cell, that chance is 5% lower" in text
    assert "1% lower again for every other sheep beyond 4" in text
    assert "another animal of its kind that it can see also has enough energy to breed" in text
    assert "chance of 0.05%, plus 0.025% for every other animal of its kind within 1 cell" in text
    assert "should" not in text.lower()
