"""Tests of the Java parser (DIP-22)."""

from pathlib import Path

import pytest

from defect_detection.java_parser import parse_file, parse_source

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def library():
    return parse_file(DATA / "Library.java")


def test_finds_all_methods_and_constructors(library):
    names = [m.full_name for m in library.methods]
    assert names == [
        "Library.Library()",
        "Library.Library(List<String>)",
        "Library.countByPrefix(String)",
        "Library.findLongest()",
        "Library.loadFromFile(String)",
        "Library.category(int)",
        "Library.printer()",
        "Library.<anonymous>.run()",
    ]
    assert not library.has_errors


def test_kind_and_lines(library):
    count = library.methods[2]
    assert count.kind == "method"
    assert (count.start_line, count.end_line) == (23, 34)  # the comment above is not part of it
    assert library.methods[0].kind == "constructor"


def test_overloaded_constructors_have_different_signatures(library):
    signatures = {m.signature for m in library.methods if m.kind == "constructor"}
    assert signatures == {"Library()", "Library(List<String>)"}


def test_method_at_line_returns_innermost_method(library):
    assert library.method_at_line(30).name == "countByPrefix"
    assert library.method_at_line(79).full_name == "Library.<anonymous>.run()"
    assert library.method_at_line(76).name == "printer"
    assert library.method_at_line(11) is None  # field, not a method
    assert library.method_at_line(500) is None


def test_modern_java_is_parsed_without_errors():
    """NFR-08: records, sealed interfaces, switch expressions, text blocks, var."""
    shapes = parse_file(DATA / "ModernJava.java")
    assert not shapes.has_errors
    names = [m.full_name for m in shapes.methods]
    assert names == [
        "Shape.area()",
        "Shape.Circle.Circle(double)",  # compact constructor gets the record parameters
        "Shape.Circle.area()",
        "Shape.Square.area()",
        "Shape.describe(Object)",
        "Shape.help()",
        "Shape.total(List<Shape>)",
    ]


def test_file_with_syntax_errors_still_gives_methods():
    broken = parse_file(DATA / "Broken.java")
    assert broken.has_errors
    names = [m.name for m in broken.methods]
    assert "ok" in names
    assert "alsoOk" in names


def test_parameter_types():
    parsed = parse_source(
        "class A { void f(int[] a, int b[], final String s, Object... rest) {} }"
    )
    assert parsed.methods[0].parameters == ["int[]", "int[]", "String", "Object..."]


def test_source_as_text_and_empty_file():
    assert parse_source("").methods == []
    parsed = parse_source("class Ünïcode { void ä() {} }")
    assert parsed.methods[0].name == "ä"
