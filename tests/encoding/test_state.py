import numpy as np
import pytest

from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import HERE, Perception, Sighting, parse, render

P = Perception(
    "sheep",
    12,
    True,
    (Sighting("wolf", 2, "north"), Sighting("grass", 1, "east")),
    (("sheep", 3), ("wolf", 1)),
)


def test_render_is_perceptions_only():
    assert render(P) == (
        "species: sheep\nenergy: 12\ngrass here: yes\nwolf 2 cells north\ngrass 1 cell east\n"
        "sheep in sight: 3\nwolves in sight: 1"
    )


def test_parse_inverts_render():
    assert parse(render(P)) == P


def test_engine_shuffles_but_keeps_option_set_and_briefing():
    actions = actions_for("sheep", 1)
    labels = {a.label for a in actions}
    qs = [encode(1, P, actions, "facts", np.random.default_rng(s)) for s in range(20)]
    assert len({q.options for q in qs}) > 1
    assert all(set(q.options) == labels and q.briefing == "facts" for q in qs)


def test_engine_is_deterministic_for_a_seed():
    actions = actions_for("wolf", 2)
    a = encode(1, P, actions, "", np.random.default_rng(5))
    b = encode(1, P, actions, "", np.random.default_rng(5))
    assert a == b


def test_same_cell_sighting_renders_as_here_and_parses_back():
    p = Perception("sheep", 3, False, (Sighting("wolf", 0, HERE),))
    assert render(p).endswith("\nwolf here")
    assert parse(render(p)) == p


def test_unknown_species_count_is_an_error_not_a_skip():
    with pytest.raises(ValueError, match="unparseable"):
        parse("species: sheep\nenergy: 3\nfoxes in sight: 2")


def test_partial_grass_reads_as_bites_and_parses_back():
    p = Perception("sheep", 3, 2, (), (("sheep", 0), ("wolf", 0)), grass_max=3)
    assert "grass here: 2 of 3" in render(p).splitlines()
    assert parse(render(p)) == p


def test_no_eat_option_without_eat_option():
    assert "eat" not in {a.kind for a in actions_for("sheep", 1, eat_option=False)}
    assert actions_for("wolf", 2, eat_option=False) == actions_for("wolf", 2)


def test_law_lines_render_and_parse_back():
    p = Perception(
        "wolf",
        30,
        None,
        (),
        (("sheep", 4), ("wolf", 2)),
        near=((1, "sheep", 3), (2, "wolf", 0)),
        ready_in_sight=1,
    )
    assert render(p).splitlines()[-3:] == [
        "sheep within 1 cell: 3",
        "wolves within 2 cells: 0",
        "wolves in sight ready to breed: 1",
    ]
    assert parse(render(p)) == p


def test_ready_line_for_another_species_is_an_error():
    with pytest.raises(ValueError, match="unparseable"):
        parse("species: wolf\nenergy: 3\nsheep in sight ready to breed: 1")
