"""Rock, sight, hearing, uneven grass and the generated map, on hand-drawn boards."""

from __future__ import annotations

import dataclasses
import json

import numpy as np
import pytest

from herdmind.brains.registry import make_brains
from herdmind.common.seeding import make_rng
from herdmind.encoding.state import parse, render
from herdmind.world.agents import Animal
from herdmind.world.describe import briefing
from herdmind.world.experiment import run_experiment
from herdmind.world.laws import breeding
from herdmind.world.layout import connected, make_layout
from herdmind.world.ledger import read_terrain
from herdmind.world.model import WorldModel
from herdmind.world.perception import PositionIndex, can_see, perceive, ready_mates, wrap_delta
from herdmind.world.spec import LayoutParams
from tests.specs import micro_spec

LAYOUT = LayoutParams(
    rock_fraction=0.09,
    ridges=4,
    ridge_turn=0.3,
    grass_islands=5,
    grass_roughness=0.7,
    sheep_groups=6,
    wolf_groups=4,
    loner_share=0.2,
    group_spread=2.0,
    wolf_gap=5,
)


def _spec(size=30, hearing=8, speed=1, layout=LAYOUT, **grid):
    base = micro_spec()
    sp = base.species
    return micro_spec(
        grid=dataclasses.replace(base.grid, width=size, height=size, **grid),
        species=dataclasses.replace(
            sp,
            sheep=dataclasses.replace(sp.sheep, hearing=hearing, speed=speed),
            wolf=dataclasses.replace(sp.wolf, hearing=hearing, speed=speed),
        ),
        layout=layout,
    )


def _world(rock=(), placements=(), **kw):
    """A bare 18x18 world with rock on exactly ``rock`` and only the placed animals."""
    spec = _spec(18, layout=dataclasses.replace(LAYOUT, wolf_gap=0), **kw)
    w = WorldModel(spec, make_brains(spec.brain_choices()))
    for a in w.animals():
        a.remove()
    w.rock[:], w.bites[:], w.regrow[:] = False, 0, 0
    for x, y in rock:
        w.rock[y, x] = True
    return w, [Animal(w, s, x, y, 30) for s, x, y in placements]


def _lines(w, a):
    return render(perceive(w, a)).splitlines()


# --- the map ---


@pytest.mark.parametrize("seed", range(8))
def test_map_is_valid_and_fixed_by_its_seed(seed):
    spec = _spec(grass_fraction=0.35)
    a, b = make_layout(spec, make_rng(seed)), make_layout(spec, make_rng(seed))
    assert (a.rock == b.rock).all() and (a.grass == b.grass).all() and a.starts == b.starts
    assert a.rock.sum() == 81  # 9 % of 900
    assert a.grass.sum() == round(0.35 * 819) and not (a.grass & a.rock).any()
    assert connected(~a.rock)
    for s in ("sheep", "wolf"):
        assert len(a.starts[s]) == spec.species.of(s).count
        assert not any(a.rock[y, x] for x, y in a.starts[s])
    for wx, wy in a.starts["wolf"]:
        for sx, sy in a.starts["sheep"]:
            assert abs(wrap_delta(wx, sx, 30)) + abs(wrap_delta(wy, sy, 30)) >= 5


def test_connected_sees_a_walled_off_cell():
    free = np.ones((5, 5), dtype=bool)
    assert connected(free)
    free[[1, 3, 2, 2], [2, 2, 1, 3]] = False  # the four sides of (2, 2)
    assert not connected(free)


def test_map_favours_no_axis_or_place():
    """Rock runs along rows as often as along columns, and lands evenly over the board."""
    spec = _spec()
    rocks = [make_layout(spec, make_rng(s)).rock for s in range(150)]
    across = sum((r & np.roll(r, 1, 1)).sum() for r in rocks)
    down = sum((r & np.roll(r, 1, 0)).sum() for r in rocks)
    assert 0.9 < across / down < 1.1
    total = sum(r.astype(int) for r in rocks)
    halves = [total[:15].sum() / total[15:].sum(), total[:, :15].sum() / total[:, 15:].sum()]
    assert all(0.85 < h < 1.18 for h in halves)


def test_impossible_map_is_an_error():
    spec = _spec(layout=dataclasses.replace(LAYOUT, wolf_gap=60))
    with pytest.raises(ValueError, match="no valid map"):
        make_layout(spec, make_rng(0))


