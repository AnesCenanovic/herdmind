"""The balance queue: every balance problem noticed, and what became of it.

``docs/balance/queue.yaml`` is a strict list, not prose: each issue moves through
``noticed → investigating → proposed`` and ends ``fixed`` (in a patch) or ``discarded``
(with the reason). ``check_queue`` holds the rules and a test runs it on the real
file, so the queue cannot drift into free text. Run tables stay in ``docs/run-log.md``;
an issue points at them. ``docs/balance-log.md`` is the archive from before the queue.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from herdmind.common.config import load_config
from herdmind.world.patch import CONFIGS_DIR

DOCS_DIR = CONFIGS_DIR.parent / "docs"
QUEUE_FILE = DOCS_DIR / "balance" / "queue.yaml"
RETIRED_DIR = DOCS_DIR / "balance" / "retired"  # worlds no longer run, kept to read
RUN_LOG_FILE = DOCS_DIR / "run-log.md"
STATUSES = ("noticed", "investigating", "proposed", "fixed", "discarded")
CLOSED = ("fixed", "discarded")
NEEDS_EVIDENCE = ("proposed", "fixed")  # a change is proposed or adopted only on runs
_ID = re.compile(r"BAL-\d{3}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class Issue:
    """One balance problem. Fields beyond these are an error, not a note."""

    id: str  # BAL-NNN, in order of opening, never reused
    title: str  # the symptom, one line
    worlds: list[str]  # current or retired world names
    status: str  # one of STATUSES
    opened: str  # YYYY-MM-DD
    closed: str = ""  # YYYY-MM-DD, set exactly when the status is fixed or discarded
    patch: str = ""  # the patch version that fixed it; set exactly when fixed
    evidence: list[str] = field(default_factory=list)  # text found in docs/run-log.md
    decision: str = ""  # what was adopted, or why it was dropped; needed once closed


@dataclass(frozen=True)
class Queue:
    """The file's shape: ``issues:`` followed by the list."""

    issues: list[Issue] = field(default_factory=list)


def load_queue(path: str | Path = QUEUE_FILE) -> list[Issue]:
    """The queue's issues, oldest first. Unknown fields and wrong types fail on load."""
    return load_config(path, Queue).issues


def open_ids(issues: Iterable[Issue]) -> list[str]:
    """Ids of the issues not yet fixed or discarded."""
    return [i.id for i in issues if i.status not in CLOSED]


def check_queue(issues: Sequence[Issue], worlds: Iterable[str], run_log: str) -> list[str]:
    """Every rule the queue breaks, one line each; empty when the queue is valid.

    Args:
        issues: The queue, oldest first.
        worlds: Names an issue may name: the current and the retired worlds.
        run_log: The text of ``docs/run-log.md``; evidence must appear in it verbatim.

    Returns:
        Problems such as ``BAL-004: fixed needs patch``.
    """
    known = set(worlds)
    problems = []
    ids = [i.id for i in issues]
    if ids != sorted(set(ids)):
        problems.append(f"ids must be unique and in order: {ids}")
    for i in issues:
        say = problems.append
        if not _ID.fullmatch(i.id):
            say(f"{i.id}: id must be BAL-NNN")
        if not i.title.strip() or "\n" in i.title.strip():
            say(f"{i.id}: title must be one line")
        if i.status not in STATUSES:
            say(f"{i.id}: status {i.status!r} is not one of {STATUSES}")
        if not i.worlds or not set(i.worlds) <= known:
            say(f"{i.id}: worlds {i.worlds} must be current or retired worlds")
        if not _DATE.fullmatch(i.opened):
            say(f"{i.id}: opened must be YYYY-MM-DD")
        closed = i.status in CLOSED
        if closed != bool(i.closed) or (i.closed and not _DATE.fullmatch(i.closed)):
            say(f"{i.id}: closed (YYYY-MM-DD) is set exactly when fixed or discarded")
        elif i.closed and i.closed < i.opened:
            say(f"{i.id}: closed before it was opened")
        if (i.status == "fixed") != bool(i.patch):
            say(f"{i.id}: patch is set exactly when fixed")
        if closed and not i.decision.strip():
            say(f"{i.id}: {i.status} needs a decision")
        if not all(e.strip() for e in i.evidence):
            say(f"{i.id}: evidence entries must not be blank")
        if i.status in NEEDS_EVIDENCE and not i.evidence:
            say(f"{i.id}: {i.status} needs evidence from docs/run-log.md")
        problems += [
            f"{i.id}: evidence {e!r} is not in the run log" for e in i.evidence if e not in run_log
        ]
    return problems
