"""Pure unit tests for Day 7 sampling, no running backend required."""

import pytest

from scripts.benchmark_day7 import percentile, summarize_samples


def test_percentile_interpolated():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([1, 2, 3, 4, 5], 95) == pytest.approx(4.8)


def test_stats_summary_not_truncated():
    output = summarize_samples([2.0, 4.0, 6.0, 8.0])
    assert output["requests"] == 4
    assert output["mean_ms"] == 5.0
    assert output["p50_ms"] == 5.0
    assert output["p95_ms"] == 7.7


def test_percentile_rejects_empty_and_out_of_range():
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile([5], 101)