def test_a_ridge_that_cannot_grow_is_an_error_not_a_hang():
    # It never turns, so it circles one row of 30 cells and can never reach 180.
    stuck = dataclasses.replace(LAYOUT, ridges=1, ridge_turn=0.0, rock_fraction=0.2)
    with pytest.raises(ValueError, match="ridge_turn"):
        make_layout(_spec(layout=stuck), make_rng(1))


def test_hearing_across_half_the_grid_is_refused():
    with pytest.raises(ValueError, match="under half the grid"):
        _spec(size=16, hearing=8)


# --- rock ---


def test_moves_onto_or_across_rock_are_not_offered():
    w, (a,) = _world([(5, 4), (7, 5)], [("sheep", 5, 5)], speed=3)
    moves = {(x.direction, x.distance) for x in w.open_actions(a) if x.kind == "move"}
    assert moves == {("east", 1), *((d, n) for d in ("south", "west") for n in (1, 2, 3))}
    assert any(x.kind == "stay" for x in w.open_actions(a))


@pytest.mark.parametrize("speed", [1, 2, 3])
def test_nobody_ever_stands_on_rock_and_nothing_grows_there(speed):
    spec = _spec(speed=speed, bare_slowdown=4)
    w = WorldModel(spec, make_brains({"sheep": "random", "wolf": "random"}))
    for _ in range(40):
        w.step()
        assert not any(w.rock[a.y, a.x] for a in w.animals())
    assert not w.bites[w.rock].any()


# --- sight ---


def test_rock_blocks_the_straight_line():
    w, (sheep, _) = _world([(6, 5)], [("sheep", 5, 5), ("wolf", 8, 5)])
    assert "wolves in sight: 0" in _lines(w, sheep)
    w.rock[5, 6] = False
    assert "wolf 3 cells east" in _lines(w, sheep)


def test_corners_do_not_block_but_a_crossed_cell_does():
    w, _ = _world([(1, 0), (0, 1)])
    assert can_see(w, 0, 0, 1, 1)  # between two rocks that touch at the corner
    assert not can_see(w, 0, 0, 2, 1)  # this line clips (1, 0)


def test_sight_works_both_ways():
    w, _ = _world()
    rng = make_rng(0)
    w.rock[:] = rng.random(w.rock.shape) < 0.3
    for _ in range(400):
        x, y = (int(v) for v in rng.integers(18, size=2))
        dx, dy = (int(v) for v in rng.integers(-4, 5, size=2))
        bx, by = (x + dx) % 18, (y + dy) % 18
        assert can_see(w, x, y, dx, dy) == can_see(w, bx, by, -dx, -dy)


def test_grass_and_mates_behind_rock_are_hidden():
    w, (a, b) = _world([(6, 5)], [("sheep", 5, 5), ("sheep", 7, 5)])
    w.bites[5, 7] = 3
    assert not any(line.startswith("grass ") and "cell" in line for line in _lines(w, a))
    assert ready_mates(w, a) == 0
    w.rock[5, 6] = False
    assert ready_mates(w, a) == 1 == ready_mates(w, a, PositionIndex([a, b], w.spec.grid))


def test_a_mate_behind_rock_does_not_allow_breeding():
    w, (a, _) = _world([(6, 5)], [("sheep", 5, 5), ("sheep", 7, 5)])
    law = breeding.KINDS["needs_mate"]
    before = w.rng.bit_generator.state
    assert not any(law.apply(w, a) for _ in range(200))
    assert w.rng.bit_generator.state == before  # no mate, no draw
    w.rock[5, 6] = False
    assert any(law.apply(w, a) for _ in range(200))


# --- hearing ---


def test_hears_movers_out_of_sight_only():
    w, (me, seen, far, silent, behind, too_far) = _world(
        [(5, 4)],
        [
            ("sheep", 5, 5),
            ("sheep", 6, 5),  # in sight
            ("sheep", 11, 5),  # 6 cells east
            ("sheep", 5, 10),  # 5 cells south, stayed put
            ("wolf", 5, 3),  # 2 cells north, behind the rock
            ("wolf", 10, 9),  # 9 cells away
        ],
    )
    for a in (seen, far, behind, too_far):
        a.moved = True
    lines = _lines(w, me)
    assert "sheep heard beyond sight: 1 east" in lines
    assert "wolves heard beyond sight: 1 north" in lines
    assert "rock next to you: north" in lines
    silent.moved = True
    heard = dict(perceive(w, me).heard)
    assert dict(heard["sheep"]) == {"east": 1, "south": 1}


