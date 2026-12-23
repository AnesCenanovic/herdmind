"""The temperature fit against hand-computed odds."""

from __future__ import annotations

import pytest

from herdmind.distill.calibrate import calibration_row, fit_temperature, with_temperature

TEACHER = [[0.7, 0.2, 0.1], [0.1, 0.6, 0.3], [0.55, 0.45]]  # the last row offers two options


def test_with_temperature_by_hand() -> None:
    # T = 0.5 squares the odds: 0.64 : 0.04, over 0.68. The padded option stays at zero.
    out = with_temperature([[0.8, 0.2], [0.5, 0.25, 0.25]], 0.5)
    assert out[0] == pytest.approx([16 / 17, 1 / 17, 0.0])
    assert out[1] == pytest.approx([4 / 6, 1 / 6, 1 / 6])


def test_fit_recovers_the_temperature_that_flattened_the_teacher() -> None:
    # Flattening by 1.25 is undone by 1 / 1.25 = 0.8.
    student = [
        list(row[: len(t)]) for row, t in zip(with_temperature(TEACHER, 1.25), TEACHER, strict=True)
    ]
    t = fit_temperature(TEACHER, student)
    assert t == pytest.approx(0.8)
    assert calibration_row(TEACHER, with_temperature(student, t))["KL"] == pytest.approx(
        0, abs=1e-9
    )


def test_fit_refuses_the_edge_of_the_search_range() -> None:
    # A student five times too flat needs T = 0.2, outside the grid.
    with pytest.raises(ValueError, match="edge"):
        fit_temperature(TEACHER, with_temperature(TEACHER, 5.0))
