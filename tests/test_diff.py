"""Tests for diff analysis."""

from reviewbot.analysis.diff_analyzer import parse_diff_text, FileDiff


SAMPLE_DIFF = """\
diff --git a/src/utils.py b/src/utils.py
--- a/src/utils.py
+++ b/src/utils.py
@@ -10,7 +10,8 @@ def old_function():
     pass
 
 def calculate(x, y):
-    return x + y
+    if y == 0:
+        raise ValueError("Division by zero")
+    return x / y
 
 def another():
     pass
diff --git a/src/new_file.py b/src/new_file.py
--- /dev/null
+++ b/src/new_file.py
@@ -0,0 +1,5 @@
+def hello():
+    print("hello world")
+
+def goodbye():
+    print("goodbye")
"""


class TestParseDiff:
    def test_parses_file_diffs(self):
        diffs = parse_diff_text(SAMPLE_DIFF)
        assert len(diffs) == 2

    def test_file_paths(self):
        diffs = parse_diff_text(SAMPLE_DIFF)
        assert diffs[0].path == "src/utils.py"
        assert diffs[1].path == "src/new_file.py"

    def test_new_file_detection(self):
        diffs = parse_diff_text(SAMPLE_DIFF)
        assert not diffs[0].is_new
        assert diffs[1].is_new

    def test_hunks(self):
        diffs = parse_diff_text(SAMPLE_DIFF)
        assert len(diffs[0].hunks) == 1
        assert diffs[0].hunks[0].old_start == 10
        assert diffs[0].hunks[0].new_start == 10

    def test_changed_line_ranges(self):
        diffs = parse_diff_text(SAMPLE_DIFF)
        ranges = diffs[0].changed_line_ranges
        assert len(ranges) == 1
        assert ranges[0][0] == 10

    def test_empty_diff(self):
        diffs = parse_diff_text("")
        assert diffs == []
