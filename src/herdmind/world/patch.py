"""The balance patch: which version of the world numbers a run used, and any local overrides.

The world YAMLs in ``configs/`` *are* the current patch, and only the current patch runs.
``configs/balance/patch.yaml`` names it (version, date) so a run can say which numbers
it ran on without copying them. ``configs/balance/worlds.lock.yaml`` holds every world
as it resolves, defaults from ``world/spec.py`` included, so a changed number, even a
changed code default, fails a test until it ships as a patch (``bump``).
``docs/patch-notes.md`` is the archive of what the numbers were and why they changed.

Personal overrides live in the gitignored ``configs/local/overrides.yaml``, keyed by
world name, and apply only when asked for (``--local``): a run uses the current patch
unless something else is stated. A run records both in ``meta.json`` so a run made
with overrides is never mistaken for a current-patch run.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from omegaconf import OmegaConf

from herdmind.common.config import load_config
from herdmind.common.run import check_name_part
from herdmind.world.spec import WorldSpec

logger = logging.getLogger(__name__)

# From this file, not the cwd, like the brain profiles.
CONFIGS_DIR = Path(__file__).parents[3] / "configs"
PATCH_FILE = CONFIGS_DIR / "balance" / "patch.yaml"
LOCK_FILE = CONFIGS_DIR / "balance" / "worlds.lock.yaml"
NOTES_FILE = CONFIGS_DIR.parent / "docs" / "patch-notes.md"
OVERRIDES_FILE = CONFIGS_DIR / "local" / "overrides.yaml"
# Run identity, not world numbers: a sweep sets these, an override must not.
RUN_KEYS = frozenset({"name", "description", "steps", "seed", "world_seed"})
LEVELS = ("major", "minor", "patch")  # docs/patch-notes.md says which change needs which
PATCH_HEADER = (
    "# The current balance patch, written by scripts/patch.py bump; do not edit by hand.\n"
    "# The numbers are the world YAMLs (configs/*.yaml); history is docs/patch-notes.md.\n"
)
LOCK_HEADER = (
    "# Every current world as it resolves, defaults included; written by scripts/patch.py bump.\n"
    "# A test fails when a world no longer matches this file: ship the change as a patch.\n"
)
NOTES_SPLIT = "\n---\n"  # the patch-notes header ends here; entries follow, newest first
_VERSION = re.compile(r"\d+\.\d+\.\d+")


@dataclass(frozen=True)
class Patch:
    """The patch manifest. History lives in ``docs/patch-notes.md``."""

    version: str
    date: str
    # shortcut: read only from manifests written before bump existed; the next bump drops them
    summary: str = ""
    open: list[str] = field(default_factory=list)


def current_patch(path: str | Path = PATCH_FILE) -> Patch:
    """Load the committed patch manifest."""
    return load_config(path, Patch)


def world_numbers(configs_dir: str | Path = CONFIGS_DIR) -> dict[str, dict[str, Any]]:
    """Every world in ``configs_dir`` as it resolves, defaults included, keyed by world name.

    Raises:
        ValueError: If a world's ``name`` is not its file name, which the catalogue, the
            queue and the retired worlds all go by.
    """
    out = {}
    for path in sorted(Path(configs_dir).glob("*.yaml")):
        spec = load_config(path, WorldSpec)
        if spec.name != path.stem:
            raise ValueError(f"{path.name}: name {spec.name!r} must be the file name")
        out[spec.name] = OmegaConf.to_container(OmegaConf.structured(spec))
    return out


def read_lock(path: str | Path = LOCK_FILE) -> dict[str, dict[str, Any]]:
    """The world numbers of the current patch; empty before the first lock."""
    path = Path(path)
    return OmegaConf.to_container(OmegaConf.load(path)) if path.is_file() else {}  # type: ignore[return-value]


def _flat(tree: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    out = {}
    for k, v in tree.items():
        key = f"{prefix}{k}"
        out |= _flat(v, f"{key}.") if isinstance(v, Mapping) else {key: v}
    return out


def world_diff(old: Mapping[str, Mapping], new: Mapping[str, Mapping]) -> list[str]:
    """One line per change, e.g. ``micro: grid.width 20 → 25``, ``pack-share: retired``."""
    lines = []
    for world in sorted(old.keys() | new.keys()):
        if world not in new:
            lines.append(f"{world}: retired")
        elif world not in old:
            lines.append(f"{world}: new world")
        else:
            a, b = _flat(old[world]), _flat(new[world])
            lines += [
                f"{world}: {k} {a.get(k)} → {b.get(k)}"
                for k in sorted(a.keys() | b.keys())
                if a.get(k) != b.get(k)
            ]
    return lines


def next_version(version: str, level: str) -> str:
    """``version`` bumped at ``level`` (``major``, ``minor`` or ``patch``), lower parts reset.

    Raises:
        ValueError: If ``level`` is not one of ``LEVELS``.
    """
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}, got {level!r}")
    if not _VERSION.fullmatch(version):
        raise ValueError(f"version must be MAJOR.MINOR.PATCH, got {version!r}")
    parts = [int(p) for p in version.split(".")]
    i = LEVELS.index(level)
    return ".".join(str(p) for p in [*parts[:i], parts[i] + 1, *[0] * (2 - i)])


def bump(
    level: str,
    today: str,
    open_ids: Sequence[str],
    configs_dir: str | Path = CONFIGS_DIR,
    patch_path: str | Path = PATCH_FILE,
    lock_path: str | Path = LOCK_FILE,
    notes_path: str | Path = NOTES_FILE,
) -> str:
    """Ship the world numbers as they are now as a new patch; return its version.

    Writes the new version to ``patch.yaml``, the numbers to the lock file, and a
    patch-notes entry with every change already listed; the summary and evidence are
    left as TODO for the author.

    Args:
        level: ``major``, ``minor`` or ``patch``.
        today: The patch date, ``YYYY-MM-DD``.
        open_ids: Queue entries still open after this patch.
        configs_dir: Where the world YAMLs are.
        patch_path: The patch manifest.
        lock_path: The world-numbers lock.
        notes_path: ``docs/patch-notes.md``.

    Raises:
        ValueError: If no world number changed since the lock, or ``level`` is unknown.
    """
    numbers = world_numbers(configs_dir)
    changes = world_diff(read_lock(lock_path), numbers)
    if not changes:
        raise ValueError("the worlds match the lock: there is nothing to patch")
    version = next_version(current_patch(patch_path).version, level)
    # Check everything before writing anything, so a failed bump leaves no half-patch.
    notes = Path(notes_path).read_text(encoding="utf-8")
    head, sep, rest = notes.partition(NOTES_SPLIT)
    if not sep:
        raise ValueError(f"{notes_path} has no '---' line after its header")
    entry = "\n".join(
        [
            f"## {version} — {today}",
            "",
            "- Summary: TODO one line",
            "- Changes:",
            *(f"  - {c}" for c in changes),
            "- Evidence: TODO the queue entries (BAL-NNN) and run-log batches behind each change",
            f"- Open: {', '.join(open_ids) or 'none'}",
            "",
        ]
    )
    manifest = OmegaConf.to_yaml({"version": version, "date": today})
    Path(patch_path).write_text(PATCH_HEADER + manifest, encoding="utf-8")
    Path(lock_path).write_text(LOCK_HEADER + OmegaConf.to_yaml(numbers), encoding="utf-8")
    Path(notes_path).write_text(f"{head}{sep}\n{entry}{rest}", encoding="utf-8")
    return version


def load_overrides(world: str, path: str | Path = OVERRIDES_FILE) -> dict[str, Any]:
    """The personal overrides for ``world``; empty if there is no local file or entry.

    Raises:
        ValueError: If the file is not a mapping of world name to mapping.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    data = OmegaConf.to_container(OmegaConf.load(path))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must map world names to overrides")
    entry = data.get(world) or {}
    if not isinstance(entry, dict):
        raise ValueError(f"{path}: overrides for {world!r} must be a mapping")
    return entry