def test_a_diagonal_sound_is_either_axis_equally_often():
    w, (me, o) = _world([], [("sheep", 2, 2), ("wolf", 5, 5)])
    o.moved = True
    got = [dict(perceive(w, me).heard)["wolf"][0][0] for _ in range(400)]
    assert set(got) == {"south", "east"} and 150 < got.count("south") < 250


def test_moving_makes_noise_and_staying_does_not():
    w, (a, b) = _world([], [("sheep", 2, 2), ("sheep", 8, 8)])
    w._move(a, w.open_actions(a)[0])
    assert a.moved and not b.moved
    w._move(a, next(x for x in w.open_actions(a) if x.kind == "stay"))
    assert not a.moved


def test_text_round_trips_and_old_worlds_keep_theirs():
    w, (me, o) = _world([(5, 4)], [("sheep", 5, 5), ("wolf", 10, 5)])
    for o.moved in (False, True):
        p = perceive(w, me)
        assert parse(render(p)) == p
    assert "sheep heard beyond sight: none" in _lines(w, me)
    plain = WorldModel(micro_spec(), make_brains({"sheep": "rules", "wolf": "rules"}))
    text = render(perceive(plain, plain.animals()[0]))
    assert "rock" not in text and "heard" not in text
    assert "rock" not in plain.briefings["sheep"] and "hear" not in plain.briefings["sheep"]
    told = briefing(_spec(bare_slowdown=4), "wolf")
    assert "Some cells are rock" in told and "4 times slower" in told
    assert "Wolves hear every animal up to 8 cells away" in told


def test_a_diagonal_sighting_is_either_axis_only_with_fair_diagonals():
    for fair, want in ((None, {"south"}), (True, {"south", "east"})):
        w, (me, _) = _world([], [("sheep", 2, 2), ("wolf", 4, 4)])
        w.spec = dataclasses.replace(w.spec, fair_diagonals=fair)
        got = [perceive(w, me).nearest("wolf").direction for _ in range(400)]
        assert set(got) == want
        if fair:
            assert 150 < got.count("south") < 250


def test_tied_diagonal_sightings_favour_no_direction():
    # Four wolves, all 4 cells away, one on each diagonal: every direction a quarter each.
    corners = [("wolf", 9 + dx, 9 + dy) for dx in (-2, 2) for dy in (-2, 2)]
    w, (me, *_) = _world([], [("sheep", 9, 9), *corners])
    w.spec = dataclasses.replace(w.spec, fair_diagonals=True)
    got = [perceive(w, me).nearest("wolf").direction for _ in range(800)]
    assert all(150 < got.count(d) < 250 for d in ("north", "south", "east", "west"))


def test_briefing_explains_sighting_lines_only_with_fair_diagonals():
    spec = _spec()
    fact = "A direction is the longer of the two ways to get there"
    for species in ("wolf", "sheep"):
        assert fact not in briefing(spec, species)
        assert fact in briefing(dataclasses.replace(spec, fair_diagonals=True), species)


# --- grass ---


def test_empty_cells_regrow_slower_away_from_grass():
    w, _ = _world(bare_slowdown=4, grass_regrow_steps=3, max_bites=1)
    w.bites[5, 5] = 1
    w.regrow[5, 6] = w.regrow[0, 0] = 3  # beside grass; alone
    grown = {}
    for w.step_no in range(1, 13):
        w._regrow()
        for x, y in ((6, 5), (0, 0)):
            if w.bites[y, x]:
                grown.setdefault((x, y), w.step_no)
    assert grown == {(6, 5): 3, (0, 0): 12}  # 3 ticks at every step, and at every 4th


def test_grass_comes_back_from_a_completely_bare_map():
    w, _ = _world(bare_slowdown=4, grass_regrow_steps=3, max_bites=1)
    w.regrow[:] = 3
    for w.step_no in range(1, 13):
        w._regrow()
    assert (w.bites == 1).all()


# --- run folder ---


def test_run_writes_the_rock_once(tmp_path):
    spec = dataclasses.replace(_spec(), steps=2)
    run = run_experiment(spec, tmp_path)
    rows = read_terrain(run)
    assert len(rows) == 30 and sum(r.count("^") for r in rows) == 81
    assert list(rows) == json.loads((run / "terrain.json").read_text())
    plain = run_experiment(dataclasses.replace(micro_spec(), steps=2), tmp_path / "plain")
    assert read_terrain(plain) == ()
