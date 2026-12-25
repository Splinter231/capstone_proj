"""Analysis time on real projects (criterion P3): mean of three runs.

Usage:
    python poc/measure_time.py path/to/project [more projects]
"""

import sys
import time
from pathlib import Path

import joblib

from defect_detection.pipeline import analyse
from defect_detection.scan import java_files


def main() -> None:
    model = joblib.load("models/forest.joblib")
    print("project,files,lines,methods,mean_seconds,seconds_per_10000_lines")
    for name in sys.argv[1:]:
        root = Path(name)
        files = {str(p.relative_to(root)): p.read_bytes() for p in java_files(root)}
        times = []
        for _ in range(3):
            start = time.perf_counter()
            report = analyse(files, model)
            times.append(time.perf_counter() - start)
        mean = sum(times) / 3
        print(f"{name},{report.files},{report.lines},{len(report.findings)},{mean:.2f},"
              f"{mean / report.lines * 10_000:.2f}")


if __name__ == "__main__":
    main()
