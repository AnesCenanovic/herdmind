from pathlib import Path

import pytest

from herdmind.common.config import load_config
from herdmind.world.describe import briefing, describe_world
from herdmind.world.spec import LawsConfig, SpeciesTraits, WorldSpec

CONFIGS = Path(__file__).parents[2] / "configs"


@pytest.mark.parametrize("path", sorted(CONFIGS.glob("*.yaml")), ids=lambda p: p.name)
def test_every_shipped_config_loads(path):
    assert isinstance(load_config(path, WorldSpec), WorldSpec)


def test_partial_config_keeps_defaults():
    spec = load_config(CONFIGS / "pack-hunters.yaml", WorldSpec)
    assert spec.laws.predation == "pack" and spec.species.wolf.speed == 2
    assert spec.grid.width == 20 and spec.species.sheep.vision == 4  # defaults


def test_bad_values_are_rejected():
    with pytest.raises(ValueError, match="speed"):
        SpeciesTraits(count=1, start_energy=5, speed=0)
    with pytest.raises(ValueError, match="breed_chance"):
        SpeciesTraits(count=1, start_energy=5, breed_chance=1.5)
    with pytest.raises(ValueError, match="predation law"):
        LawsConfig(predation="merciful")


def test_briefing_states_laws_and_goal_as_facts():
    text = briefing(load_config(CONFIGS / "pack-hunters.yaml", WorldSpec), "sheep")
    assert "at least 2 wolves are within 1 cell" in text
    assert "70% of the time" in text
    assert "Wolves move up to 2 cells per step" in text
    assert text.endswith("You are a sheep. Your goal: stay alive and have offspring.")
    assert "should" not in text.lower()  # facts, never advice


def test_description_includes_what_animals_are_not_told():
    text = describe_world(WorldSpec())
    assert "40 sheep, 8 wolves" in text and "Layout seed 0, run seed 0" in text
    assert "always kills" in text


def test_brains_take_a_name_or_brain_and_profile(tmp_path):
    f = tmp_path / "w.yaml"
    f.write_text("brains:\n  sheep: {brain: rules, profile: calm}\n  wolf: rules\n")
    spec = load_config(f, WorldSpec)
    assert spec.brain_choices() == {"sheep": ("rules", "calm"), "wolf": ("rules", "default")}
    f.write_text("brains:\n  sheep: {brain: rules, profil: calm}\n")
    with pytest.raises(Exception):  # noqa: B017 - omegaconf's error type is internal
        load_config(f, WorldSpec)


def test_law_numbers_are_validated():
    with pytest.raises(ValueError, match="mate_radius"):
        LawsConfig(mate_radius=0)
    with pytest.raises(ValueError, match="child_energy_share"):
        LawsConfig(child_energy_share=1.0)
    with pytest.raises(ValueError, match="move_cost"):
        LawsConfig(move_cost=-1)
    with pytest.raises(ValueError, match="0 energy"):  # floor(20 * 0.04) == 0
        WorldSpec(laws=LawsConfig(child_energy_share=0.04))


def test_briefing_follows_law_numbers():
    laws = LawsConfig(
        predation="pack", pack_radius=2, breeding="needs_mate", mate_radius=3,
        disease="contagious", contagion_radius=2, metabolism="movement", move_cost=2,
        child_energy_share=0.25,
    )  # fmt: skip
    text = briefing(WorldSpec(laws=laws), "wolf")
    assert "wolves are within 2 cells of the sheep" in text
    assert "another animal of its kind is within 3 cells" in text
    assert "its kind within 2 cells." in text
    assert "plus 2 energy for every cell they move" in text
    assert "takes 25% of the parent's energy" in text
    assert "ends a step on the same cell as a sheep" in text


def test_with_brains_swaps_named_species_only():
    from herdmind.world.spec import with_brains

    spec = with_brains(WorldSpec(), ["wolf=jev", "sheep=rules:fast"])
    assert spec.brain_choices() == {"sheep": ("rules", "fast"), "wolf": ("jev", "default")}
    assert with_brains(spec, []) == spec
    with pytest.raises(ValueError):
        with_brains(spec, ["jev"])
    with pytest.raises(TypeError):
        with_brains(spec, ["cow=jev"])


def test_pack_share_world_briefs_its_new_laws_as_facts():
    text = briefing(load_config(CONFIGS / "pack-share.yaml", WorldSpec), "wolf")
    assert "20 energy of the kill is split evenly among all wolves within 1 cell" in text
    assert "chosen at random, gets all of its grass" in text
    assert "should" not in text.lower()
