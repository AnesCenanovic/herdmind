"""Build brains from config names, so nothing outside ``brains/`` imports one.

A brain is its logic in code plus a *profile*: the numbers that shape its policy,
in ``configs/brains/<brain>/<profile>.yaml``, loaded into that brain's own frozen
params dataclass (unknown keys fail). Brains share the slot and interface, not the
knobs: ``rules`` holds weights and distances; ``jev`` its pinned model id, request
timeout, retries and cache dir; ``decider`` its pinned weights, device and batch size;
``mixed`` two other brains and the share of animals on the first.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path

from herdmind.brains.base import Brain
from herdmind.brains.decider import DeciderBrain, DeciderParams
from herdmind.brains.jev import JevBrain, JevParams
from herdmind.brains.mixed import MixedBrain, MixedParams
from herdmind.brains.rules import RulesBrain, RulesParams
from herdmind.brains.uniform import RandomBrain
from herdmind.common.config import CONFIGS_DIR, DEFAULT_PROFILE, load_config

PROFILES_DIR = CONFIGS_DIR / "brains"
HASH_CHARS = 8  # enough to tell profiles apart in a run record

# name -> (brain class, its params schema).
# A brain with no numbers (e.g. a uniform baseline) registers ``(cls, None)``: it is built
# as ``cls()``, needs no profile YAML, and records ``params: {}``.
_BRAINS: dict[str, tuple[type, type | None]] = {
    "decider": (DeciderBrain, DeciderParams),
    "jev": (JevBrain, JevParams),
    "mixed": (MixedBrain, MixedParams),
    "random": (RandomBrain, None),
    "rules": (RulesBrain, RulesParams),
}


def make_brain(
    name: str, profile: str = DEFAULT_PROFILE, profiles_dir: str | Path = PROFILES_DIR
) -> Brain:
    """Build the brain registered as ``name`` with the params in its ``profile`` YAML.

    Raises:
        ValueError: If no brain is registered as ``name``, or a brain without params
            is asked for a profile other than the default.
        FileNotFoundError: If the profile YAML does not exist.
    """
    return _builder(profiles_dir)(name, profile)


def _builder(profiles_dir: str | Path) -> Callable[[str, str], Brain]:
    """``build(name, profile)`` that makes each brain once and then returns the same one.

    A brain used directly and inside a ``mixed`` one must be one instance: Jev's spend cap
    counts per instance, and a second Decider would load its weights twice.
    """
    built: dict[tuple[str, str], Brain] = {}

    def build(name: str, profile: str) -> Brain:
        if (name, profile) not in built:
            built[name, profile] = _make(name, profile, Path(profiles_dir), build)
        return built[name, profile]

    return build


def _make(name: str, profile: str, profiles_dir: Path, build: Callable[[str, str], Brain]) -> Brain:
    if name not in _BRAINS:
        raise ValueError(f"unknown brain {name!r}; known: {sorted(_BRAINS)}")
    cls, schema = _BRAINS[name]
    if schema is None:
        if profile != DEFAULT_PROFILE:
            raise ValueError(f"brain {name!r} has no params, so no profile {profile!r}")
        return cls()
    path = profiles_dir / name / f"{profile}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"no profile {profile!r} for brain {name!r} at {path}")
    params = load_config(path, schema)
    if isinstance(params, MixedParams):
        parts = (params.model, params.rest)
        if any(p.brain == name for p in parts):
            raise ValueError(f"{path}: a {name!r} brain cannot contain another one")
        return cls(params, profile, *(build(p.brain, p.profile) for p in parts))
    return cls(params, profile)


def make_brains(
    by_species: Mapping[str, str | tuple[str, str]], profiles_dir: str | Path = PROFILES_DIR
) -> dict[str, Brain]:
    """Map species to brains, given ``brain`` or ``(brain, profile)`` per species.

    Species naming the same brain and profile share one instance, so it is called
    once per step (once more if a ``mixed`` brain also contains it).
    """
    keys = {
        s: (v, DEFAULT_PROFILE) if isinstance(v, str) else tuple(v) for s, v in by_species.items()
    }
    build = _builder(profiles_dir)
    return {species: build(*k) for species, k in keys.items()}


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
    A ``mixed`` brain counts nothing itself: the brains inside it do.
    """
    out = {}
    for b in [b for top in brains.values() for b in (top, *_parts(top).values())]:
        usage = getattr(b, "usage", None)
        if usage is not None:
            out[f"{b.name}/{getattr(b, 'profile', DEFAULT_PROFILE)}"] = dict(usage)
    return out


def _parts(brain: Brain) -> dict[str, Brain]:
    """The brains inside a ``mixed`` one, by role; none for any other brain."""
    return getattr(brain, "parts", {})


def brain_record(brain: Brain) -> dict[str, object]:
    """What a run's meta.json keeps about ``brain`` so the run can be reproduced."""
    # Not on the Brain protocol: every registered brain exposes model_version (and, with
    # params, a profile).
    # Param-less brains (registered with schema None) have no params or profile attribute.
    raw = getattr(brain, "params", None)
    params = asdict(raw) if raw is not None else {}
    parts = {role: brain_record(p) for role, p in _parts(brain).items()}
    # The hash covers the inner brains' numbers too: a mixed profile only names them.
    hashed = {**params, "parts": parts} if parts else params
    canonical = json.dumps(hashed, sort_keys=True, separators=(",", ":"))
    return {
        "brain": brain.name,
        "model_version": brain.model_version,  # type: ignore[attr-defined]  # pinned: fail if absent
        "profile": getattr(brain, "profile", DEFAULT_PROFILE),
        "params": params,
        "params_hash": hashlib.sha256(canonical.encode()).hexdigest()[:HASH_CHARS],
        **({"parts": parts} if parts else {}),
    }
