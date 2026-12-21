"""Batches started from the app: a sweep in a background thread, one at a time.

An app batch is a ``demo-<slug>`` batch: for looking, not results, like a catalogue run,
so it is not logged in ``docs/run-log.md`` (CLAUDE.md). Results still come from the
``runner`` agent. The batch records the ``sweep.py`` command that makes the same runs,
so any app batch can be redone from the command line.

A batch with changed numbers runs a saved variant, never loose overrides: its runs are
named ``<world>~<variant>`` and the command points at the variant file.
"""

from __future__ import annotations

import logging
import shlex
import threading
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from herdmind.app.worlds import VARIANTS_DIR, Setup, spec_of, variants
from herdmind.common.config import CONFIGS_DIR, DEFAULT_PROFILE, REPO_ROOT
from herdmind.common.run import COMPLETE, append_summary, batch_name, open_batch, read_meta
from herdmind.world.sweep import run_sweep, sweep_report

logger = logging.getLogger(__name__)

PURPOSE = "demo"


@dataclass(frozen=True)
class JobRequest:
    """A batch to run: a builder setup over ``seeds`` seeds (0..seeds-1, as ``sweep.py``)."""

    setup: Setup
    seeds: int
    slug: str
    why: str
    variant: str  # a saved variant holding exactly the setup's overrides; "" for none


@dataclass
class Job:
    """One batch: where it writes and how far it got (``done`` counts finished runs)."""

    id: int
    batch: str
    runs: int
    command: str
    status: str = "running"  # running | complete | failed
    error: str = ""

    def view(self, runs_dir: Path) -> dict[str, Any]:
        batch_dir = runs_dir / self.batch
        done = sum(_complete(p) for p in (batch_dir.iterdir() if batch_dir.is_dir() else ()))
        return asdict(self) | {"done": done}


def _complete(run_dir: Path) -> bool:
    try:
        return read_meta(run_dir)["status"] == COMPLETE
    except (OSError, ValueError, KeyError):  # no meta yet, or one being written
        return False


def sweep_command(req: JobRequest, configs_dir: Path = CONFIGS_DIR) -> str:
    """The ``sweep.py`` command that makes the same runs."""
    s = req.setup
    brains = [
        f"{sp}={b['brain']}" + ("" if b["profile"] == DEFAULT_PROFILE else f":{b['profile']}")
        for sp, b in s.brains.items()
    ]
    rel = (configs_dir / f"{s.base}.yaml").relative_to(REPO_ROOT).as_posix()
    args = ["uv", "run", "python", "scripts/sweep.py", rel, "--batch", f"{PURPOSE}-{req.slug}",
            "--why", req.why, "--seeds", str(req.seeds), "--steps", str(s.steps),
            "--brains", *brains]  # fmt: skip
    if req.variant:
        args += [
            "--variant",
            (VARIANTS_DIR / f"{req.variant}.yaml").relative_to(REPO_ROOT).as_posix(),
        ]
    return shlex.join(args)


def check(req: JobRequest) -> None:
    """Fail before any folder is made if the request cannot run as asked.

    Raises:
        ValueError: If the slug, seeds or why are bad, or changed numbers are not exactly
            a saved variant.
    """
    batch_name(PURPOSE, req.slug)  # raises on a bad slug
    if req.seeds < 1 or not req.why.strip():
        raise ValueError("a batch needs at least one seed and a why")
    if req.setup.overrides or req.variant:
        saved = {v["name"]: v for v in variants()}.get(req.variant)
        if saved is None or saved["overrides"] != req.setup.overrides:
            raise ValueError("save the changed numbers as a variant before running a batch")
    spec_of(req.setup)


class Jobs:
    """The app's batches: one runs at a time; the rest of the app keeps working meanwhile."""

    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir
        self.jobs: list[Job] = []
        self._lock = threading.Lock()

    def start(self, req: JobRequest) -> Job:
        """Start ``req`` in a background thread.

        Raises:
            ValueError: If the request is bad (``check``) or a batch is still running.
        """
        check(req)
        with self._lock:
            if any(j.status == "running" for j in self.jobs):
                raise ValueError("a batch is already running; wait for it to finish")
            command = sweep_command(req)
            batch = open_batch(self.runs_dir, f"{PURPOSE}-{req.slug}", req.why, command)
            job = Job(len(self.jobs) + 1, batch.name, req.seeds, command)
            self.jobs.append(job)
        threading.Thread(target=self._run, args=(job, req, batch), daemon=True).start()
        return job

    def _run(self, job: Job, req: JobRequest, batch: Path) -> None:
        try:
            # run_sweep sets seed and world_seed per run; the setup's own seeds are not used.
            spec = replace(spec_of(replace(req.setup, overrides={})), seed=0, world_seed=0)
            runs = run_sweep(spec, range(req.seeds), batch, req.setup.overrides, req.variant)
            append_summary(batch, job.command, sweep_report(runs))
            with self._lock:
                job.status = COMPLETE
        except Exception as err:  # the page shows why; the thread must not die silently
            logger.exception("batch %s failed", job.batch)
            with self._lock:
                job.status, job.error = "failed", str(err)

    def view(self) -> list[dict[str, Any]]:
        return [j.view(self.runs_dir) for j in reversed(self.jobs)]
