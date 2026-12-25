"""Command line tool: list the methods of Java files with their metrics.

Usage:
    python -m defect_detection.scan PATH [--output methods.csv]

PATH is a .java file or a folder (all .java files inside are scanned).
Without --output the table is printed as CSV.
"""

import argparse
import csv
import sys
from pathlib import Path

from defect_detection.java_parser import parse_file
from defect_detection.metrics import METRIC_NAMES, method_metrics

COLUMNS = ["file", "class", "method", "kind", "start_line", "end_line", "parse_errors"] + METRIC_NAMES


def java_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*.java") if p.is_file())


def scan(path: Path) -> list[dict]:
    """One row per method of every .java file under path."""
    rows = []
    for file in java_files(path):
        parsed = parse_file(file)
        relative = file.relative_to(path) if path.is_dir() else Path(file.name)
        for method in parsed.methods:
            row = {
                "file": relative.as_posix(),
                "class": method.class_name,
                "method": method.signature,
                "kind": method.kind,
                "start_line": method.start_line,
                "end_line": method.end_line,
                "parse_errors": int(parsed.has_errors),
            }
            row.update(method_metrics(method))
            rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List Java methods with their code metrics.")
    parser.add_argument("path", type=Path, help="a .java file or a folder")
    parser.add_argument("--output", type=Path, help="CSV file to write (default: print)")
    args = parser.parse_args(argv)

    if not args.path.exists():
        print(f"Not found: {args.path}", file=sys.stderr)
        return 1

    rows = scan(args.path)
    out = open(args.output, "w", newline="", encoding="utf-8") if args.output else sys.stdout
    try:
        writer = csv.DictWriter(out, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if args.output:
            out.close()
    if args.output:
        print(f"{len(rows)} methods written to {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
