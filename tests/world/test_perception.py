"""What an animal senses: the text every brain reads, so the geometry is checked by hand."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from herdmind.brains.registry import make_brains
from herdmind.encoding.state import render
from herdmind.world.agents import Animal
from herdmind.world.model import WorldModel
from herdmind.world.perception import (
    PositionIndex,
    animals_near,
    counted_radii,
    direction,
    perceive,
    wrap_delta,
)
from tests.specs import micro_spec


@pytest.mark.parametrize(
    ("a", "b", "size", "want"),
    [(0, 1, 10, 1), (0, 9, 10, -1), (9, 0, 10, 1), (0, 5, 10, 5), (0, 6, 10, -4)],
)
def test_wrap_delta_takes_the_short_way_round(a, b, size, want):
    assert wrap_delta(a, b, size) == want
    assert wrap_delta(np.array([a]), np.array([b]), size)[0] == want  # metrics use arrays


def test_direction_ties_go_vertical():
    assert direction(2, 2) == "south" and direction(-3, 1) == "west"


def _world(placements):
    """A 10x10 world with no grass and exactly the animals in ``placements``."""
    grid = dataclasses.replace(micro_spec().grid, width=10, height=10, grass_fraction=0.0)
    spec = micro_spec(grid=grid)
    w = WorldModel(spec, make_brains(spec.brain_choices()))
    for a in w.animals():
        a.remove()
    return w, [Animal(w, s, x, y, 10) for s, x, y in placements]


def test_sighting_across_the_wrapped_edge():
    w, (sheep, _) = _world([("sheep", 0, 0), ("wolf", 9, 0)])
    assert render(perceive(w, sheep)).splitlines()[3] == "wolf 1 cell west"


def test_animal_on_the_same_cell_is_seen_here():
    w, (sheep, wolf) = _world([("sheep", 4, 4), ("wolf", 4, 4)])
    assert "wolf here" in render(perceive(w, sheep)).splitlines()
    assert "sheep here" in render(perceive(w, wolf)).splitlines()


def test_counts_everyone_in_vision_but_itself():
    # vision 4: the sheep sees the two sheep 1 and 4 cells away and the wolf on its cell,
    # not the sheep 5 cells away.
    w, (me, *_) = _world(
        [("sheep", 0, 0), ("sheep", 1, 0), ("sheep", 2, 2), ("sheep", 3, 2), ("wolf", 0, 0)]
    )
    assert perceive(w, me).in_sight == (("sheep", 2), ("wolf", 1))
    assert render(perceive(w, me)).splitlines()[-2:] == ["sheep in sight: 2", "wolves in sight: 1"]


def test_nothing_seen_beyond_vision():
    # vision 4 is Manhattan: (3, 2) away is 5 cells
    w, (sheep, _) = _world([("sheep", 0, 0), ("wolf", 3, 2)])
    assert "wolf" not in render(perceive(w, sheep))


def test_animals_near_counts_diagonals_and_excludes_self():
    w, (a, b, _) = _world([("sheep", 0, 0), ("sheep", 9, 9), ("sheep", 2, 0)])
    assert animals_near(w, "sheep", 0, 0, radius=1, exclude=a) == [b]


def _baseline_world(placements):
    """A 10x10 world with the baseline laws (herd_odds, contagious, needs_mate), no grass.

    ``placements`` are ``(species, x, y, energy)``; sheep breed at 20 (micro's threshold).
    """
    base = micro_spec()
    laws = dataclasses.replace(
        base.laws,
        predation="herd_odds",
        herd_min_others=4,
        herd_effect=0.05,
        herd_extra_effect=0.01,
        breeding="needs_mate",
        disease="contagious",
        disease_base=0.0,
        disease_per_neighbour=0.0,
        contagion_radius=1,
    )
    grid = dataclasses.replace(base.grid, width=10, height=10, grass_fraction=0.0)
    spec = micro_spec(grid=grid, laws=laws)
    w = WorldModel(spec, make_brains(spec.brain_choices()))
    for a in w.animals():
        a.remove()
    return w, [Animal(w, s, x, y, e) for s, x, y, e in placements]


def test_micro_text_has_no_law_lines():
    w, (sheep, _) = _world([("sheep", 0, 0), ("wolf", 1, 1)])
    p = perceive(w, sheep)
    assert p.near == () and p.ready_in_sight is None
    assert "within" not in render(p) and "ready" not in render(p)


def test_baseline_counts_neighbours_within_the_law_radius_with_diagonals():
    # Chebyshev radius 1: (1, 1) and the wrapped (9, 0) count, (2, 0) does not.
    w, (me, *_) = _baseline_world(
        [
            ("sheep", 0, 0, 10),
            ("sheep", 1, 1, 10),
            ("sheep", 9, 0, 10),
            ("sheep", 2, 0, 10),
            ("wolf", 0, 9, 10),
        ]
    )
    lines = render(perceive(w, me)).splitlines()
    assert "sheep within 1 cell: 2" in lines
    assert "wolves within 1 cell: 1" in lines


def test_ready_to_breed_counts_own_kind_in_sight_at_threshold():
    t = micro_spec().species.of("sheep").breed_threshold
    # ready: (1, 0) at threshold; not ready: (2, 0) one short, (3, 2) out of sight,
    # the wolf is another kind, and the animal itself is never counted.
    w, (me, *_) = _baseline_world(
        [
            ("sheep", 0, 0, t),
            ("sheep", 1, 0, t),
            ("sheep", 2, 0, t - 1),
            ("sheep", 3, 2, t),
            ("wolf", 1, 1, 100),
        ]
    )
    p = perceive(w, me)
    assert p.ready_in_sight == 1
    assert render(p).splitlines()[-1] == "sheep in sight ready to breed: 1"


@pytest.mark.parametrize(
    ("predation", "disease", "pack", "contagion", "want"),
    [
        ("herd_odds", "contagious", 2, 1, (1, 2)),
        ("herd_odds", "contagious", 1, 1, (1,)),
        ("group_odds", "none", 1, None, (1,)),  # group_odds counts near the prey too
        ("always_kill", "contagious", 1, 3, (3,)),
    ],
)
def test_counted_radii_follow_the_laws(predation, disease, pack, contagion, want):
    extra = {}
    if predation == "herd_odds":
        extra |= {"herd_min_others": 4, "herd_effect": 0.05, "herd_extra_effect": 0.01}
    if disease == "contagious":
        extra |= {"disease_base": 0.0, "disease_per_neighbour": 0.0}
    laws = dataclasses.replace(
        micro_spec().laws,
        predation=predation,
        disease=disease,
        pack_radius=pack,
        contagion_radius=contagion,
        **extra,
    )
    assert counted_radii(laws) == want


def test_equally_near_grass_is_reported_in_every_direction():
    # Grass 1 cell away on all four sides: the scan used to report north every time.
    w, (sheep,) = _world([("sheep", 4, 4)])
    for x, y in ((4, 3), (3, 4), (5, 4), (4, 5)):
        w.bites[y, x] = 1
    picks = [render(perceive(w, sheep)).splitlines()[3] for _ in range(400)]
    counts = {d: picks.count(f"grass 1 cell {d}") for d in ("north", "west", "east", "south")}
    assert sum(counts.values()) == 400
    assert all(60 <= n <= 140 for n in counts.values()), counts  # 100 each expected


def test_a_nearer_find_restarts_the_tie_count():
    # Three wolves tie at distance 2, then two at distance 1 (scanned in creation order).
    # The nearer pair must split about evenly; a tie count carried over from distance 2
    # would let the second of them win only 1 time in 4.
    w, (sheep, *_) = _world(
        [
            ("sheep", 4, 4),
            ("wolf", 4, 2),
            ("wolf", 2, 4),
            ("wolf", 6, 4),
            ("wolf", 5, 4),
            ("wolf", 4, 5),
        ]
    )
    picks = [
        render(perceive(w, sheep)).splitlines()[3] for _ in range(400)
    ]  # fixture seed: deterministic
    assert set(picks) == {"wolf 1 cell east", "wolf 1 cell south"}
    assert 160 <= picks.count("wolf 1 cell south") <= 240, picks.count("wolf 1 cell south")


def _crowd(seed: int, n: int = 60):
    """A 10x10 world with ``n`` animals at random cells, many sharing one."""
    rng = np.random.default_rng(seed)
    kinds = ("sheep", "wolf")
    return _world(
        [(kinds[int(rng.integers(2))], *map(int, rng.integers(10, size=2))) for _ in range(n)]
    )


@pytest.mark.parametrize("reach", [0, 1, 3, 4, 5, 9])
def test_index_finds_what_a_full_scan_finds_in_scan_order(reach):
    w, animals = _crowd(1)
    index = PositionIndex(w.animals(), w.spec.grid)
    for x, y in [(0, 0), (9, 9), (5, 0), (3, 7)]:  # edges wrap, reach 5+ covers the grid
        want = [
            a
            for a in w.animals()
            if max(abs(wrap_delta(x, a.x, 10)), abs(wrap_delta(y, a.y, 10))) <= reach
        ]
        assert index.around(x, y, reach) == want  # same animals, same order, none twice


@pytest.mark.parametrize("radius", [0, 1, 2, 6])
def test_animals_near_is_the_same_with_an_index(radius):
    w, animals = _crowd(2)
    index = PositionIndex(w.animals(), w.spec.grid)
    for a in animals[:15]:
        for kind in ("sheep", "wolf"):
            plain = animals_near(w, kind, a.x, a.y, radius, exclude=a)
            assert animals_near(w, kind, a.x, a.y, radius, exclude=a, index=index) == plain


def test_perception_and_its_tie_breaks_do_not_change_with_a_shared_index():
    """Tie-breaks draw from the run's RNG as things are met, so the order must hold too."""
    spec = dataclasses.replace(micro_spec(), laws=dataclasses.replace(
        micro_spec().laws, breeding="needs_mate"))  # fmt: skip
    worlds = [WorldModel(spec, make_brains(spec.brain_choices())) for _ in range(2)]
    plain = [perceive(worlds[0], a) for a in worlds[0].animals()]
    index = PositionIndex(worlds[1].animals(), spec.grid)
    shared = [perceive(worlds[1], a, index) for a in worlds[1].animals()]
    assert shared == plain
    assert worlds[0].rng.random() == worlds[1].rng.random()  # same number of draws


def test_index_after_a_removal_matches_a_scan_of_the_survivors():
    w, animals = _crowd(3)
    index = PositionIndex(w.animals(), w.spec.grid)
    for dead in animals[::4]:
        dead.remove()
        index.remove(dead)
    for x, y in [(0, 0), (4, 6)]:
        want = [
            a
            for a in w.animals()
            if max(abs(wrap_delta(x, a.x, 10)), abs(wrap_delta(y, a.y, 10))) <= 2
        ]
        assert index.around(x, y, 2) == want


def test_laws_read_the_world_index_only_while_a_phase_keeps_it():
    w, animals = _crowd(4)
    me = animals[0]
    plain = animals_near(w, "sheep", me.x, me.y, 2, exclude=me)
    w.positions = PositionIndex(w.animals(), w.spec.grid)
    assert animals_near(w, "sheep", me.x, me.y, 2, exclude=me) == plain
    w.positions = None
    w.step()
    assert w.positions is None  # never left behind, so a later move cannot make it stale


def test_world_index_follows_kills_during_a_hunt():
    """Kills are the one change while the world keeps an index; later counts must see them."""
    w, animals = _crowd(5)
    w.positions = PositionIndex(w.animals(), w.spec.grid)
    sheep = [a for a in animals if a.species == "sheep"]
    for dead in sheep[::3]:
        w._kill(dead, "eaten")
        for me in animals[:10]:
            with_index = animals_near(w, "sheep", me.x, me.y, 2, exclude=me)
            scan = [
                o
                for o in w.animals("sheep")
                if o is not me
                and max(abs(wrap_delta(me.x, o.x, 10)), abs(wrap_delta(me.y, o.y, 10))) <= 2
            ]
            assert with_index == scan
    w.positions = None
