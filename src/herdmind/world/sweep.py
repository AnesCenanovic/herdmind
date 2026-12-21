"""Run one world over several seeds and summarise its populations as mean ± std.

A thin piece of the multi-seed runner (backlog item 19): enough for balance work,
which needs ≥5 seeds per claim. The summary counts heads and events; it is not a
calibration metric (those live in ``eval/metrics.py``).

``run_comparison`` runs the same world and seeds under several brain sets into one
batch, so random, rules, Jev and mixed setups (Jev wolves, rules sheep) are compared on
identical maps and luck seeds, with one table side by side.
"""

from __future__ import annotations

import logging
import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from herdmind.brains.registry import DEFAULT_PROFILE
from herdmind.common.config import MIN_SEEDS
from herdmind.common.run import read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import read_ledger
from herdmind.world.log import read_events
from herdmind.world.scenario import Scenario
from herdmind.world.spec import SPECIES, WorldSpec, with_brains

logger = logging.getLogger(__name__)


def run_sweep(
    spec: WorldSpec,
    seeds: Sequence[int],
    batch_dir: str | Path,
    overrides: Mapping[str, Any] | None = None,
    variant: str = "",
    scenario: Scenario | None = None,
) -> list[Path]:
    """Run ``spec`` once per seed into ``batch_dir``, with ``seed`` and ``world_seed`` both set.

    Both seeds move together so each run has a different map as well as different
    luck; a balance claim should not rest on one layout.
    """
    if len(seeds) < MIN_SEEDS:
        logger.warning("%d seeds: a lead, not a finding (want >= %d)", len(seeds), MIN_SEEDS)
    return [
        run_experiment(replace(spec, seed=s, world_seed=s), batch_dir, overrides, variant, scenario)
        for s in seeds
    ]


def run_summary(run_dir: str | Path) -> dict[str, float]:
    """Headline population numbers of one run folder, from its ledger and events."""
    boards = read_ledger(run_dir)
    events = [e for e in read_events(run_dir) if e.step > 0]  # step 0 = initial animals
    out: dict[str, float] = {}
    for sp in SPECIES:
        heads = [b.count(sp) for b in boards]
        out[f"{sp}_end"] = heads[-1]
        out[f"{sp}_min"] = min(heads)
        out[f"{sp}_peak"] = max(heads)
        out[f"{sp}_extinct"] = float(heads[-1] == 0)
        out[f"{sp}_births"] = sum(e.species == sp and e.kind == "birth" for e in events)
        # From a scenario; kept apart from births because it lifts the peak and end counts.
        out[f"{sp}_arrivals"] = sum(e.species == sp and e.kind == "arrival" for e in events)
        for cause in ("starved", "eaten", "disease"):
            out[f"{sp}_{cause}"] = sum(
                e.species == sp and e.kind == "death" and e.cause == cause for e in events
            )
    return out


def aggregate(summaries: Sequence[Mapping[str, float]]) -> dict[str, tuple[float, float]]:
    """Mean and sample std of each summary key across runs; std is NaN for one run."""
    out = {}
    for k in summaries[0]:
        values = [s[k] for s in summaries]
        std = statistics.stdev(values) if len(values) > 1 else math.nan
        out[k] = (statistics.mean(values), std)
    return out


def format_table(stats: Mapping[str, tuple[float, float]]) -> str:
    """A Markdown table of ``aggregate`` output, ready for the run or balance log."""
    rows = [f"| {k} | {m:.1f} ± {s:.1f} |" for k, (m, s) in stats.items()]
    return "\n".join(["| stat | mean ± std |", "|---|---|", *rows])


def sweep_report(run_dirs: Sequence[str | Path]) -> str:
    """What a run-log entry needs: world, patch, brains, seeds, folders and the stats table.

    Read back from the run folders' meta.json, so the report states what actually ran.
    """
    metas = [read_meta(d) for d in run_dirs]
    patch = metas[0].get("patch", {})
    brains = ", ".join(
        f"{sp}={b['model_version']}/{b['profile']}@{b['params_hash']}"
        for sp, b in metas[0]["brains"].items()
    )
    world = metas[0].get("world", "unknown")
    variant = metas[0].get("variant") or "none (current patch)"
    usage = {}
    for m in metas:
        for key, u in m.get("usage", {}).items():
            total = usage.setdefault(key, {})
            for k, v in u.items():
                total[k] = total.get(k, 0) + v
    scenario = metas[0].get("scenario")
    lines = [
        f"world: {world}  variant: {variant}  steps: {metas[0].get('steps', '?')}",
        f"patch: {patch.get('version', 'unknown')}  overrides: {patch.get('overrides') or 'none'}",
        *([f"scenario: {scenario['name']} ({scenario['about']})"] if scenario else []),
        f"brains: {brains}",
        f"seeds: {[m['seed'] for m in metas]}  dirty: {any(m['dirty'] for m in metas)}"
        + ("" if len(metas) >= MIN_SEEDS else f"  (fewer than {MIN_SEEDS} seeds: a lead only)"),
        "runs: " + ", ".join(Path(d).name for d in run_dirs),
        *(f"usage {k}: {v}" for k, v in usage.items()),
        "",
        format_table(aggregate([run_summary(d) for d in run_dirs])),
    ]
    return "\n".join(lines)


