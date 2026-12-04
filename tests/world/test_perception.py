"""What an animal senses: the text every brain reads, so the geometry is checked by hand."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from herdmind.brains.registry import make_brains
from herdmind.encoding.state import render
from herdmind.world.agents import Animal
from herdmind.world.model import WorldModel
from herdmind.world.perception import animals_near, direction, perceive, wrap_delta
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
