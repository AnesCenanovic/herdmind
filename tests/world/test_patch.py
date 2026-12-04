"""Patch version and personal overrides: a run must say which numbers it used."""

from __future__ import annotations

import json
import shutil

import pytest

from herdmind.world.experiment import run_experiment
from herdmind.world.patch import (
    CONFIGS_DIR,
    LOCK_FILE,
    PATCH_FILE,
    apply_overrides,
    bump,
    chosen_overrides,
    current_patch,
    load_overrides,
    merge_overrides,
    next_version,
    read_lock,
    variant_name,
    world_diff,
    world_numbers,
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


def test_committed_worlds_match_the_lock() -> None:
    """A world number, or a spec.py default a world relies on, changed without a patch."""
    if not LOCK_FILE.is_file():
        pytest.skip("no lock yet: the first scripts/patch.py bump writes it")
    changes = world_diff(read_lock(), world_numbers())
    assert not changes, "ship as a patch (scripts/patch.py bump, balance session): " + "; ".join(
        changes
    )


@pytest.mark.parametrize(
    ("level", "expected"), [("major", "2.0.0"), ("minor", "1.3.0"), ("patch", "1.2.4")]
)
def test_next_version_resets_lower_parts(level: str, expected: str) -> None:
    assert next_version("1.2.3", level) == expected


def test_next_version_rejects_a_malformed_version() -> None:
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        next_version("1.0", "minor")


def test_world_diff_names_each_change() -> None:
    old = {"micro": {"grid": {"width": 20, "height": 20}}, "gone": {}}
    new = {"micro": {"grid": {"width": 25, "height": 20}}, "fresh": {}}
    assert world_diff(old, new) == [
        "fresh: new world",
        "gone: retired",
        "micro: grid.width 20 → 25",
    ]


def test_bump_writes_version_lock_and_a_filled_in_note(tmp_path) -> None:
    configs = tmp_path / "configs"
    configs.mkdir()
    shutil.copy(CONFIGS_DIR / "micro.yaml", configs / "micro.yaml")
    files = {
        "configs_dir": configs,
        "patch_path": tmp_path / "patch.yaml",
        "lock_path": tmp_path / "worlds.lock.yaml",
        "notes_path": tmp_path / "notes.md",
    }
    files["patch_path"].write_text('version: "1.0.0"\ndate: "2026-11-29"\nsummary: old\n')
    files["notes_path"].write_text("# Notes, no separator\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no '---' line"):
        bump("patch", "2026-12-01", [], **files)
    assert not files["lock_path"].exists()  # a failed bump writes nothing
    assert current_patch(files["patch_path"]).version == "1.0.0"
    files["notes_path"].write_text("# Notes\n\n---\n\n## 1.0.0 — 2026-11-29\n", encoding="utf-8")

    assert bump("patch", "2026-12-01", [], **files) == "1.0.1"  # the first bump locks
    with pytest.raises(ValueError, match="nothing to patch"):
        bump("minor", "2026-12-01", [], **files)
    world = configs / "micro.yaml"
    world.write_text(world.read_text().replace("width: 25", "width: 30"))
    assert bump("minor", "2026-12-02", ["BAL-003"], **files) == "1.1.0"

    patch = current_patch(files["patch_path"])
    assert (patch.version, patch.date, patch.summary) == ("1.1.0", "2026-12-02", "")
    assert read_lock(files["lock_path"]) == world_numbers(configs)
    notes = files["notes_path"].read_text(encoding="utf-8")
    assert notes.index("## 1.1.0") < notes.index("## 1.0.1") < notes.index("## 1.0.0")
    assert "  - micro: grid.width 25 → 30\n" in notes and "- Open: BAL-003" in notes
