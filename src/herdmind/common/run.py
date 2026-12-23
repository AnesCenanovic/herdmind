"""Run folders and batches: every run records what is needed to read and reproduce it.

The layout is ``runs/<yyyymmdd>-<purpose>-<slug>/<run name>/``; ``docs/runs.md`` is the
convention and this module is the one place that builds the names.
"""

from __future__ import annotations

import json
import platform
import re
import shlex
import subprocess
import sys
from collections.abc import Mapping, Sequence
from contextlib import suppress
from datetime import UTC, date, datetime
from importlib import metadata
from pathlib import Path

from omegaconf import OmegaConf

from herdmind.common.config import DEFAULT_PROFILE, REPO_ROOT  # git runs in REPO_ROOT, not the cwd

PACKAGES = ("herdmind", "numpy", "mesa", "omegaconf", "pyarrow", "requests")
# The train extra: recorded when installed, since training speed depends on them.
OPTIONAL_PACKAGES = ("torch", "peft", "decider-ai")

PURPOSES = ("try", "demo", "balance", "eval", "distill")  # docs/runs.md says what each is for
BATCH_FILE = "batch.json"
SUMMARY_FILE = "summary.md"
META_FILE = "meta.json"
RUNNING, COMPLETE, FAILED = "running", "complete", "failed"
_KEBAB = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9.@-]*")  # no "_" (field separator), no "~" or "/"


