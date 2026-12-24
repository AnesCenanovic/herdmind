"""Fit a trained student's temperature and print its calibration before and after.

``uv run python scripts/fit_temperature.py <odds.json>``

``odds.json`` comes from ``notebooks/lora_train.ipynb``: teacher and student odds on ``fit``
(rows left out of training) and ``test`` (held-out seed 4). The last line is the teacher
scored against itself: Brier and NLL are only better down to that score, and ECE against a
teacher's top pick says little (docs/research/lora-pilot.md).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from herdmind.distill.calibrate import calibration_row, fit_temperature, with_temperature


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("odds", type=Path, help="odds.json from the training notebook")
    odds = json.loads(p.parse_args().odds.read_text(encoding="utf-8"))
    t = fit_temperature(odds["fit"]["teacher"], odds["fit"]["student"])
    teacher, student = odds["test"]["teacher"], odds["test"]["student"]
    rows = {
        "T = 1": calibration_row(teacher, student),
        f"T = {t}": calibration_row(teacher, with_temperature(student, t)),
        "teacher itself": calibration_row(teacher, teacher),
    }
    print(f"temperature {t}, fitted on {len(odds['fit']['teacher'])} rows; ", end="")
    print(f"test: {len(teacher)} held-out rows")
    print(f"{'':<16}" + "".join(f"{k:>11}" for k in rows["T = 1"]))
    for name, row in rows.items():
        print(f"{name:<16}" + "".join(f"{v:>11.4f}" for v in row.values()))


if __name__ == "__main__":
    main()
