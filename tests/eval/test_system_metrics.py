"""System metrics against hand-computed examples."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from herdmind.eval.system_metrics import (
    brain_cost,
    latency_percentile,
    run_system_metrics,
    system_metrics,
    system_table,
)


def _d(brain: str, latency_s: float, cached: bool = False) -> dict:
    return {"brain": brain, "latency_s": latency_s, "cached": cached}


def test_latency_percentile_interpolates_linearly() -> None:
    lat = [0.1, 0.2, 0.3, 0.4, 1.0]
    assert latency_percentile(lat, 50) == pytest.approx(0.3)
    # rank 0.95 * 4 = 3.8: 0.4 + 0.8 * (1.0 - 0.4)
    assert latency_percentile(lat, 95) == pytest.approx(0.88)
    assert math.isnan(latency_percentile([], 50))


def test_brain_cost_sums_profiles_and_is_nan_when_not_counted() -> None:
    usage = {"jev/default": {"cost_usd": 0.5}, "jev/calm": {"cost_usd": 0.25}, "x/default": {}}
    assert brain_cost(usage, "jev") == 0.75
    assert math.isnan(brain_cost(usage, "rules"))
    assert math.isnan(brain_cost(usage, "x"))


def test_system_metrics_per_brain() -> None:
    decisions = [
        _d("jev", 1.0), _d("jev", 0.0, cached=True), _d("jev", 3.0), _d("jev", 4.0),
        _d("rules", 0.0), _d("rules", 0.0),
    ]  # fmt: skip
    usage = {"jev/default": {"decisions": 4, "cost_usd": 0.02}}

    m = system_metrics(decisions, duration_s=3.0, usage=usage)

    assert m["decisions"] == 6 and m["decisions_per_s"] == 2.0
    assert m["jev:decisions"] == 4
    # the cache hit is left out: percentiles of [1, 3, 4]
    assert m["jev:latency_p50_s"] == pytest.approx(3.0)
    assert m["jev:latency_p95_s"] == pytest.approx(3.9)  # rank 1.9: 3 + 0.9 * (4 - 3)
    assert m["jev:cache_hit_rate"] == 0.25
    assert m["jev:usd_per_1k"] == pytest.approx(5.0)  # 0.02 / 4 * 1000, cached included
    assert m["rules:latency_p95_s"] == 0.0 and m["rules:cache_hit_rate"] == 0.0
    assert math.isnan(m["rules:usd_per_1k"])


def _run(tmp_path: Path, name: str, duration_s: float, latencies: list[float]) -> Path:
    run_dir = tmp_path / name
    run_dir.mkdir()
    meta = {"run": name, "status": "complete", "duration_s": duration_s, "usage": {}}
    (run_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    lines = "".join(json.dumps(_d("rules", x)) + "\n" for x in latencies)
    (run_dir / "decisions.jsonl").write_text(lines, encoding="utf-8")
    return run_dir


def test_run_folder_and_table_over_seeds(tmp_path: Path) -> None:
    a = _run(tmp_path, "s0", 2.0, [0.1, 0.3])
    b = _run(tmp_path, "s1", 1.0, [0.2, 0.2])

    assert run_system_metrics(a)["rules:latency_p50_s"] == pytest.approx(0.2)
    table = system_table([a, b])

    assert "| decisions_per_s | 1.5 ± 0.707 | 2 |" in table  # mean of 1 and 2
    assert "| rules:usd_per_1k | nan ± nan | 0 |" in table


def test_all_cached_has_no_latency_and_zero_duration_no_throughput() -> None:
    m = system_metrics([_d("jev", 0.0, cached=True)], duration_s=0.0, usage={})

    assert math.isnan(m["jev:latency_p50_s"]) and m["jev:cache_hit_rate"] == 1.0
    assert math.isnan(m["decisions_per_s"])
