# Java Defect Detection — course project

A web system that finds likely defects in Java code with static analysis and machine learning, and explains each result. This repository holds the course implementation of the diploma project of Sergey Chepurnenko (SE-2422), Astana IT University.

- Diploma repository (proposal, literature review, first requirements and architecture): https://github.com/Splinter231/java-defect-detection
- Task board: https://java-defect-detection.youtrack.cloud/issues/DIP

## Origin of the first commit

`java_parser.py`, `metrics.py`, `scan.py` and their tests were written in the diploma repository on 12–13 December 2026 (tasks DIP-22 and DIP-23) and are imported here from commit `05fb9dd`. Everything after the first commit is new.

## Setup

Python 3.10 or newer (checked with 3.13).

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
pip install -r requirements-dev.txt
python -m pytest                 # all tests, about 5 seconds
```

## Run the web application

```
python -m poc.train_model        # writes models/forest.joblib, about 10 seconds
python -m defect_detection.web   # open http://127.0.0.1:8000
```

Upload a `.java` file or a ZIP archive with a Java project. The server listens only on this computer.

## Reproduce the proof of concept

```
python -m poc.evaluate --output my_results    # about 8 minutes on 2 CPU cores
python -m poc.diagnose --output my_results/diagnosis.csv
```

`my_results/per_project.csv` and `summary.json` should be the same as in `poc/results/`. The dataset (`poc/data/`) is part of the repository and holds only metrics, names and labels, no source code. To build it again (needs `git` and `patch`, downloads about 500 MB):

```
python -m poc.build_dataset --work data/raw --output my_data
```

## Contents

| Path | Content |
| --- | --- |
| `src/defect_detection/` | Parser, metrics, labels, model, upload, analysis, web application |
| `poc/` | Dataset, evaluation, diagnosis, training, results |
| `docs/poc/` | PoC protocol (written first) and results |
| `docs/adr/` | Architecture decision records |
| `docs/architecture/` | C4 views, core scenario, data model |
| `docs/status.md` | What works now and what is missing |
| `tests/` | Automated tests; `test_at_NN_…` are acceptance tests AT-NN of the specification |