def apply_overrides(spec: WorldSpec, overrides: Mapping[str, Any]) -> WorldSpec:
    """Merge ``overrides`` over ``spec``; unknown keys and bad values fail like the YAML would.

    Raises:
        ValueError: If ``overrides`` touches a run-identity key (name, steps, seeds).
    """
    if not overrides:
        return spec
    bad = RUN_KEYS & set(overrides)
    if bad:
        raise ValueError(f"overrides change world numbers, not {sorted(bad)}")
    logger.warning("%s: overrides active, not a current-patch run: %s", spec.name, dict(overrides))
    merged = OmegaConf.merge(OmegaConf.structured(spec), dict(overrides))
    return OmegaConf.to_object(merged)  # type: ignore[return-value]


def merge_overrides(*layers: Mapping[str, Any]) -> dict[str, Any]:
    """Deep-merge override layers, later ones winning (e.g. personal, then a sweep variant)."""
    merged = OmegaConf.merge(*({} if not layer else dict(layer) for layer in layers))
    return OmegaConf.to_container(merged)  # type: ignore[return-value]


def chosen_overrides(
    world: str,
    use_local: bool = False,
    variant: Mapping[str, Any] | None = None,
    path: str | Path = OVERRIDES_FILE,
) -> dict[str, Any]:
    """The overrides a run applies: none unless the caller asks, so runs default to the patch.

    Args:
        world: World name, the key in the overrides file.
        use_local: Merge the personal ``configs/local/overrides.yaml`` entry (``--local``).
        variant: An explicitly named overrides mapping (``--variant``), merged last.
        path: The personal overrides file.
    """
    local = load_overrides(world, path) if use_local else {}
    if not use_local and load_overrides(world, path):
        logger.info("%s: ignoring %s (pass --local to use it)", world, path)
    return merge_overrides(local, variant or {})


def variant_name(label: str | None, variant_file: str | Path | None, overrides: Mapping) -> str:
    """The variant a run is named by, checked before any folder is written.

    ``--label``, else the variant file's stem, else ``local`` for personal overrides
    alone; empty exactly when there are no overrides, so ``~variant`` in a run name
    always means "not the current patch".

    Raises:
        ValueError: If a label is given without overrides, or the name cannot be part
            of a run name (e.g. a variant file ``my_fix.yaml``: pass ``--label my-fix``).
    """
    if not overrides:
        if label:
            raise ValueError("--label names a variant, but there are no overrides to name")
        return ""
    name = label or (Path(variant_file).stem if variant_file else "local")
    return check_name_part(name)


def patch_record(overrides: Mapping[str, Any], path: str | Path = PATCH_FILE) -> dict[str, Any]:
    """What a run's meta.json keeps about the patch: its version and the overrides applied."""
    return {"version": current_patch(path).version, "overrides": dict(overrides)}
