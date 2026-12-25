"""Exploratory diagnosis, written after criterion P2 was not met.

Question: is the forest worse than the method size because it overfits, or
because the 15 metrics hold little more than the size? Several models are
ranked on the same leave-one-project-out splits with average precision and
ROC AUC, which need no threshold. The numbers explain the result; they are
not used to choose a final model, because they come from the test projects.

Usage:
    python -m poc.diagnose --data poc/data --output poc/results/diagnosis.csv
"""

import argparse
import csv
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from poc.evaluate import LOC, load, merge_copies

SEED = 0


def forest(leaf: int) -> RandomForestClassifier:
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=leaf, class_weight="balanced_subsample",
                                  random_state=SEED, n_jobs=-1)


def logistic():
    return make_pipeline(FunctionTransformer(np.log1p), StandardScaler(),
                         LogisticRegression(class_weight="balanced", max_iter=1000))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, default=Path("poc/data"))
    parser.add_argument("--output", type=Path, default=Path("poc/results/diagnosis.csv"))
    args = parser.parse_args()
    projects = merge_copies(load(args.data)[0])
    not_size = [i for i in range(len(next(iter(projects["Csv"].values()))["x"])) if i != LOC]
    everything = list(range(len(not_size) + 1))
    models = {f"forest, min_samples_leaf={leaf}": (lambda leaf=leaf: forest(leaf), everything)
              for leaf in (5, 20, 50, 100, 200)}
    models["forest without loc, min_samples_leaf=100"] = (lambda: forest(100), not_size)
    models["logistic regression"] = (logistic, everything)

    results: dict[str, list[tuple[float, float]]] = {}
    for name, methods in projects.items():
        known = {}
        for project, found in projects.items():
            if project != name:
                for code_hash, m in found.items():
                    old = known.setdefault(code_hash, [m["x"], 0])
                    old[1] = max(old[1], m["y"])
        x, y = (np.array(column) for column in zip(*known.values()))
        test = [m for h, m in methods.items() if h not in known]
        test_x, test_y = np.array([m["x"] for m in test]), np.array([m["y"] for m in test])
        scores = {"method size": test_x[:, LOC]}
        for label, (create, columns) in models.items():
            scores[label] = create().fit(x[:, columns], y).predict_proba(test_x[:, columns])[:, 1].round(12)
        for label, s in scores.items():
            results.setdefault(label, []).append((average_precision_score(test_y, s), roc_auc_score(test_y, s)))
        print(name, "done", flush=True)

    size = np.array(results["method size"])
    with open(args.output, "w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["model", "mean_average_precision", "mean_roc_auc", "projects_with_higher_ap_than_size"])
        for label, values in results.items():
            v = np.array(values)
            writer.writerow([label, *v.mean(axis=0).round(4), int((v[:, 0] > size[:, 0]).sum())])
    print(args.output.read_text())


if __name__ == "__main__":
    main()
