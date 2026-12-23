"""Build brains from config names, so nothing outside ``brains/`` imports one.

A brain is its logic in code plus a *profile*: the numbers that shape its policy,
in ``configs/brains/<brain>/<profile>.yaml``, loaded into that brain's own frozen
params dataclass (unknown keys fail). Brains share the slot and interface, not the
knobs: ``rules`` holds weights and distances; ``jev`` its pinned model id, request
timeout, retries and cache dir; ``decider`` its pinned weights, device and batch size.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

from herdmind.brains.base import Brain
from herdmind.brains.clef import ClefBrain
from herdmind.brains.decider import DeciderBrain, DeciderParams
from herdmind.brains.jev import JevBrain, JevParams, offline_backend
from herdmind.brains.rules import RulesBrain, RulesParams
from herdmind.brains.uniform import RandomBrain
from herdmind.common.config import CONFIGS_DIR, DEFAULT_PROFILE, load_config

PROFILES_DIR = CONFIGS_DIR / "brains"


class OfflineRefusedError(ValueError):
    """The brain cannot promise a free, identical rerun, so it is not built offline."""


HASH_CHARS = 8  # enough to tell profiles apart in a run record

# name -> (brain class, its params schema).
# A brain with no numbers (e.g. a uniform baseline) registers ``(cls, None)``: it is built
# as ``cls()``, needs no profile YAML, and records ``params: {}``.
_BRAINS: dict[str, tuple[type, type | None]] = {
    "clef": (ClefBrain, JevParams),  # same client and knobs as jev
    "decider": (DeciderBrain, DeciderParams),
    "jev": (JevBrain, JevParams),
    "random": (RandomBrain, None),
    "rules": (RulesBrain, RulesParams),
}


def make_brain(
    name: str,
    profile: str = DEFAULT_PROFILE,
    profiles_dir: str | Path = PROFILES_DIR,
    offline: bool = False,
) -> Brain:
    """Build the brain registered as ``name`` with the params in its ``profile`` YAML.

    ``offline`` is for checking that a recorded run reproduces: it must cost nothing and
    give the same numbers. ``jev`` then answers from its cache only and fails on a miss;
    ``decider`` is refused, because its numbers depend on the device and its weights may
    need a download.

    Raises:
        ValueError: If no brain is registered as ``name``, a brain without params
            is asked for a profile other than the default.
        OfflineRefusedError: If ``offline`` and ``name`` cannot run offline.
        FileNotFoundError: If the profile YAML does not exist.
    """
    if name not in _BRAINS:
        raise ValueError(f"unknown brain {name!r}; known: {sorted(_BRAINS)}")
    cls, schema = _BRAINS[name]
    if schema is None:
        if profile != DEFAULT_PROFILE:
            raise ValueError(f"brain {name!r} has no params, so no profile {profile!r}")
        return cls()
    path = Path(profiles_dir) / name / f"{profile}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"no profile {profile!r} for brain {name!r} at {path}")
    params = load_config(path, schema)
    if offline and cls is DeciderBrain:
        raise OfflineRefusedError(
            "the decider brain is not rerun offline: its numbers depend on the device"
        )
    if offline and cls is JevBrain:
        return JevBrain(params, profile, backend=offline_backend(params))
    return cls(params, profile)


def make_brains(
    by_species: Mapping[str, str | tuple[str, str]],
    profiles_dir: str | Path = PROFILES_DIR,
    offline: bool = False,
) -> dict[str, Brain]:
    """Map species to brains, given ``brain`` or ``(brain, profile)`` per species.

    Species naming the same brain and profile share one instance, so it is called
    once per step. ``offline`` is passed to every ``make_brain``.
    """
    keys = {
        s: (v, DEFAULT_PROFILE) if isinstance(v, str) else tuple(v) for s, v in by_species.items()
    }
    built = {
        k: make_brain(*k, profiles_dir=profiles_dir, offline=offline) for k in set(keys.values())
    }
    return {species: built[k] for species, k in keys.items()}


def brain_profiles(profiles_dir: str | Path = PROFILES_DIR) -> dict[str, dict[str, dict]]:
    """Every registered brain and its profiles, each with its numbers as written.

    A brain without params has the one profile ``default`` with no numbers.
    """
    out: dict[str, dict[str, dict]] = {}
    for name, (_, schema) in sorted(_BRAINS.items()):
        if schema is None:
            out[name] = {DEFAULT_PROFILE: {}}
            continue
        paths = sorted((Path(profiles_dir) / name).glob("*.yaml"))
        out[name] = {p.stem: asdict(load_config(p, schema)) for p in paths}
    return out


def brain_usage(brains: Mapping[str, Brain]) -> dict[str, dict[str, object]]:
    """What the run's brains used, keyed ``<brain>/<profile>`` (a shared brain once).

    Only brains that count something (requests, cost) report it; the rest are left out.
    """
    out = {}
    for b in brains.values():
        usage = getattr(b, "usage", None)
        if usage is not None:
            out[f"{b.name}/{getattr(b, 'profile', DEFAULT_PROFILE)}"] = dict(usage)
    return out


def brain_record(brain: Brain) -> dict[str, object]:
    """What a run's meta.json keeps about ``brain`` so the run can be reproduced."""
    # Not on the Brain protocol: every registered brain exposes model_version (and, with
    # params, a profile).
    # Param-less brains (registered with schema None) have no params or profile attribute.
    raw = getattr(brain, "params", None)
    params = asdict(raw) if raw is not None else {}
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return {
        "brain": brain.name,
        "model_version": brain.model_version,  # type: ignore[attr-defined]  # pinned: fail if absent
        "profile": getattr(brain, "profile", DEFAULT_PROFILE),
        "params": params,
        "params_hash": hashlib.sha256(canonical.encode()).hexdigest()[:HASH_CHARS],
    }
