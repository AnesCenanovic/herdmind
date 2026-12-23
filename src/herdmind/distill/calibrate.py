"""Fit a student's temperature to its teacher's full odds, from odds saved at temperature 1.

The teacher's distribution is the target, not its top pick: against the top pick the fit only
stops when the student is surer than the teacher (``docs/research/lora-pilot.md``).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from herdmind.eval.metrics import (
    agreement,
    brier_score,
    expected_calibration_error,
    kl_divergence,
    negative_log_likelihood,
)

Odds = Sequence[Sequence[float]]

# Finer than the fit's own uncertainty; the top end leaves room for hard labels (T is about 3).
T_GRID = np.round(np.arange(0.5, 5.0, 0.005), 3)


def _pad(probs: Odds) -> NDArray[np.float64]:
    """Rows with fewer options (rock beside the animal) get zeros: the metrics want a matrix."""
    width = max(len(p) for p in probs)
    return np.array([[*p, *[0.0] * (width - len(p))] for p in probs], dtype=float)


def with_temperature(probs: Odds, temperature: float) -> NDArray[np.float64]:
    """Odds saved at temperature 1 as ``softmax(logits / temperature)`` would give them."""
    p = _pad(probs) ** (1.0 / temperature)
    return p / p.sum(axis=1, keepdims=True)


def fit_temperature(teacher: Odds, student: Odds) -> float:
    """The temperature with the lowest mean KL(teacher || student).

    Args:
        teacher: The teacher's distribution per decision.
        student: The student's odds at temperature 1, on rows it was not trained on.

    Returns:
        The best value on ``T_GRID``.

    Raises:
        ValueError: If the best value is an end of the grid, so the minimum lies outside it.
    """
    target = _pad(teacher)
    best = int(np.argmin([kl_divergence(target, with_temperature(student, t)) for t in T_GRID]))
    if best in (0, len(T_GRID) - 1):
        raise ValueError(f"best temperature is at the edge of the search range: {T_GRID[best]}")
    return float(T_GRID[best])


def calibration_row(teacher: Odds, student: Odds) -> dict[str, float]:
    """Every calibration measure for one student; Brier, NLL and ECE use the teacher's top pick."""
    p, q = _pad(teacher), _pad(student)
    top = p.argmax(axis=1)
    return {
        "agreement": agreement(p, q),
        "KL": kl_divergence(p, q),
        "Brier": brier_score(q, top),
        "NLL": negative_log_likelihood(q, top),
        "ECE": expected_calibration_error(q, top),
        "mean top": float(q.max(axis=1).mean()),
    }
