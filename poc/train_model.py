"""Train the model of the web application on all projects of the dataset.

Usage:
    python -m poc.train_model --data poc/data --output models/forest.joblib
"""

import argparse
from pathlib import Path

import joblib
import numpy as np

from defect_detection.model import train
from poc.evaluate import load, merge_copies

SEED = 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, default=Path("poc/data"))
    parser.add_argument("--output", type=Path, default=Path("models/forest.joblib"))
    args = parser.parse_args()

    projects = merge_copies(load(args.data)[0])
    methods: dict[str, list] = {}  # code hash -> [features, label, project]
    for project, found in projects.items():
        for code_hash, method in found.items():
            known = methods.setdefault(code_hash, [method["x"], 0, project])
            known[1] = max(known[1], method["y"])
    x, y, groups = (np.array(column) for column in zip(*methods.values()))
    model = train(x, y, groups, SEED)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.output, compress=3)
    print(f"{len(y)} methods, {y.sum()} defective, threshold {model.threshold:.3f} -> {args.output}")


if __name__ == "__main__":
    main()
