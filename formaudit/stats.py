"""Paired bootstrap over sentence IDs, interval verdicts and multiple-comparison corrections."""

from __future__ import annotations

from typing import Sequence

import numpy as np

VERDICTS = ("met", "missed", "open")


def bootstrap_indices(n: int, reps: int, seed: int) -> np.ndarray:
    """Resampled positions, shape (reps, n). The same rows are applied to every language (paired)."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, n, size=(reps, n))


def resampled_rates(errors: np.ndarray, lengths: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Corpus-level rate per language and replicate.

    errors, lengths: shape (languages, n), columns aligned by sentence ID.
    idx: shape (reps, n). Returns shape (languages, reps).
    """
    errors = np.asarray(errors, dtype=np.int64)
    lengths = np.asarray(lengths, dtype=np.int64)
    return errors[:, idx].sum(axis=2) / lengths[:, idx].sum(axis=2)


def percentile_interval(samples: np.ndarray, level: float) -> tuple[float, float]:
    """Two-sided percentile interval at ``level`` (e.g. 0.95)."""
    tail = (1.0 - level) / 2.0
    lo, hi = np.quantile(np.asarray(samples, dtype=float), [tail, 1.0 - tail])
    return float(lo), float(hi)


def bonferroni_level(alpha: float, m: int) -> float:
    """Per-interval confidence level so that m intervals hold jointly with 1 - alpha."""
    return 1.0 - alpha / m


def verdict(lo: float, hi: float, delta: float) -> str:
    """met: interval entirely below delta; missed: entirely above; open: interval touches or contains delta."""
    if hi < delta:
        return "met"
    if lo > delta:
        return "missed"
    return "open"


def p_gap_below(samples: np.ndarray, delta: float) -> float:
    """One-sided bootstrap p-value for H0: gap >= delta (small p supports gap < delta)."""
    s = np.asarray(samples, dtype=float)
    return (1 + int(np.sum(s >= delta))) / (s.size + 1)


def p_gap_above(samples: np.ndarray, delta: float) -> float:
    """One-sided bootstrap p-value for H0: gap <= delta (small p supports gap > delta)."""
    s = np.asarray(samples, dtype=float)
    return (1 + int(np.sum(s <= delta))) / (s.size + 1)


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values, returned in input order."""
    p = np.asarray(pvalues, dtype=float)
    m = p.size
    adjusted = np.empty(m)
    running = 0.0
    for rank, i in enumerate(np.argsort(p, kind="stable")):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adjusted[i] = running
    return adjusted.tolist()
