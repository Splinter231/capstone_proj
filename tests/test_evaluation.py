"""Tests of the evaluation: thresholds, metrics and no leakage between projects."""

import numpy as np
import pytest

from defect_detection.metrics import METRIC_NAMES
from defect_detection.model import best_threshold
from poc.evaluate import measure, merge_copies


def record(project, code_hash, defective, bug="1"):
    return {"project": project, "bug_id": bug, "code_hash": code_hash, "defective": defective,
            **dict.fromkeys(METRIC_NAMES, "1")}


def test_best_threshold_maximises_f1():
    labels = np.array([0, 0, 1, 1])
    assert best_threshold(labels, np.array([0.1, 0.4, 0.35, 0.8])) == 0.35


def test_best_threshold_does_not_split_equal_scores():
    labels = np.array([1, 0, 0, 1])
    assert best_threshold(labels, np.array([5.0, 5.0, 1.0, 9.0])) in (5.0, 9.0)


def test_measure():
    result = measure(np.array([1, 1, 0, 0]), np.array([True, False, True, False]), [{"1"}, {"2"}, set(), set()])
    assert result == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "bugs_found": 0.5, "false_positives": 1}


def test_measure_without_reports_is_zero():
    assert measure(np.array([1, 0]), np.array([False, False]), [{"1"}, set()])["f1"] == 0


def test_copies_are_merged_and_stay_defective():
    merged = merge_copies([record("A", "x", "0"), record("A", "x", "1", "7"), record("B", "x", "0")])
    assert len(merged["A"]) == 1
    assert merged["A"]["x"]["y"] == 1 and merged["A"]["x"]["bugs"] == {"7"}
    assert merged["B"]["x"]["y"] == 0


def test_test_methods_seen_in_training_are_removed(monkeypatch):
    import poc.evaluate as evaluate

    rng = np.random.default_rng(1)

    def method(y):
        return {"x": list(rng.integers(1, 9, len(METRIC_NAMES)).astype(float)), "y": y, "bugs": {"1"} if y else set()}

    projects = {p: {f"{p}{i}": method(int(i % 3 == 0)) for i in range(12)} for p in "ABCD"}
    projects["A"]["B1"] = projects["B"]["B1"]  # the same code in two projects
    monkeypatch.setattr(evaluate, "SEEDS", range(1))
    rows = evaluate.evaluate_project("A", projects)
    assert {r["methods"] for r in rows} == {12}  # 13 methods, one of them is a copy
    assert [r["approach"] for r in rows] == ["all methods", "method size", "random forest"]


def test_forest_gives_the_same_scores_for_the_same_seed():
    from defect_detection.model import new_forest

    rng = np.random.default_rng(2)
    x, y = rng.random((60, 4)), np.arange(60) % 2
    first, second = (new_forest(3).fit(x, y).predict_proba(x) for _ in range(2))
    assert first == pytest.approx(second, abs=0)