def _versions() -> dict[str, str]:
    out = {p: metadata.version(p) for p in PACKAGES}
    for p in OPTIONAL_PACKAGES:
        with suppress(metadata.PackageNotFoundError):
            out[p] = metadata.version(p)
    return out


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=REPO_ROOT
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _git_dirty() -> bool:
    """True if the tree has uncommitted changes, so the commit hash alone is not the code."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
            cwd=REPO_ROOT,
        )
        return bool(out.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return True


def code_state() -> tuple[str, bool]:
    """The commit this checkout is on and whether it has uncommitted changes.

    What meta.json records as ``commit`` and ``dirty``, so a later rerun can tell
    whether it runs the same code.
    """
    return _git_commit(), _git_dirty()


def batch_name(purpose: str, slug: str, day: date | None = None) -> str:
    """``<yyyymmdd>-<purpose>-<slug>``: the date first, so batches sort by time.

    Raises:
        ValueError: If ``purpose`` is not one of ``PURPOSES`` or ``slug`` is not kebab-case.
    """
    if purpose not in PURPOSES:
        raise ValueError(f"batch purpose must be one of {PURPOSES}, got {purpose!r}")
    if not _KEBAB.fullmatch(slug):
        raise ValueError(f"batch slug must be kebab-case (a-z, 0-9, -), got {slug!r}")
    return f"{(day or datetime.now(UTC).date()):%Y%m%d}-{purpose}-{slug}"


def cli_command(argv: Sequence[str] | None = None) -> str:
    """The command that started this process, quoted so it can be pasted to rerun it."""
    return shlex.join(["uv", "run", "python", *(sys.argv if argv is None else argv)])


def open_batch(runs_dir: str | Path, batch: str, why: str, command: str) -> Path:
    """Create ``runs_dir/<yyyymmdd>-<purpose>-<slug>/`` or reopen today's, and log this call.

    ``batch`` is ``<purpose>-<slug>`` as typed on the command line. Every call that
    adds runs appends its command and reason to ``batch.json``, so the folder says
    why it exists and how to remake it. The run list is the folder itself, not a copy.

    Raises:
        ValueError: If ``batch`` is not ``<purpose>-<slug>`` or ``why`` is empty.
    """
    purpose, _, slug = batch.partition("-")
    if not why.strip():
        raise ValueError("say why the batch exists (--why)")
    batch_dir = Path(runs_dir) / batch_name(purpose, slug)
    batch_dir.mkdir(parents=True, exist_ok=True)
    path = batch_dir / BATCH_FILE
    record = (
        json.loads(path.read_text(encoding="utf-8"))
        if path.is_file()
        else {"batch": batch_dir.name, "purpose": purpose, "created_utc": _now(), "calls": []}
    )
    record["calls"].append({"utc": _now(), "command": command, "why": why})
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return batch_dir


def append_summary(batch_dir: str | Path, heading: str, text: str) -> Path:
    """Add one section (e.g. a sweep's mean ± std table) to the batch's ``summary.md``."""
    path = Path(batch_dir) / SUMMARY_FILE
    with path.open("a", encoding="utf-8") as f:
        f.write(f"## {heading}\n\n{text}\n\n")
    return path


def check_name_part(part: str) -> str:
    """Return ``part`` if it can be one field of a run name, so callers fail before writing.

    Raises:
        ValueError: If it is empty or holds ``_`` (the field separator), ``~`` or a path
            separator.
    """
    if not _PART.fullmatch(part):
        raise ValueError(f"run name part {part!r} must match {_PART.pattern} (no '_' or '~')")
    return part


def run_name(
    world: str,
    brains: Mapping[str, tuple[str, str]],
    steps: int,
    seed: int,
    world_seed: int,
    variant: str = "",
) -> str:
    """``<world>[~<variant>]_<brains>_<steps>st_s<seed>[w<world_seed>]``.

    ``brains`` maps species (sheep first) to ``(brain, profile)``; a non-default profile
    shows as ``brain@profile``, and a brain shared by all species is named once
    (``rules``), otherwise sheep then wolf (``rules+jev``). ``_`` separates fields, so
    no part may contain one.

    Raises:
        ValueError: If a part contains ``_`` or a path separator.
    """
    tokens = [b if p == DEFAULT_PROFILE else f"{b}@{p}" for b, p in brains.values()]
    for part in [world, *tokens, *([variant] if variant else [])]:
        check_name_part(part)
    head = f"{world}~{variant}" if variant else world
    brain = tokens[0] if len(set(tokens)) == 1 else "+".join(tokens)
    seeds = f"s{seed}" if world_seed == seed else f"s{seed}w{world_seed}"
    return f"{head}_{brain}_{steps}st_{seeds}"


def start_run(cfg: object, batch_dir: str | Path, name: str, meta: Mapping[str, object]) -> Path:
    """Create ``batch_dir/name/`` with ``config.yaml`` and ``meta.json`` (status ``running``).

    ``meta`` holds what the caller knows (world, variant, seeds, brain records, patch);
    this adds the batch, start time, commit and package versions. An existing folder
    of the same name is an error, so a run never lands on top of another.
    """
    run_dir = Path(batch_dir) / name
    run_dir.mkdir(parents=True)
    OmegaConf.save(OmegaConf.structured(cfg), run_dir / "config.yaml")
    record = {
        "run": name,
        "batch": Path(batch_dir).name,
        **meta,
        "status": RUNNING,
        "started_utc": _now(),
        "commit": _git_commit(),
        "dirty": _git_dirty(),
        "python": platform.python_version(),
        "versions": _versions(),
    }
    _write_meta(run_dir, record)
    return run_dir


def finish_run(run_dir: str | Path, status: str = COMPLETE, **fields: object) -> None:
    """Close a run's ``meta.json``: its status, end time, duration and ``fields``.

    A run killed outright never gets here and keeps status ``running``; readers
    treat anything but ``complete`` as cut short.
    """
    record = read_meta(run_dir)
    finished = datetime.now(UTC)
    started = datetime.fromisoformat(record["started_utc"])
    record.update(
        status=status,
        finished_utc=finished.isoformat(timespec="seconds"),
        duration_s=round((finished - started).total_seconds(), 1),
        **fields,
    )
    _write_meta(run_dir, record)


def read_meta(run_dir: str | Path) -> dict:
    """A run's ``meta.json``. Folders from before the convention have no status: complete."""
    record = json.loads((Path(run_dir) / META_FILE).read_text(encoding="utf-8"))
    record.setdefault("status", COMPLETE)
    return record


def _write_meta(run_dir: Path, record: Mapping[str, object]) -> None:
    (Path(run_dir) / META_FILE).write_text(json.dumps(record, indent=2), encoding="utf-8")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
