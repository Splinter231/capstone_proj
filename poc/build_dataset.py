"""Build the labelled dataset of Java methods from Defects4J.

Usage:
    python -m poc.build_dataset --work data/raw --output poc/data

Downloads the Defects4J metadata and the public Git history of every
project (about 500 MB), labels the methods of the files changed by each
fix and writes methods.csv.gz, bugs.csv and provenance.json. No source
code is written to the output. See docs/poc/PROTOCOL.md.
"""

import argparse
import csv
import gzip
import io
import json
import subprocess
import tempfile
from pathlib import Path

from defect_detection.java_parser import parse_source
from defect_detection.labelling import defective_methods, has_body, parse_patch, token_hash
from defect_detection.metrics import METRIC_NAMES, method_metrics

DEFECTS4J = "https://github.com/rjust/defects4j.git"
DEFECTS4J_COMMIT = "8c16da8230843cdc918eaf4ddb449637f02b83c6"
REPOSITORIES = {
    "Cli": "apache/commons-cli",
    "Closure": "google/closure-compiler",
    "Codec": "apache/commons-codec",
    "Collections": "apache/commons-collections",
    "Compress": "apache/commons-compress",
    "Csv": "apache/commons-csv",
    "Gson": "google/gson",
    "JacksonCore": "FasterXML/jackson-core",
    "JacksonDatabind": "FasterXML/jackson-databind",
    "JacksonXml": "FasterXML/jackson-dataformat-xml",
    "Jsoup": "jhy/jsoup",
    "JxPath": "apache/commons-jxpath",
    "Lang": "apache/commons-lang",
    "Math": "apache/commons-math",
    "Mockito": "mockito/mockito",
    "Time": "JodaOrg/joda-time",
}
KEYS = ["project", "bug_id", "file", "class", "method", "start_line", "end_line", "code_hash", "defective"]


def git(*args: str, cwd: Path | None = None, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=cwd, input=data, check=True, capture_output=True).stdout


def get_defects4j(work: Path) -> Path:
    folder = work / "defects4j"
    if not folder.exists():
        folder.mkdir(parents=True)
        git("init", "-q", cwd=folder)
        git("fetch", "-q", "--depth", "1", DEFECTS4J, DEFECTS4J_COMMIT, cwd=folder)
        git("checkout", "-q", "FETCH_HEAD", cwd=folder)
    return folder


def get_repository(work: Path, project: str) -> Path:
    folder = work / "repos" / f"{project}.git"
    if not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://github.com/{REPOSITORIES[project]}.git"
        git("clone", "-q", "--bare", "--filter=blob:none", url, str(folder))
    return folder


def prefetch(repo: Path, wanted: list[tuple[str, str]]) -> None:
    """Download the needed files of all revisions in one request."""
    ids = set()
    for revision, path in wanted:
        entry = git("ls-tree", revision, "--", path, cwd=repo).decode().split()
        if entry:
            ids.add(entry[2])
    if ids:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "origin", "--no-tags",
            "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin",
            cwd=repo, data="\n".join(sorted(ids)).encode() + b"\n")


def buggy_files(repo: Path, revision: str, patch: bytes, paths: list[str]) -> dict[str, bytes]:
    """Apply the Defects4J patch to the fixed files and return the buggy files."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        for path in paths:
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git("show", f"{revision}:{path}", cwd=repo))
        subprocess.run(["patch", "-p1", "--binary", "--force", "--no-backup-if-mismatch", "-s"],
                       cwd=folder, input=patch, check=True, capture_output=True)
        return {path: (folder / path).read_bytes() for path in paths}


def label_bug(project: str, bug_id: str, repo: Path, revision: str, patch: bytes) -> list[dict]:
    changes = [c for c in parse_patch(patch.decode("utf-8", errors="replace")) if c.path.endswith(".java")]
    sources = buggy_files(repo, revision, patch, [c.path for c in changes])
    rows = []
    for change in changes:
        parsed = parse_source(sources[change.path], path=change.path)
        marked = {m.node.id for m in defective_methods(parsed, change)}
        for method in parsed.methods:
            if not has_body(method):
                continue
            row = dict(zip(KEYS, [project, bug_id, change.path, method.class_name, method.signature,
                                  method.start_line, method.end_line, token_hash(method),
                                  int(method.node.id in marked)]))
            row.update(method_metrics(method))
            rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--work", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("poc/data"))
    parser.add_argument("--projects", nargs="*", default=sorted(REPOSITORIES))
    args = parser.parse_args()

    projects = get_defects4j(args.work) / "framework" / "projects"
    rows: list[dict] = []
    bugs: list[dict] = []
    for project in args.projects:
        repo = get_repository(args.work, project)
        with open(projects / project / "active-bugs.csv", newline="") as file:
            active = [(b["bug.id"], b["revision.id.fixed"]) for b in csv.DictReader(file)]
        patches = {b: (projects / project / "patches" / f"{b}.src.patch").read_bytes() for b, _ in active}
        prefetch(repo, [(revision, c.path) for bug, revision in active
                        for c in parse_patch(patches[bug].decode("utf-8", errors="replace"))])
        for bug, revision in active:
            try:
                found, note = label_bug(project, bug, repo, revision, patches[bug]), ""
            except subprocess.CalledProcessError as error:
                found, note = [], "source not available: " + " ".join(map(str, error.cmd))[:60]
            defective = sum(r["defective"] for r in found)
            if not note and not defective:
                note = "fix changes no existing method"
            bugs.append({"project": project, "bug_id": bug, "methods": len(found),
                         "defective_methods": defective, "note": note})
            rows += found
        done = [b for b in bugs if b["project"] == project]
        print(f"{project}: {len(done)} bugs, {sum(b['defective_methods'] > 0 for b in done)} labelled", flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=KEYS + METRIC_NAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    # mtime=0: the same data always gives the same file
    (args.output / "methods.csv.gz").write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))
    with open(args.output / "bugs.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(bugs[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(bugs)
    provenance = {
        "defects4j": {"url": DEFECTS4J, "commit": DEFECTS4J_COMMIT, "version": "3.0.1"},
        "repositories": {p: f"https://github.com/{REPOSITORIES[p]}" for p in args.projects},
        "bugs": len(bugs),
        "records": len(rows),
    }
    (args.output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"{len(rows)} records, {sum(r['defective'] for r in rows)} defective")


if __name__ == "__main__":
    main()
