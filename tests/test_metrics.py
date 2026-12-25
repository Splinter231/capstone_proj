"""Tests of the code metrics (DIP-23).

The expected values were counted by hand on tests/data/Library.java.
"""

from pathlib import Path

import pytest

from defect_detection.java_parser import parse_file, parse_source
from defect_detection.metrics import METRIC_NAMES, method_metrics

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def metrics():
    parsed = parse_file(DATA / "Library.java")
    return {m.full_name: method_metrics(m) for m in parsed.methods}


def expected(**values):
    """All metrics are 0 unless given."""
    result = dict.fromkeys(METRIC_NAMES, 0)
    result.update(values)
    return result


def test_empty_constructor(metrics):
    assert metrics["Library.Library()"] == expected(loc=2, cyclomatic_complexity=1)


def test_loop_with_condition(metrics):
    # if (a || b), for, if  ->  complexity 1 + 3 + 1 for "||"
    assert metrics["Library.countByPrefix(String)"] == expected(
        loc=12,
        parameters=1,
        statements=7,
        cyclomatic_complexity=5,
        max_nesting=2,
        loops=1,
        method_calls=2,
        local_variables=1,
        returns=2,
        null_literals=1,
        null_checks=1,
    )


def test_for_loop_counter_is_a_local_variable(metrics):
    # "int i = 0" in the for loop is a local variable declaration
    values = metrics["Library.findLongest()"]
    assert values["local_variables"] == 3
    assert values["statements"] == 7
    assert values["null_literals"] == 2
    assert values["null_checks"] == 1
    assert values["cyclomatic_complexity"] == 4


def test_try_with_resources_and_comment_line(metrics):
    # the comment line inside the method is not counted in loc
    assert metrics["Library.loadFromFile(String)"] == expected(
        loc=14,
        parameters=1,
        statements=8,
        cyclomatic_complexity=4,
        max_nesting=3,
        loops=1,
        method_calls=4,
        object_creations=4,
        local_variables=2,
        returns=1,
        throws=1,
        try_blocks=1,
        catch_blocks=1,
        null_literals=1,
        null_checks=1,
    )


def test_switch_statement(metrics):
    # three "case" labels, "default" is not counted
    assert metrics["Library.category(int)"] == expected(
        loc=11, parameters=1, statements=4, cyclomatic_complexity=4, max_nesting=1, returns=3
    )


def test_anonymous_class_is_not_counted_in_outer_method(metrics):
    assert metrics["Library.printer()"] == expected(
        loc=4, statements=1, cyclomatic_complexity=1, object_creations=1, returns=1
    )
    inner = metrics["Library.<anonymous>.run()"]
    assert inner["loops"] == 1
    assert inner["method_calls"] == 1


def test_else_if_does_not_increase_nesting():
    parsed = parse_source(
        """class A {
            int f(int x) {
                if (x > 0) { return 1; }
                else if (x < 0) { return -1; }
                else { return 0; }
            }
        }"""
    )
    values = method_metrics(parsed.methods[0])
    assert values["max_nesting"] == 1
    assert values["cyclomatic_complexity"] == 3


def test_ternary_and_lambda():
    parsed = parse_source(
        """class A {
            java.util.function.IntUnaryOperator f() {
                return x -> x > 0 ? x : -x;
            }
        }"""
    )
    values = method_metrics(parsed.methods[0])
    assert values["cyclomatic_complexity"] == 2


def test_method_without_body():
    parsed = parse_source("interface I { int size(); }")
    assert method_metrics(parsed.methods[0]) == expected(loc=1, cyclomatic_complexity=1)
