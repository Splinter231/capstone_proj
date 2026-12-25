"""Tests of the method labels: patch from the fixed to the buggy version."""

from defect_detection.java_parser import parse_source
from defect_detection.labelling import defective_methods, has_body, parse_patch, token_hash

BUGGY = """class A {
    int size(String s) {
        return s.length();
    }

    // counts words
    int words(String s) {
        int n = 0;
        return n;
    }

    int other() {
        return 1;
    }
}
"""


def names(patch: str, source: str = BUGGY) -> list[str]:
    [change] = parse_patch(patch)
    return [m.name for m in defective_methods(parse_source(source), change)]


def header(hunk: str) -> str:
    return "diff --git a/src/A.java b/src/A.java\n--- a/src/A.java\n+++ b/src/A.java\n" + hunk


def test_changed_line_marks_its_method():
    patch = header("@@ -7,4 +7,4 @@\n     int words(String s) {\n-        int n = 1;\n+        int n = 0;\n"
                   "         return n;\n     }\n")
    assert names(patch) == ["words"]


def test_fix_that_only_adds_code_marks_the_surrounding_method():
    patch = header("@@ -2,4 +2,3 @@\n     int size(String s) {\n-        if (s == null) return 0;\n"
                   "         return s.length();\n     }\n")
    assert names(patch) == ["size"]


def test_new_method_in_the_fix_marks_nothing():
    patch = header("@@ -4,4 +4,2 @@\n     }\n-    void added() {\n-    }\n \n")
    assert names(patch) == []


def test_comment_change_marks_nothing():
    patch = header("@@ -6,2 +6,2 @@\n-    // counts all words\n+    // counts words\n     int words(String s) {\n")
    assert names(patch) == []


def test_two_hunks_mark_two_methods():
    patch = header("@@ -3,1 +3,1 @@\n-        return s == null ? 0 : s.length();\n+        return s.length();\n"
                   "@@ -13,1 +13,1 @@\n-        return 2;\n+        return 1;\n")
    assert sorted(names(patch)) == ["other", "size"]


def test_file_added_by_the_fix_is_left_out():
    assert parse_patch("--- a/src/B.java\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-class B {}\n") == []


def test_removed_line_that_starts_with_dashes_is_not_a_header():
    patch = header("@@ -8,3 +8,2 @@\n         int n = 0;\n--- n;\n         return n;\n")
    assert names(patch) == ["words"]


def test_hash_ignores_comments_and_spacing_only():
    def one(text: str) -> str:
        return token_hash(parse_source("class A { " + text + " }").methods[0])

    assert one("int f() { return 1; }") == one("int f()  { /* one */ return 1; // x\n }")
    assert one("int f() { return 1; }") != one("int f() { return 2; }")


def test_abstract_method_has_no_body():
    methods = parse_source("abstract class A { abstract int f(); int g() { return 1; } }").methods
    assert [has_body(m) for m in methods] == [False, True]
