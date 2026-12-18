"""PySpark contract tests work without installing the large optional Spark dependency."""

import pytest

from scripts.spark_batch_metrics import build_metrics, check_api_parity


def test_micro_average_counts():
    m = build_metrics(2, 9, 3, 1)
    assert m["precision"] == pytest.approx(0.75)
    assert m["recall"] == pytest.approx(0.9)
    assert m["f1"] == pytest.approx(0.818181818)
    assert m["scenes"] == 2


def test_undefined_ratio_convention():
    m = build_metrics(1, 0, 0, 0)
    assert (m["precision"], m["recall"], m["f1"]) == (0.0, 0.0, 0.0)


def test_api_parity_exact_counts_and_float_ratios():
    one = build_metrics(1, 3, 1, 1)
    summary = {"overall": one, "by_condition": [{"condition": "rain", **one}]}
    api = {"overall": dict(one), "by_condition": [{"condition": "rain", **one}]}
    check_api_parity(summary, api)
    api["by_condition"][0]["recall"] = 0.1
    with pytest.raises(ValueError, match="rain.recall"):
        check_api_parity(summary, api)


def test_api_parity_condition_mismatch():
    expected = build_metrics(1, 1, 0, 0)
    summary = {"overall": expected, "by_condition": [{"condition": "night", **expected}]}
    api = {"overall": expected, "by_condition": [{"condition": "rain", **expected}]}
    with pytest.raises(ValueError, match="Condition mismatch"):
        check_api_parity(summary, api)
