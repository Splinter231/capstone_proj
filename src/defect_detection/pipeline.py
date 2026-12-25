"""The analysis: Java files -> methods -> metrics -> scores -> findings."""

from dataclasses import dataclass, field

from defect_detection.java_parser import parse_source
from defect_detection.labelling import has_body
from defect_detection.metrics import method_metrics
from defect_detection.model import TrainedModel


@dataclass
class Finding:
    """One analysed method (FR-04, FR-06)."""

    file: str
    class_name: str
    method: str
    start_line: int
    end_line: int
    score: float
    reported: bool  # the score is at or above the threshold of the model
    metrics: dict[str, int]


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)  # highest score first (FR-08)
    files: int = 0
    lines: int = 0
    files_with_errors: list[str] = field(default_factory=list)  # FR-02


def analyse(files: dict[str, bytes], model: TrainedModel) -> Report:
    report = Report(files=len(files))
    methods, metrics = [], []
    for path, source in sorted(files.items()):
        report.lines += source.count(b"\n") + 1
        try:
            parsed = parse_source(source, path=path)
        except RecursionError:  # extremely deep nesting
            report.files_with_errors.append(path)
            continue
        if parsed.has_errors:
            report.files_with_errors.append(path)
        for method in parsed.methods:
            if has_body(method):
                methods.append((path, method))
                metrics.append(method_metrics(method))
    for (path, method), values, score in zip(methods, metrics, model.scores(metrics)):
        report.findings.append(Finding(path, method.class_name, method.signature, method.start_line,
                                       method.end_line, score, score >= model.threshold, values))
    report.findings.sort(key=lambda f: (-f.score, f.file, f.start_line))
    return report
