"""Labels for the methods of a buggy Java file.

A Defects4J patch turns the fixed file into the buggy file, so lines that
start with "+" exist only in the buggy version and lines that start with
"-" exist only in the fixed version. See docs/poc/PROTOCOL.md, section 4.
"""

import hashlib
import re
from dataclasses import dataclass, field

from tree_sitter import Node

from defect_detection.java_parser import Method, ParsedFile

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
COMMENTS = ("line_comment", "block_comment")


@dataclass
class FileChange:
    """Changes of one file, in line numbers of the buggy version."""

    path: str
    # Blocks of consecutive changes: (lines that exist only in the buggy file,
    # whether the fixed file has other code here, the buggy line before the block)
    blocks: list[tuple[list[int], bool, int]] = field(default_factory=list)


def parse_patch(text: str) -> list[FileChange]:
    """Read a unified diff from the fixed version to the buggy version.

    Files that do not exist in one of the two versions are left out.
    """
    changes: list[FileChange] = []
    current: FileChange | None = None
    old_path = ""
    old_left = new_left = new_line = 0
    block_lines: list[int] = []
    block_removed = False
    block_start = 0
    in_block = False

    def close_block() -> None:
        nonlocal in_block, block_lines, block_removed
        if in_block and current is not None:
            current.blocks.append((block_lines, block_removed, block_start))
        in_block, block_lines, block_removed = False, [], False

    for line in text.split("\n"):
        if old_left > 0 or new_left > 0:  # inside a hunk
            if line.startswith("\\"):
                continue
            if line[:1] in ("+", "-"):
                if not in_block:
                    in_block, block_start = True, new_line - 1
                if line[0] == "+":
                    block_lines.append(new_line)
                    new_line += 1
                    new_left -= 1
                else:
                    block_removed = block_removed or _looks_like_code(line[1:])
                    old_left -= 1
            else:
                close_block()
                new_line += 1
                old_left -= 1
                new_left -= 1
            if old_left <= 0 and new_left <= 0:
                close_block()
        elif line.startswith("--- "):
            old_path = _path(line)
        elif line.startswith("+++ "):
            new_path = _path(line)
            current = FileChange(new_path) if "/dev/null" not in (old_path, new_path) else None
            if current is not None:
                changes.append(current)
        elif match := HUNK.match(line):
            old_left = int(match[2] or 1)
            new_left = int(match[4] or 1)
            # "+n,0" means: nothing on the buggy side, after line n
            new_line = int(match[3]) + (1 if new_left == 0 else 0)
    return changes


def defective_methods(parsed: ParsedFile, change: FileChange) -> list[Method]:
    """Methods of the buggy file that the fix changed."""
    code = _code_lines(parsed.tree.root_node)
    found: dict[int, Method] = {}
    for lines, code_removed, before in change.blocks:
        changed = [n for n in lines if n in code]
        if changed:
            hits = [parsed.method_at_line(n) for n in changed]
        elif code_removed:  # the fix only adds code here
            after = (lines[-1] if lines else before) + 1
            hits = [_method_around(parsed, before, after)]
        else:  # only comments or blank lines
            hits = []
        for method in hits:
            if method is not None:
                found[method.node.id] = method
    return list(found.values())


def has_body(method: Method) -> bool:
    return method.node.child_by_field_name("body") is not None


def token_hash(method: Method) -> str:
    """Hash of the tokens of a method without comments and spacing."""
    digest = hashlib.sha256()
    stack = [method.node]
    while stack:
        node = stack.pop()
        if node.type in COMMENTS:
            continue
        if node.child_count == 0:
            digest.update(node.text + b"\0")
        else:
            stack.extend(reversed(node.children))
    return digest.hexdigest()[:16]


def _path(line: str) -> str:
    path = line[4:].split("\t")[0].strip()
    return path if path == "/dev/null" else path.split("/", 1)[-1]


def _looks_like_code(text: str) -> bool:
    text = text.strip()
    return bool(text) and not text.startswith(("//", "/*", "*"))


def _method_around(parsed: ParsedFile, before: int, after: int) -> Method | None:
    """The innermost method that contains both lines around an insertion."""
    found = [m for m in parsed.methods if m.start_line <= before and after <= m.end_line]
    return min(found, key=lambda m: m.line_count) if found else None


def _code_lines(root: Node) -> set[int]:
    lines: set[int] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in COMMENTS:
            continue
        if node.child_count == 0:
            lines.update(range(node.start_point.row + 1, node.end_point.row + 2))
        else:
            stack.extend(node.children)
    return lines
