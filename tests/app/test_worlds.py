"""The builder's worlds: overrides on a current world, saved only as local variants."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from herdmind.app import worlds

RANDOM = {"sheep": {"brain": "random", "profile": "default"},
          "wolf": {"brain": "random", "profile": "default"}}  # fmt: skip
SETUP = worlds.Setup("micro", {"species": {"wolf": {"count": 7}}}, RANDOM, 0, 0, 3)


def test_spec_of_applies_overrides_brains_and_seeds() -> None:
    spec = worlds.spec_of(replace(SETUP, seed=4, world_seed=2))
    assert spec.species.wolf.count == 7
    assert (spec.seed, spec.world_seed, spec.steps) == (4, 2, 3)


@pytest.mark.parametrize(
    "setup",
    [replace(SETUP, base="no-such-world"), replace(SETUP, overrides={"grid": {"widthx": 3}})],
)
def test_spec_of_turns_bad_setups_into_value_errors(setup: worlds.Setup) -> None:
    with pytest.raises(ValueError):
        worlds.spec_of(setup)


def test_from_json_needs_both_species() -> None:
    body = {"base": "micro", "brains": {"sheep": RANDOM["sheep"]}, "seed": 0, "world_seed": 0,
            "steps": 1}  # fmt: skip
    with pytest.raises(ValueError):
        worlds.Setup.from_json(body)


def test_save_variant_writes_overrides_with_its_world(tmp_path: Path) -> None:
    path = worlds.save_variant("wolves7", SETUP, variants_dir=tmp_path)
    assert path.read_text(encoding="utf-8").startswith("# world: micro\n")
    assert worlds.variants(tmp_path) == [
        {"name": "wolves7", "world": "micro", "overrides": SETUP.overrides}
    ]
    with pytest.raises(ValueError, match="exists"):
        worlds.save_variant("wolves7", SETUP, variants_dir=tmp_path)
    worlds.save_variant("wolves7", SETUP, overwrite=True, variants_dir=tmp_path)


@pytest.mark.parametrize(
    ("name", "setup"),
    [
        ("Bad_Name", SETUP),
        ("empty", replace(SETUP, overrides={})),
        ("broken", replace(SETUP, overrides={"grid": {"widthx": 3}})),
    ],
)
def test_save_variant_refuses_before_writing(
    name: str, setup: worlds.Setup, tmp_path: Path
) -> None:
    with pytest.raises(ValueError):
        worlds.save_variant(name, setup, variants_dir=tmp_path)
    assert not list(tmp_path.iterdir())


def test_worlds_offers_schema_and_marks_paid_brains() -> None:
    w = worlds.worlds()
    assert "micro" in w["worlds"] and w["patch"]
    assert {f["key"] for f in w["schema"]["grid"]} >= {"width", "height"}
    assert "jev@default" in w["paid"] and not any(p.startswith("random@") for p in w["paid"])
    # A hybrid with Jev inside spends money too, though its own profile has no cap.
    assert "mixed@jev-20-rules" in w["paid"] and "mixed@rules-50-random" not in w["paid"]


def test_preview_is_the_starting_board() -> None:
    p = worlds.preview(SETUP)
    wolves = [a for a in p["frame"]["animals"] if a[1] == 1]
    assert p["frame"]["step"] == 0 and len(wolves) == 7


def test_a_broken_variant_file_is_left_out(tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text("a: [unclosed\n", encoding="utf-8")
    worlds.save_variant("good", SETUP, variants_dir=tmp_path)
    assert [v["name"] for v in worlds.variants(tmp_path)] == ["good"]
