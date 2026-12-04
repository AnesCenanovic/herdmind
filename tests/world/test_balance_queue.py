"""The balance queue's rules, on hand-made issues and on the committed queue."""

from __future__ import annotations

from dataclasses import replace

import pytest

from herdmind.world.balance_queue import (
    QUEUE_FILE,
    RETIRED_DIR,
    RUN_LOG_FILE,
    Issue,
    check_queue,
    load_queue,
    open_ids,
)
from herdmind.world.patch import world_numbers

LOG = "## 2026-11-29 batch 20261129-balance-x\n"
FIXED = Issue(
    id="BAL-001",
    title="Wolves die out",
    worlds=["micro"],
    status="fixed",
    opened="2026-11-28",
    closed="2026-11-29",
    patch="1.0.0",
    evidence=["20261129-balance-x"],
    decision="Bigger grid",
)
NOTICED = Issue(
    id="BAL-002", title="Sheep starve", worlds=["micro"], status="noticed", opened="2026-11-30"
)


def _check(*issues: Issue) -> list[str]:
    return check_queue(issues, ["micro"], LOG)


def test_a_valid_queue_has_no_problems_and_lists_open_ids() -> None:
    assert _check(FIXED, NOTICED) == []
    assert open_ids([FIXED, NOTICED]) == ["BAL-002"]


@pytest.mark.parametrize(
    ("issue", "problem"),
    [
        (replace(FIXED, patch=""), "patch is set exactly when fixed"),
        (replace(FIXED, decision=" "), "fixed needs a decision"),
        (replace(FIXED, closed=""), "closed (YYYY-MM-DD) is set exactly"),
        (replace(FIXED, closed="2026-11-01"), "closed before it was opened"),
        (replace(FIXED, evidence=[]), "fixed needs evidence"),
        (replace(FIXED, evidence=["20260101-balance-gone"]), "is not in the run log"),
        (replace(FIXED, evidence=[" "]), "must not be blank"),
        (replace(FIXED, status="done"), "is not one of"),
        (replace(FIXED, worlds=["atlantis"]), "must be current or retired worlds"),
        (replace(FIXED, id="BAL-1"), "id must be BAL-NNN"),
        (replace(NOTICED, patch="1.0.0"), "patch is set exactly when fixed"),
        (replace(NOTICED, closed="2026-12-01"), "closed (YYYY-MM-DD) is set exactly"),
        (replace(NOTICED, status="proposed"), "proposed needs evidence"),
    ],
)
def test_each_rule_is_enforced(issue: Issue, problem: str) -> None:
    assert any(problem in p for p in _check(issue)), _check(issue)


def test_ids_are_unique_and_in_order() -> None:
    assert any("unique and in order" in p for p in _check(NOTICED, FIXED))
    assert any("unique and in order" in p for p in _check(FIXED, FIXED))


def test_committed_queue_follows_the_rules() -> None:
    if not QUEUE_FILE.is_file():
        pytest.skip("no queue yet: the first balance session creates it")
    worlds = [*world_numbers(), *(p.stem for p in RETIRED_DIR.glob("*.yaml"))]
    run_log = RUN_LOG_FILE.read_text(encoding="utf-8")

    assert check_queue(load_queue(), worlds, run_log) == []
