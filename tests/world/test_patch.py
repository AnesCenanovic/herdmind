"""Patch version and personal overrides: a run must say which numbers it used."""

from __future__ import annotations

import json

import pytest

from herdmind.world.experiment import run_experiment
from herdmind.world.patch import (
    PATCH_FILE,
    apply_overrides,
    chosen_overrides,
    current_patch,
    load_overrides,
    merge_overrides,
    variant_name,
)
from herdmind.world.spec import WorldSpec


def test_committed_patch_loads() -> None:
    patch = current_patch()
    assert patch.version and patch.date and all(b.startswith("BAL-") for b in patch.open)


def test_overrides_are_per_world_and_missing_file_is_empty(tmp_path) -> None:
    f = tmp_path / "overrides.yaml"
    assert load_overrides("micro", f) == {}
    f.write_text("micro:\n  species:\n    wolf:\n      speed: 2\n")
    assert load_overrides("micro", f) == {"species": {"wolf": {"speed": 2}}}
    assert load_overrides("pack-hunters", f) == {}


def test_apply_overrides_merges_deep_and_validates() -> None:
    spec = apply_overrides(WorldSpec(), {"species": {"wolf": {"speed": 2}}})
    assert spec.species.wolf.speed == 2 and spec.species.wolf.count == 8  # rest kept
    with pytest.raises(Exception):  # noqa: B017 - omegaconf's error type is internal
        apply_overrides(WorldSpec(), {"species": {"wolf": {"sped": 2}}})
    with pytest.raises(ValueError, match="seed"):
        apply_overrides(WorldSpec(), {"seed": 3})


def test_later_override_layer_wins() -> None:
    local = {"species": {"wolf": {"speed": 2, "vision": 6}}}
    variant = {"species": {"wolf": {"speed": 3}}}
    assert merge_overrides(local, variant) == {"species": {"wolf": {"speed": 3, "vision": 6}}}
    assert merge_overrides({}, {}) == {}


def test_run_records_patch_and_overrides(tmp_path) -> None:
    version = current_patch(PATCH_FILE).version
    plain = run_experiment(WorldSpec(steps=1), tmp_path)
    assert json.loads((plain / "meta.json").read_text())["patch"] == {
        "version": version,
        "overrides": {},
    }
    tweak = {"species": {"wolf": {"speed": 2}}}
    tweaked = run_experiment(WorldSpec(steps=1), tmp_path, overrides=tweak, variant="speed")
    assert json.loads((tweaked / "meta.json").read_text())["patch"]["overrides"] == tweak
    assert "speed: 2" in (tweaked / "config.yaml").read_text()


def test_runs_use_the_patch_unless_overrides_are_asked_for(tmp_path) -> None:
    f = tmp_path / "overrides.yaml"
    f.write_text("micro:\n  species:\n    wolf:\n      speed: 2\n      vision: 6\n")
    variant = {"species": {"wolf": {"speed": 3}}}
    assert chosen_overrides("micro", path=f) == {}  # file exists, but nobody asked
    assert chosen_overrides("micro", use_local=True, path=f) == {
        "species": {"wolf": {"speed": 2, "vision": 6}}
    }
    assert chosen_overrides("micro", variant=variant, path=f) == variant
    assert chosen_overrides("micro", use_local=True, variant=variant, path=f) == {
        "species": {"wolf": {"speed": 3, "vision": 6}}  # variant wins over local
    }


def test_variant_name_marks_exactly_the_runs_with_overrides() -> None:
    tweak = {"grid": {"width": 30}}
    assert variant_name(None, None, {}) == ""
    assert variant_name(None, None, tweak) == "local"
    assert variant_name(None, "configs/local/variants/flat.yaml", tweak) == "flat"
    assert variant_name("wide", "flat.yaml", tweak) == "wide"
    with pytest.raises(ValueError, match="no overrides"):
        variant_name("wide", None, {})
    with pytest.raises(ValueError, match="run name part"):
        variant_name(None, "my_fix.yaml", tweak)
