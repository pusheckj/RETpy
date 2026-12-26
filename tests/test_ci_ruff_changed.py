"""Quick-tier ruff gate: only findings on changed lines fail a PR."""

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "ci_ruff_changed", ROOT / "tools" / "ci_ruff_changed.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

DIFF = """diff --git a/ui/app.py b/ui/app.py
--- a/ui/app.py
+++ b/ui/app.py
@@ -10,1 +10,2 @@
-old
+new
+added
@@ -40,0 +42,1 @@
+inserted
diff --git a/tools/dev.py b/tools/dev.py
--- a/tools/dev.py
+++ b/tools/dev.py
@@ -1,0 +2,1 @@
+import os
"""


def test_changed_lines_parses_hunks():
    lines = mod.changed_lines(DIFF)
    assert lines["ui/app.py"] == {10, 11, 42}
    assert lines["tools/dev.py"] == {2}


def test_new_findings_keeps_only_changed_lines():
    lines = mod.changed_lines(DIFF)
    findings = [
        {"filename": "/repo/ui/app.py", "location": {"row": 10}},
        {"filename": "/repo/ui/app.py", "location": {"row": 99}},
        {"filename": "tools/dev.py", "location": {"row": 2}},
        {"filename": "/repo/other.py", "location": {"row": 10}},
    ]
    kept = mod.new_findings(findings, lines)
    assert [f["location"]["row"] for f in kept] == [10, 2]
