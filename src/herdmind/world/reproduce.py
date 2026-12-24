"""Rerun a recorded run from its folder and check that it comes out the same.

A run is meant to be reproducible from what its folder holds: ``config.yaml`` is the
world as it ran (overrides included), ``meta.json`` the seeds, brains and patch. This
reruns it into a scratch folder and compares what the two runs wrote, line by line, so
"seeded" is checked rather than assumed.

The rerun is free and changes nothing: brains are built ``offline`` (Jev answers only
from its cache, the Decider is refused), it lands outside ``runs/``, and it is not a run
of its own, so it is not logged in ``docs/run-log.md``. Only runs on the current patch
are rerun: old patches are read in ``docs/patch-notes.md``, never rerun. Clef is future
work: it has no recorded runs, and no offline mode that would keep a rerun free.

Two fields are left out of the comparison because they are not part of the outcome:
``latency_s`` (timing) and ``cached`` (whether Jev's answer came from disk).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from herdmind.brains.registry import OfflineRefusedError, brain_record, make_brains
from herdmind.common.config import load_config
from herdmind.common.run import COMPLETE, code_state, read_meta
from herdmind.world.experiment import run_experiment
from herdmind.world.ledger import LEDGER_FILE, TERRAIN_FILE
from herdmind.world.log import BRIEFINGS_FILE, DECISIONS_FILE, EVENTS_FILE
from herdmind.world.patch import current_patch
from herdmind.world.spec import WorldSpec

CONFIG_FILE = "config.yaml"
WORLD_FILE = "world.txt"
# Compared in this order, so the first difference reported is the earliest cause:
# the setup, then what happened, then what the brains said.
COMPARED = (WORLD_FILE, BRIEFINGS_FILE, TERRAIN_FILE, LEDGER_FILE, EVENTS_FILE, DECISIONS_FILE)
VOLATILE = ("latency_s", "cached")


@dataclass(frozen=True)
class Reproduction:
    """What rerunning one run showed.

    ``same`` is True only if the rerun ran and every compared file matched. ``skipped``
    marks a run that was not rerun at all (not complete, or on an old patch), so it is
    neither same nor different. ``reason`` says why not the same; ``note`` adds what may
    explain a difference, such as code changed since the run.
    """

    run: str
    same: bool
    reason: str = ""
    note: str = ""
    skipped: bool = False


def why_not_rerun(meta: Mapping[str, Any], current_version: str) -> str:
    """Why a run cannot be checked by rerunning it, or "" if it can."""
    if meta.get("status") != COMPLETE:
        return f"the run is {meta.get('status')}, not complete"
    version = meta.get("patch", {}).get("version")
    if version != current_version:
        return f"the run is on patch {version}, and only the current patch {current_version} runs"
    return ""


def first_difference(old: Path, new: Path) -> str:
    """Where two copies of one run file first differ, or "" if they match.

    A ``.jsonl`` file is compared record by record without the ``VOLATILE`` fields; any
    other file as text. A file missing on both sides matches (a world without rock has
    no terrain file). A line that is not JSON (a run killed mid-write) is a difference.
    """
    if not old.exists() and not new.exists():
        return ""
    if old.exists() != new.exists():
        return f"{old.name}: only in the {'recorded' if old.exists() else 'rerun'} run"
    if old.suffix != ".jsonl":
        same = old.read_text(encoding="utf-8") == new.read_text(encoding="utf-8")
        return "" if same else f"{old.name}: differs"
    with old.open(encoding="utf-8") as a, new.open(encoding="utf-8") as b:
        for n, (x, y) in enumerate(zip(a, b, strict=False), start=1):
            try:
                rx, ry = _outcome(x), _outcome(y)
            except ValueError:
                return f"{old.name}: line {n} is not valid JSON"
            if rx != ry:
                return f"{old.name}: first difference on line {n} (step {rx.get('step')})"
    lines = (_count_lines(old), _count_lines(new))
    if lines[0] != lines[1]:
        return f"{old.name}: {lines[0]} lines recorded, {lines[1]} in the rerun"
    return ""


def reproduce(run_dir: str | Path, work_dir: str | Path) -> Reproduction:
    """Rerun the run in ``run_dir`` inside ``work_dir`` and compare the two.

    Args:
        run_dir: A run folder, with ``config.yaml`` and ``meta.json``.
        work_dir: An empty scratch folder for the rerun; the caller deletes it.

    Returns:
        What the rerun showed. A run with a brain that is not rerun offline (the
        Decider) is skipped. A changed brain profile, an unreadable folder or a rerun
        that fails (an uncached Jev request, a config the world schema no longer
        reads) is reported as not the same, with the cause as the reason.
    """
    run_dir = Path(run_dir)
    try:  # every failure is reported per run, so one bad run does not stop a batch
        meta = read_meta(run_dir)
        if reason := why_not_rerun(meta, current_patch().version):
            return Reproduction(run_dir.name, False, reason, skipped=True)
        spec = load_config(run_dir / CONFIG_FILE, WorldSpec)
        # Built before the rerun: a changed profile would only show as a failed rerun
        # (Jev's cache keys hold its params) or as differences, not as what it is.
        brains = make_brains(spec.brain_choices(), offline=True)
    except OfflineRefusedError as e:
        return Reproduction(run_dir.name, False, str(e), skipped=True)
    except Exception as e:
        return Reproduction(run_dir.name, False, f"cannot read the run: {e}")
    for species, rec in meta["brains"].items():
        now = brain_record(brains[species])
        if now["params_hash"] != rec["params_hash"]:
            reason = f"the {now['brain']} profile {now['profile']!r} changed since the run"
            return Reproduction(run_dir.name, False, reason)
    try:
        rerun_dir = run_experiment(spec, work_dir, offline=True)
    except Exception as e:
        return Reproduction(run_dir.name, False, f"the rerun failed: {e}", _code_note(meta))
    for name in COMPARED:
        if diff := first_difference(run_dir / name, rerun_dir / name):
            return Reproduction(run_dir.name, False, diff, _code_note(meta))
    return Reproduction(run_dir.name, True)


def run_dirs(path: str | Path) -> list[Path]:
    """The run folders at ``path``: the folder itself if it is a run, else its runs."""
    path = Path(path)
    if (path / "meta.json").is_file():
        return [path]
    return sorted(p.parent for p in path.glob("*/meta.json"))


def _outcome(line: str) -> dict[str, Any]:
    record = json.loads(line)
    for key in VOLATILE:
        record.pop(key, None)
    return record


def _count_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as f:
        return sum(1 for _ in f)


def _code_note(meta: Mapping[str, Any]) -> str:
    """What to suspect first when a rerun differs: the code it ran on."""
    now, dirty = code_state()
    then = meta.get("commit", "unknown")
    notes = []
    if then != now:
        notes.append(f"the code changed since the run (commit {then[:7]}, now {now[:7]})")
    if meta.get("dirty"):
        notes.append("the run had uncommitted changes")
    if dirty:
        notes.append("this checkout has uncommitted changes")
    return "; ".join(notes)
