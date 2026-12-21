from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pytest
from omegaconf import OmegaConf

from herdmind.brains import decider, registry
from herdmind.brains.registry import brain_record, make_brain, make_brains
from herdmind.brains.testing import check_brain_contract
from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import HERE, Perception, Sighting

PROFILES = Path(__file__).parents[2] / "configs" / "brains"


def _qs():
    rng = np.random.default_rng(0)
    sheep = Perception("sheep", 5, False, (Sighting("wolf", 2, "north"),))
    wolf = Perception("wolf", 20, None, (Sighting("sheep", 3, "east"),))
    return [
        encode(1, sheep, actions_for("sheep", 1), "", rng),
        encode(2, wolf, actions_for("wolf", 2), "", rng),
    ]


def test_contract():
    check_brain_contract(make_brain("rules"), _qs())


def test_sheep_flees_and_wolf_chases():
    qs = _qs()
    sheep, wolf = make_brain("rules").decide_batch(qs)
    assert qs[0].options[int(np.argmax(sheep.probs))] == "move south 1 cell"
    top = max(wolf.probs)
    best = {o for o, p in zip(qs[1].options, wolf.probs, strict=True) if p == top}
    assert best == {"move east 1 cell", "move east 2 cells"}


def test_species_naming_one_brain_share_it():
    brains = make_brains({"sheep": "rules", "wolf": "rules"})
    assert brains["sheep"] is brains["wolf"]


def _profile(root, name, **changes):
    """Write a rules profile: the default one with ``changes`` applied."""
    params = asdict(replace(make_brain("rules").params, **changes))
    (root / "rules").mkdir(exist_ok=True)
    OmegaConf.save(OmegaConf.create(params), root / "rules" / f"{name}.yaml")


def test_species_with_different_profiles_get_different_brains(tmp_path):
    _profile(tmp_path, "default")
    _profile(tmp_path, "calm", flee_distance=1)
    brains = make_brains({"sheep": ("rules", "calm"), "wolf": "rules"}, tmp_path)
    assert brains["sheep"] is not brains["wolf"]


def test_non_default_profile_changes_the_distribution(tmp_path):
    _profile(tmp_path, "default")
    _profile(tmp_path, "calm", flee_distance=1)  # the wolf 2 cells away no longer scares
    qs = _qs()
    calm = make_brain("rules", "calm", tmp_path)
    check_brain_contract(calm, qs)
    base = make_brain("rules", "default", tmp_path).decide_batch(qs)
    assert calm.decide_batch(qs)[0].probs != base[0].probs
    assert brain_record(calm)["params_hash"] != brain_record(make_brain("rules"))["params_hash"]


def test_unknown_profile_key_fails(tmp_path):
    _profile(tmp_path, "typo")
    path = tmp_path / "rules" / "typo.yaml"
    path.write_text(path.read_text() + "flee_distanse: 2\n")
    with pytest.raises(Exception):  # noqa: B017 - omegaconf's error type is internal
        make_brain("rules", "typo", tmp_path)


def test_missing_profile_fails(tmp_path):
    with pytest.raises(FileNotFoundError):
        make_brain("rules", "nope", tmp_path)


@pytest.mark.parametrize("path", sorted(PROFILES.glob("*/*.yaml")), ids=lambda p: p.as_posix())
def test_every_shipped_profile_loads(path, tmp_path, monkeypatch):
    # Adapter weights are gitignored, so CI has none: a stand-in file lets the profile load.
    # Adapter and GGUF weights are gitignored too.
    cfg = OmegaConf.load(path)
    parts = [cfg[role] for role in ("model", "rest")] if path.parent.name == "mixed" else []
    inner = [PROFILES / p.brain / f"{p.profile}.yaml" for p in parts]
    used = [cfg, *(OmegaConf.load(f) for f in inner if f.is_file())]  # random has no file
    for stand_in in [c.get(key) for c in used for key in ("adapter", "gguf")]:
        if stand_in:
            (tmp_path / stand_in).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / stand_in).write_bytes(b"weights")
            monkeypatch.setattr(decider, "REPO_ROOT", tmp_path)
    brain = make_brain(path.parent.name, path.stem, PROFILES)
    # Live backends (network, local GPU): their contracts run on fakes in their own tests.
    names = {brain.name, *(p.brain for p in parts)}
    if not names & {"jev", "decider"}:
        check_brain_contract(brain, _qs(), names)


class _NoParamsBrain:
    """Stands in for a brain with no numbers, like PR #23's uniform baseline."""

    name = "noparams"
    model_version = "noparams-0"

    def decide_batch(self, questions):
        return []


def test_brain_without_params_needs_no_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry._BRAINS, "noparams", (_NoParamsBrain, None))
    brain = make_brain("noparams", profiles_dir="does-not-exist")
    record = brain_record(brain)
    assert record["params"] == {} and record["profile"] == "default"
    with pytest.raises(ValueError, match="no params"):
        make_brain("noparams", profile="calm")


def test_sheep_with_a_wolf_here_favours_every_move_and_wolf_with_prey_here_stays():
    rng = np.random.default_rng(0)
    sheep = encode(
        1,
        Perception("sheep", 5, False, (Sighting("wolf", 0, HERE),)),
        actions_for("sheep", 1),
        "",
        rng,
    )
    wolf = encode(
        2,
        Perception("wolf", 20, None, (Sighting("sheep", 0, HERE),)),
        actions_for("wolf", 1),
        "",
        rng,
    )
    s, w = make_brain("rules").decide_batch([sheep, wolf])
    top = max(s.probs)
    assert {o for o, p in zip(sheep.options, s.probs, strict=True) if p == top} == {
        f"move {d} 1 cell" for d in ("north", "south", "east", "west")
    }
    assert wolf.options[int(np.argmax(w.probs))] == "stay in place"


def test_hungry_sheep_on_grass_without_an_eat_option_heads_for_more_grass():
    p = Perception("sheep", 5, 2, (Sighting("grass", 1, "west"),), grass_max=3)
    q = encode(1, p, actions_for("sheep", 1, eat_option=False), "", np.random.default_rng(0))
    (d,) = make_brain("rules").decide_batch([q])
    assert q.options[int(np.argmax(d.probs))] == "move west 1 cell"
