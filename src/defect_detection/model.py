"""Random forest on the method metrics (settings: docs/poc/PROTOCOL.md)."""

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold

from defect_detection.metrics import METRIC_NAMES

FOLDS = 3


def fit_forest(x: np.ndarray, y: np.ndarray, seed: int) -> RandomForestClassifier:
    forest = RandomForestClassifier(n_estimators=300, min_samples_leaf=5, class_weight="balanced_subsample",
                                    random_state=seed, n_jobs=-1).fit(x, y)
    # With several threads the trees are added up in a varying order and the
    # last digits of a score change between runs, so scoring uses one thread.
    return forest.set_params(n_jobs=1)


def best_threshold(labels: np.ndarray, scores: np.ndarray) -> float:
    """The score threshold with the highest F1 (report if score >= threshold)."""
    order = np.argsort(-scores, kind="stable")
    sorted_scores = scores[order]
    hits = np.cumsum(labels[order])
    f1 = 2 * hits / (np.arange(1, len(labels) + 1) + labels.sum())
    # a threshold can only be placed after the last item with the same score
    last = np.append(sorted_scores[1:] != sorted_scores[:-1], True)
    return float(sorted_scores[np.argmax(np.where(last, f1, -1.0))])


def out_of_fold_scores(x: np.ndarray, y: np.ndarray, groups: np.ndarray, seed: int) -> np.ndarray:
    """Scores for every training method from a forest that has not seen its project."""
    scores = np.zeros(len(y))
    for train, held_out in GroupKFold(n_splits=FOLDS).split(x, y, groups):
        scores[held_out] = fit_forest(x[train], y[train], seed).predict_proba(x[held_out])[:, 1]
    return scores


@dataclass
class TrainedModel:
    forest: RandomForestClassifier
    threshold: float

    def scores(self, metrics: list[dict]) -> list[float]:
        """One score from 0 to 1 for each method."""
        if not metrics:
            return []
        x = np.array([[m[name] for name in METRIC_NAMES] for m in metrics], dtype=float)
        return [float(s) for s in self.forest.predict_proba(x)[:, 1]]


def train(x: np.ndarray, y: np.ndarray, groups: np.ndarray, seed: int) -> TrainedModel:
    threshold = best_threshold(y, out_of_fold_scores(x, y, groups, seed))
    return TrainedModel(fit_forest(x, y, seed), threshold)
