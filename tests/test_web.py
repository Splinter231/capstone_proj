"""End-to-end tests of the thin workflow: upload -> analysis -> report."""

import io
import socket
import zipfile
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from defect_detection import loader, web
from defect_detection.metrics import METRIC_NAMES
from defect_detection.model import TrainedModel, fit_forest
from defect_detection.pipeline import analyse

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def model():
    """A small forest: methods with a high value of every metric are defective."""
    rng = np.random.default_rng(0)
    y = np.arange(80) % 2
    x = rng.integers(0, 5, (80, len(METRIC_NAMES))) + 10 * y[:, None]
    return TrainedModel(fit_forest(x, y, 0), 0.5)


@pytest.fixture
def client(monkeypatch, model):
    monkeypatch.setattr(web, "get_model", lambda: model)
    return TestClient(web.app)


def archive(files: dict[str, bytes]) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as target:
        for name, content in files.items():
            target.writestr(name, content)
    return data.getvalue()


def send(client, name: str, content: bytes):
    return client.post("/analyses", files={"file": (name, content)})


def library() -> bytes:
    return (DATA / "Library.java").read_bytes()


def test_at_01_zip_gives_a_report(client):
    response = send(client, "project.zip", archive({"src/Library.java": library(), "readme.txt": b"x"}))
    assert response.status_code == 200
    assert "Library.countByPrefix(String)" in response.text
    assert "src/Library.java, lines" in response.text


def test_at_01_single_file_gives_a_report(client):
    assert "Library.countByPrefix(String)" in send(client, "Library.java", library()).text


@pytest.mark.parametrize("name, content, message", [
    ("empty.zip", archive({}), "no .java files"),
    ("text.zip", archive({"a.txt": b"text"}), "no .java files"),
    ("broken.zip", b"PK not a zip", "damaged"),
    ("notes.txt", b"text", "Upload a .java file"),
    ("Empty.java", b"  ", "empty"),
])
def test_at_02_bad_upload_gives_a_message(client, name, content, message):
    response = send(client, name, content)
    assert response.status_code == 400
    assert message in response.text


def test_at_02_upload_over_the_limit(client, monkeypatch):
    monkeypatch.setattr(loader, "MAX_UPLOAD", 10)
    response = send(client, "A.java", b"class A { void f() {} }")
    assert response.status_code == 400 and "50 MB" in response.text


def test_at_02_archive_with_a_password(client):
    content = bytearray(archive({"A.java": b"class A { void f() {} }"}))
    # bit 0 of the flags marks an encrypted entry (local and central header)
    content[content.index(b"PK\x03\x04") + 6] |= 1
    content[content.index(b"PK\x01\x02") + 8] |= 1
    response = send(client, "locked.zip", bytes(content))
    assert response.status_code == 400 and "password" in response.text


def test_at_02_archive_that_unpacks_to_too_much(client, monkeypatch):
    monkeypatch.setattr(loader, "MAX_UNPACKED", 1000)
    response = send(client, "bomb.zip", archive({"A.java": b" " * 100_000}))
    assert response.status_code == 400 and "after unpacking" in response.text


def test_at_03_file_with_syntax_errors_is_listed(client):
    response = send(client, "p.zip", archive({"Broken.java": (DATA / "Broken.java").read_bytes(),
                                              "Library.java": library()}))
    assert "analysed only in part): Broken.java" in response.text
    assert "Library.countByPrefix(String)" in response.text


def test_at_05_scores_are_in_range_repeatable_and_sorted(model):
    files = {"Library.java": library(), "ModernJava.java": (DATA / "ModernJava.java").read_bytes()}
    first, second = analyse(files, model), analyse(files, model)
    scores = [f.score for f in first.findings]
    assert scores and all(0 <= s <= 1 for s in scores)
    assert scores == [f.score for f in second.findings]
    assert scores == sorted(scores, reverse=True)


def test_at_07_every_finding_has_a_location(model):
    for finding in analyse({"Library.java": library()}, model).findings:
        assert finding.file and finding.class_name and finding.method
        assert 1 <= finding.start_line <= finding.end_line


def test_at_14_names_are_escaped_in_the_report(client):
    response = send(client, "<script>alert(1)</script>.java", library())
    assert "<script>alert(1)" not in response.text


def test_at_14_analysis_opens_no_network_connection(model, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network connection during the analysis")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    assert analyse(loader.load_upload("Library.java", library()), model).findings


def test_missing_model_gives_a_message(monkeypatch):
    monkeypatch.setattr(web, "get_model", lambda: None)
    response = send(TestClient(web.app), "Library.java", library())
    assert response.status_code == 503 and "poc.train_model" in response.text
