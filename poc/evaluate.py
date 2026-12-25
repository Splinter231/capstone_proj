"""Leave-one-project-out evaluation of the forest and the simple baselines.

Usage:
    python poc/evaluate.py --data poc/data --output poc/results

Writes per_project.csv and summary.json. See docs/poc/PROTOCOL.md.
"""

import argparse
import csv
import gzip
import io
import json
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon
from sklearn.metrics import average_precision_score, roc_auc_score

from defect_detection.metrics import METRIC_NAMES
from defect_detection.model import best_threshold, train

SEEDS = range(5)
RESAMPLES = 10_000
LOC = METRIC_NAMES.index("loc")


def load(folder: Path) -> tuple[list[dict], list[dict]]:
    with gzip.open(folder / "methods.csv.gz") as file:
        records = list(csv.DictReader(io.TextIOWrapper(file, "utf-8")))
    with open(folder / "bugs.csv", newline="") as file:
        bugs = list(csv.DictReader(file))
    return records, bugs


def merge_copies(records: list[dict]) -> dict[str, dict[str, dict]]:
    """{project: {code hash: method}}; defective if any copy is defective."""
    projects: dict[str, dict[str, dict]] = {}
    for record in records:
        methods = projects.setdefault(record["project"], {})
        method = methods.setdefault(record["code_hash"], {
            "x": [float(record[name]) for name in METRIC_NAMES], "y": 0, "bugs": set()})
        if record["defective"] == "1":
            method["y"] = 1
            method["bugs"].add(record["bug_id"])
    return projects


def measure(y: np.ndarray, reported: np.ndarray, bugs: list[set]) -> dict[str, float]:
    true = int((reported & (y == 1)).sum())
    precision = true / reported.sum() if reported.any() else 0.0
    recall = true / y.sum()
    found = set().union(*(b for b, r in zip(bugs, reported) if r)) if reported.any() else set()
    return {
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if true else 0.0,
        "bugs_found": len(found) / len(set().union(*bugs)),
        "false_positives": int(reported.sum()) - true,
    }


def evaluate_project(name: str, projects: dict) -> list[dict]:
    """Rows of one test project: forest and baselines."""
    train_x, train_y, groups, seen = [], [], [], {}
    for project, methods in projects.items():
        if project == name:
            continue
        for code_hash, method in methods.items():
            if code_hash in seen:  # the same method in two training projects
                train_y[seen[code_hash]] = max(train_y[seen[code_hash]], method["y"])
                continue
            seen[code_hash] = len(train_y)
            train_x.append(method["x"])
            train_y.append(method["y"])
            groups.append(project)
    x, y, groups = np.array(train_x), np.array(train_y), np.array(groups)
    test = [m for h, m in projects[name].items() if h not in seen]
    test_x = np.array([m["x"] for m in test])
    test_y = np.array([m["y"] for m in test])
    bugs = [m["bugs"] for m in test]
    base = {"project": name, "methods": len(test), "defective": int(test_y.sum())}

    size = best_threshold(y, x[:, LOC])
    rows = [
        {**base, "approach": "all methods", "seed": "", "threshold": "", "average_precision": test_y.mean(),
         "roc_auc": 0.5, **measure(test_y, np.ones(len(test), bool), bugs)},
        {**base, "approach": "method size", "seed": "", "threshold": size,
         "average_precision": average_precision_score(test_y, test_x[:, LOC]),
         "roc_auc": roc_auc_score(test_y, test_x[:, LOC]), **measure(test_y, test_x[:, LOC] >= size, bugs)},
    ]
    for seed in SEEDS:
        model = train(x, y, groups, seed)
        scores = model.forest.predict_proba(test_x)[:, 1]
        rows.append({**base, "approach": "random forest", "seed": seed, "threshold": model.threshold,
                     "average_precision": average_precision_score(test_y, scores),
                     "roc_auc": roc_auc_score(test_y, scores), **measure(test_y, scores >= model.threshold, bugs)})
    return rows


NUMBERS = ["precision", "recall", "f1", "average_precision", "roc_auc", "bugs_found", "false_positives"]


def summarise(rows: list[dict]) -> dict:
    names = sorted({r["project"] for r in rows})
    means = {}  # approach -> number -> one value per project (mean over seeds)
    for approach in ("all methods", "method size", "random forest"):
        means[approach] = {n: np.array([np.mean([r[n] for r in rows if r["project"] == p and r["approach"] == approach])
                                        for p in names]) for n in NUMBERS}
    difference = means["random forest"]["f1"] - means["method size"]["f1"]
    sample = np.random.default_rng(0).integers(0, len(names), (RESAMPLES, len(names)))
    low, high = np.percentile(difference[sample].mean(axis=1), [2.5, 97.5])
    forest, size, every = (means[a]["f1"].mean() for a in ("random forest", "method size", "all methods"))
    first = {r["project"]: r for r in rows}
    return {
        "projects": len(names),
        "methods": sum(first[p]["methods"] for p in names),
        "defective": sum(first[p]["defective"] for p in names),
        "mean_over_projects": {a: {n: round(float(v.mean()), 4) for n, v in m.items()} for a, m in means.items()},
        "sd_over_projects": {a: {n: round(float(v.std(ddof=1)), 4) for n, v in m.items()} for a, m in means.items()},
        "f1_forest_minus_size": {
            "mean": round(float(difference.mean()), 4),
            "bootstrap_95": [round(float(low), 4), round(float(high), 4)],
            "wilcoxon_p": round(float(wilcoxon(difference).pvalue), 4),
            "projects_better": int((difference > 0).sum()),
        },
        "p2_met": bool(forest > size and forest > every),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, default=Path("poc/data"))
    parser.add_argument("--output", type=Path, default=Path("poc/results"))
    args = parser.parse_args()

    records, _ = load(args.data)
    projects = merge_copies(records)
    rows = []
    for name in sorted(projects):
        rows += evaluate_project(name, projects)
        print(name, "done", flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    with open(args.output / "per_project.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(float(v), 4) if isinstance(v, (float, np.floating)) else v for k, v in row.items()})
    summary = summarise(rows)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