def brain_set_choices(brain_set: str) -> list[str]:
    """``with_brains`` choices for a brain set written as in run names.

    ``rules`` gives every species the same brain; ``rules+jev`` is sheep then wolf; a
    non-default profile is ``brain@profile`` (``rules@calm+jev``). Using the run-name
    notation means the set you ask for is the one you see in the folder names.

    Raises:
        ValueError: If the set names neither one brain nor one per species, or a part is empty.
    """
    parts = brain_set.split("+")
    if len(parts) == 1:
        parts = parts * len(SPECIES)
    if len(parts) != len(SPECIES) or not all(_valid_part(p) for p in parts):
        raise ValueError(
            f"expected brain[@profile] or {'+'.join(SPECIES)} brains, got {brain_set!r}"
        )
    return [f"{sp}={p.replace('@', ':')}" for sp, p in zip(SPECIES, parts, strict=True)]


def _valid_part(part: str) -> bool:
    """``brain`` or ``brain@profile``, both non-empty, one ``@`` at most."""
    brain, sep, profile = part.partition("@")
    return bool(brain) and (not sep or (bool(profile) and "@" not in profile))


def check_brain_sets(brain_sets: Sequence[str]) -> dict[str, list[str]]:
    """Each brain set's ``with_brains`` choices, refusing sets that would run the same brains.

    ``rules``, ``rules+rules`` and ``rules@default`` are spelled differently but name the
    same run folders, so they are compared by the brain and profile each species gets.
    Pure, so a script can check before it opens a batch.

    Raises:
        ValueError: If a set is malformed, or two sets give every species the same brains.
    """
    choices = {b: brain_set_choices(b) for b in brain_sets}
    seen: dict[tuple, str] = {}
    for b, c in choices.items():
        key = tuple(
            (sp, brain, profile or DEFAULT_PROFILE) for sp, brain, profile in map(_split, c)
        )
        if key in seen or len(choices) != len(brain_sets):
            raise ValueError(f"brain sets {seen.get(key, b)!r} and {b!r} run the same brains")
        seen[key] = b
    return choices


def _split(choice: str) -> tuple[str, str, str]:
    species, _, brain = choice.partition("=")
    name, _, profile = brain.partition(":")
    return species, name, profile


def run_comparison(
    spec: WorldSpec,
    brain_sets: Sequence[str],
    seeds: Sequence[int],
    batch_dir: str | Path,
    overrides: Mapping[str, Any] | None = None,
    variant: str = "",
    scenario: Scenario | None = None,
) -> dict[str, list[Path]]:
    """``run_sweep`` once per brain set, same world, seeds, overrides and scenario, into one batch.

    The scenario goes to every set, so a comparison never runs one set without the drought.

    Returns:
        Brain set -> its run folders, in the order asked.

    Raises:
        ValueError: If a set is malformed or two run the same brains (``check_brain_sets``),
            checked before any run starts.
    """
    choices = check_brain_sets(brain_sets)
    return {
        b: run_sweep(with_brains(spec, c), seeds, batch_dir, overrides, variant, scenario)
        for b, c in choices.items()
    }


def comparison_table(groups: Mapping[str, Sequence[str | Path]]) -> str:
    """Head counts of each brain set side by side, mean ± std over its seeds."""
    stats = {b: aggregate([run_summary(d) for d in runs]) for b, runs in groups.items()}
    keys = next(iter(stats.values())).keys() if stats else ()  # run_summary: same keys for all
    rows = [
        f"| {k} | " + " | ".join(f"{s[k][0]:.1f} ± {s[k][1]:.1f}" for s in stats.values()) + " |"
        for k in keys
    ]
    head = "| stat | " + " | ".join(stats) + " |"
    return "\n".join([head, "|---" * (len(stats) + 1) + "|", *rows])


def comparison_report(groups: Mapping[str, Sequence[str | Path]]) -> str:
    """The side-by-side table, then each brain set's own ``sweep_report``."""
    sections = [f"### {b}\n\n{sweep_report(runs)}" for b, runs in groups.items()]
    return "\n\n".join(["### side by side", comparison_table(groups), *sections])
