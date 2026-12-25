"""Code metrics for one method (DIP-23).

The metrics are the first part of the feature vector of a method
(FR-03). They are simple counts over the syntax tree, so they can be
checked by hand on small examples (see tests/test_metrics.py).

Code of anonymous classes inside a method is not counted: their methods
are separate methods with their own metrics. Lambdas are counted.
"""

from tree_sitter import Node

from defect_detection.java_parser import Method

METRIC_NAMES = [
    "loc",
    "parameters",
    "statements",
    "cyclomatic_complexity",
    "max_nesting",
    "loops",
    "method_calls",
    "object_creations",
    "local_variables",
    "returns",
    "throws",
    "try_blocks",
    "catch_blocks",
    "null_literals",
    "null_checks",
]

# each of these adds one path to the cyclomatic complexity
DECISION_NODES = {
    "if_statement",
    "for_statement",
    "enhanced_for_statement",
    "while_statement",
    "do_statement",
    "catch_clause",
    "ternary_expression",
}
LOOP_NODES = {"for_statement", "enhanced_for_statement", "while_statement", "do_statement"}
NESTING_NODES = LOOP_NODES | {"if_statement", "switch_expression", "try_statement", "try_with_resources_statement"}
TRY_NODES = {"try_statement", "try_with_resources_statement"}


def method_metrics(method: Method) -> dict[str, int]:
    """Compute all metrics of a method. Returns {metric name: value}."""
    counts = dict.fromkeys(METRIC_NAMES, 0)
    counts["parameters"] = len(method.parameters)
    counts["cyclomatic_complexity"] = 1
    code_lines: set[int] = set()

    body = method.node.child_by_field_name("body")
    for node in _own_nodes(method.node):
        _count(node, counts)
        if node.child_count == 0 and node.type not in ("line_comment", "block_comment"):
            # a token that is not a comment: its lines are code lines
            code_lines.update(range(node.start_point.row, node.end_point.row + 1))

    counts["loc"] = len(code_lines)
    counts["max_nesting"] = _max_nesting(body) if body is not None else 0
    return counts


def _own_nodes(root: Node):
    """All nodes of the method, without the code of anonymous classes."""
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        for child in node.children:
            if child.type == "class_body" and node.type == "object_creation_expression":
                continue  # anonymous class
            stack.append(child)


def _count(node: Node, counts: dict[str, int]) -> None:
    kind = node.type
    if kind in DECISION_NODES:
        counts["cyclomatic_complexity"] += 1
    elif kind == "switch_label" and not node.text.startswith(b"default"):
        counts["cyclomatic_complexity"] += 1  # every "case" is one more path
    elif kind == "binary_expression":
        operator = node.child_by_field_name("operator").type
        if operator in ("&&", "||"):
            counts["cyclomatic_complexity"] += 1
        elif operator in ("==", "!="):
            left = node.child_by_field_name("left")
            right = node.child_by_field_name("right")
            if "null_literal" in (left.type, right.type):
                counts["null_checks"] += 1

    if kind in LOOP_NODES:
        counts["loops"] += 1
    if kind in TRY_NODES:
        counts["try_blocks"] += 1
    if kind.endswith("_statement") or kind == "local_variable_declaration" or _is_switch_statement(node):
        counts["statements"] += 1

    simple = {
        "method_invocation": "method_calls",
        "object_creation_expression": "object_creations",
        "return_statement": "returns",
        "throw_statement": "throws",
        "catch_clause": "catch_blocks",
        "null_literal": "null_literals",
    }
    if kind in simple:
        counts[simple[kind]] += 1
    if kind == "variable_declarator" and node.parent is not None and node.parent.type == "local_variable_declaration":
        counts["local_variables"] += 1


def _is_switch_statement(node: Node) -> bool:
    """tree-sitter uses switch_expression also for a switch statement."""
    return (
        node.type == "switch_expression"
        and node.parent is not None
        and node.parent.type in ("block", "switch_block_statement_group")
    )


def _max_nesting(node: Node, depth: int = 0) -> int:
    """Deepest level of nested if, loop, switch and try statements."""
    deepest = depth
    for child in node.children:
        if child.type == "class_body" and node.type == "object_creation_expression":
            continue
        child_depth = depth
        if child.type in NESTING_NODES:
            # "else if" is written on the same level as the first "if"
            alternative = node.child_by_field_name("alternative") if node.type == "if_statement" else None
            is_else_if = alternative is not None and alternative.id == child.id
            if not is_else_if:
                child_depth = depth + 1
        deepest = max(deepest, _max_nesting(child, child_depth))
    return deepest
