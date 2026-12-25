"""Java parser (DIP-22).

Parses Java source code with tree-sitter and finds all methods and
constructors with their class, parameters and line numbers. The same
parser is used by the training pipeline (to find which methods a bug fix
changed) and by the web application.
"""

from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter_java
from tree_sitter import Language, Node, Parser, Tree

JAVA = Language(tree_sitter_java.language())

# tree-sitter node types that are treated as methods
METHOD_KINDS = {
    "method_declaration": "method",
    "constructor_declaration": "constructor",
    "compact_constructor_declaration": "constructor",
}

# node types that declare a named class, interface, enum or record
TYPE_DECLARATIONS = {
    "class_declaration",
    "interface_declaration",
    "enum_declaration",
    "record_declaration",
    "annotation_type_declaration",
}


@dataclass
class Method:
    """One method or constructor of a Java file."""

    name: str
    class_name: str  # for example "Outer.Inner" or "Outer.<anonymous>"
    kind: str  # "method" or "constructor"
    parameters: list[str]  # parameter types as written in the code
    start_line: int  # first line, counted from 1
    end_line: int  # last line, counted from 1
    node: Node = field(repr=False, compare=False)

    @property
    def signature(self) -> str:
        """Name with parameter types, unique inside one class."""
        return f"{self.name}({', '.join(self.parameters)})"

    @property
    def full_name(self) -> str:
        return f"{self.class_name}.{self.signature}"

    @property
    def line_count(self) -> int:
        return self.end_line - self.start_line + 1

    def contains_line(self, line: int) -> bool:
        return self.start_line <= line <= self.end_line


@dataclass
class ParsedFile:
    """Result of parsing one Java file."""

    source: bytes
    tree: Tree = field(repr=False)
    methods: list[Method]
    path: str | None = None

    @property
    def has_errors(self) -> bool:
        """True if the file has syntax errors. Methods are still found."""
        return self.tree.root_node.has_error

    def method_at_line(self, line: int) -> Method | None:
        """The innermost method that contains the line, or None."""
        found = [m for m in self.methods if m.contains_line(line)]
        if not found:
            return None
        return min(found, key=lambda m: m.line_count)


def parse_source(source: str | bytes, path: str | None = None) -> ParsedFile:
    """Parse Java source code given as text or bytes."""
    if isinstance(source, str):
        source = source.encode("utf-8")
    tree = Parser(JAVA).parse(source)
    methods: list[Method] = []
    _collect(tree.root_node, [], [], methods)
    return ParsedFile(source=source, tree=tree, methods=methods, path=path)


def parse_file(path: str | Path) -> ParsedFile:
    """Read and parse a .java file."""
    path = Path(path)
    return parse_source(path.read_bytes(), path=str(path))


def node_text(node: Node) -> str:
    return node.text.decode("utf-8", errors="replace")


def _parameter_types(parameters: Node | None) -> list[str]:
    """Types of the parameters in a formal_parameters node."""
    if parameters is None:
        return []
    types = []
    for child in parameters.named_children:
        if child.type == "formal_parameter":
            type_node = child.child_by_field_name("type")
            dims = child.child_by_field_name("dimensions")  # int a[]
            text = node_text(type_node) if type_node else "?"
            types.append(text + (node_text(dims) if dims else ""))
        elif child.type == "spread_parameter":  # varargs: String... args
            type_node = next(
                (c for c in child.named_children if c.type not in ("modifiers", "variable_declarator")),
                None,
            )
            types.append((node_text(type_node) if type_node else "?") + "...")
    return types


def _collect(node: Node, class_path: list[str], record_params: list[list[str]], methods: list[Method]) -> None:
    """Walk the tree and add every method to the list."""
    if node.type in TYPE_DECLARATIONS:
        name_node = node.child_by_field_name("name")
        class_path = class_path + [node_text(name_node) if name_node else "<unknown>"]
        if node.type == "record_declaration":
            record_params = record_params + [_parameter_types(node.child_by_field_name("parameters"))]
    elif node.type == "object_creation_expression":
        # "new Runnable() { ... }" is an anonymous class: it has a class_body child
        if any(c.type == "class_body" for c in node.children):
            class_path = class_path + ["<anonymous>"]
    elif node.type in METHOD_KINDS:
        name_node = node.child_by_field_name("name")
        if node.type == "compact_constructor_declaration":
            params = record_params[-1] if record_params else []
        else:
            params = _parameter_types(node.child_by_field_name("parameters"))
        methods.append(
            Method(
                name=node_text(name_node) if name_node else "<unknown>",
                class_name=".".join(class_path) if class_path else "<none>",
                kind=METHOD_KINDS[node.type],
                parameters=params,
                start_line=node.start_point.row + 1,
                end_line=node.end_point.row + 1,
                node=node,
            )
        )

    for child in node.children:
        _collect(child, class_path, record_params, methods)
