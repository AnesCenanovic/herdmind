"""The run library reads populations from events and never leaves runs/."""

from __future__ import annotations

from pathlib import Path

import pytest

from herdmind.app import library


@pytest.mark.parametrize("bad", ["..", "a/b", "a\\b", "", ".hidden", "a..b", "x y"])
def test_safe_part_refuses_paths(bad: str) -> None:
    with pytest.raises(ValueError):
        library.safe_part(bad)


def test_safe_part_takes_run_names() -> None:
    assert library.safe_part("islands~g32-pack05_jev+rules@x_500st_s0")


def test_library_lists_batches_and_counts_the_rest(runs_dir: Path) -> None:
    lib = library.library(runs_dir)
    assert lib["skipped"] == 1
    [b] = lib["batches"]
    assert (b["purpose"], b["slug"], b["why"]) == ("try", "smoke", "two seeds")
    assert b["worlds"] == ("a",) and b["seeds"] == (0, 1) and b["complete"] == 2


def test_series_and_stats_from_events(runs_dir: Path) -> None:
    [batch] = library.library(runs_dir)["batches"]
    detail = library.batch_detail(runs_dir, batch["name"])
    s0 = detail["runs"][0]
    # hand-counted from the events in conftest: 2 sheep +1 born at step 1, 2 eaten at step 2
    assert s0["series"]["sheep"] == (2, 3, 1)
    assert s0["series"]["wolf"] == (1, 1, 0)
    st = s0["stats"]
    assert (st["births"], st["eaten"], st["starved"]) == (1, 2, 1)
    assert (st["sheep_peak"], st["sheep_peak_step"], st["wolf_extinct"]) == (3, 1, 2)
    [row] = detail["table"].values()
    assert row["sheep_end"] == (1.0, 0.0) and row["seeds"] == 2  # seed 1 ends with 1 sheep too


def test_mean_std_is_sample_std() -> None:
    assert library.mean_std([1, 3]) == (2.0, pytest.approx(2**0.5))
    assert library.mean_std([5]) == (5.0, 0.0)


def test_unknown_batch_or_run_is_not_found(runs_dir: Path) -> None:
    with pytest.raises(FileNotFoundError):
        library.batch_detail(runs_dir, "old-folder")
    with pytest.raises(ValueError):
        library.run_dir_of(runs_dir, "..", "x")
