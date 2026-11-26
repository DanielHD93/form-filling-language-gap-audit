import numpy as np
import pytest

from formaudit import stats


def test_bootstrap_fixed_seed_is_reproducible():
    a = stats.bootstrap_indices(36, 2000, 12345)
    b = stats.bootstrap_indices(36, 2000, 12345)
    assert a.shape == (2000, 36)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, stats.bootstrap_indices(36, 2000, 12346))
    assert a.min() >= 0 and a.max() <= 35


def test_resampled_rates_ratio_of_sums_and_pairing():
    correct = np.array([[10, 12, 6], [5, 12, 3]])     # two languages, three households
    total = np.array([[12, 12, 12], [12, 12, 12]])
    idx = np.array([[0, 1, 2], [0, 0, 0], [2, 2, 1]])
    rates = stats.resampled_rates(correct, total, idx)
    assert rates.shape == (2, 3)
    assert rates[0, 0] == pytest.approx(28 / 36)
    assert rates[0, 1] == pytest.approx(30 / 36)
    assert rates[1, 2] == pytest.approx(18 / 36)      # same replicate rows for both languages (paired)


def test_percentile_interval_and_bonferroni():
    lo, hi = stats.percentile_interval(np.arange(1001), 0.95)
    assert lo == pytest.approx(25) and hi == pytest.approx(975)
    assert stats.bonferroni_level(0.05, 8) == pytest.approx(0.99375)


@pytest.mark.parametrize("lo, hi, verdict", [
    (-3.0, 4.9, "met"),       # interval entirely below delta
    (5.1, 9.0, "missed"),     # entirely above
    (2.0, 7.0, "open"),       # contains delta
    (5.0, 9.0, "open"),       # touching counts as open
    (1.0, 5.0, "open"),
])
def test_verdict(lo, hi, verdict):
    assert stats.verdict(lo, hi, 5.0) == verdict


def test_one_sided_p_values():
    samples = np.array([1.0, 2.0, 3.0, 6.0])
    assert stats.p_gap_below(samples, 5.0) == pytest.approx(2 / 5)   # (1 + #(>= 5)) / (n + 1)
    assert stats.p_gap_above(samples, 5.0) == pytest.approx(4 / 5)


def test_holm():
    assert stats.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert stats.holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])
