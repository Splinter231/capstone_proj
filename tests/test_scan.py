"""Tests of the scan command."""

import csv
from collections import Counter
from pathlib import Path

from defect_detection.scan import COLUMNS, main, scan

DATA = Path(__file__).parent / "data"


def test_scan_folder_gives_one_row_per_method():
    rows = scan(DATA)
    per_file = Counter(r["file"] for r in rows)
    assert per_file["Library.java"] == 8
    assert per_file["ModernJava.java"] == 7
    assert per_file["Broken.java"] == 3
    broken = [r for r in rows if r["file"] == "Broken.java"]
    assert all(r["parse_errors"] == 1 for r in broken)


def test_scan_writes_csv(tmp_path):
    output = tmp_path / "methods.csv"
    assert main([str(DATA / "Library.java"), "--output", str(output)]) == 0
    with open(output, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0].keys()) == COLUMNS
    assert rows[2]["method"] == "countByPrefix(String)"
    assert rows[2]["cyclomatic_complexity"] == "5"


def test_missing_path():
    assert main(["no/such/folder"]) == 1
