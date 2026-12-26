#!/usr/bin/env python3
"""Ruff gate for the quick CI tier: fail only on findings in changed lines.

The tree carries pre-existing ruff findings, so linting whole touched
files fails every PR that edits a legacy file (PR #20: 530 findings,
almost none introduced by the change). This runs ruff on the changed
Python files and reports only findings whose line was added/modified
in the diff, so new code is held to the standard without a flag-day
cleanup of old code.

Usage:
    python tools/ci_ruff_changed.py --base <sha> --head <sha>
    python tools/ci_ruff_changed.py --diff-range HEAD~1...HEAD
Exit 0 = no new findings (or no changed Python files), 1 = findings.
"""

import argparse
import json
import re
import subprocess
import sys

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def changed_lines(diff_text):
    """Map path -> set of added/modified line numbers in the new file."""
    result = {}
    path = None
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
            result.setdefault(path, set())
        elif path and line.startswith("@@"):
            m = HUNK.match(line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2) or 1)
                result[path].update(range(start, start + count))
    return {p: lines for p, lines in result.items() if lines}


def new_findings(findings, lines_by_path):
    """Keep ruff findings (JSON dicts) landing on a changed line."""
    kept = []
    for f in findings:
        path = f["filename"]
        # ruff reports absolute or cwd-relative paths; match by suffix.
        match = next((p for p in lines_by_path
                      if path == p or path.endswith("/" + p)), None)
        if match and f["location"]["row"] in lines_by_path[match]:
            kept.append(f)
    return kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--diff-range", help="e.g. HEAD~1...HEAD")
    ap.add_argument("--working-tree", action="store_true",
                    help="lint uncommitted changes vs HEAD (local use)")
    args = ap.parse_args(argv)
    rng = args.diff_range or (f"{args.base}...{args.head}" if args.base else None)
    if not rng and not args.working_tree:
        print("ci_ruff_changed: need --base or --diff-range", file=sys.stderr)
        return 2

    cmd = ["git", "diff", "-U0", "--diff-filter=d"]
    cmd += ["HEAD"] if args.working_tree else [rng]
    diff = subprocess.run([*cmd, "--", "*.py"],
                          capture_output=True, text=True)
    if diff.returncode != 0:
        print(diff.stderr, file=sys.stderr)
        return 2
    lines_by_path = changed_lines(diff.stdout)
    if not lines_by_path:
        print("No changed Python lines to lint.")
        return 0

    files = sorted(lines_by_path)
    print("Linting changed lines in:", *files, sep="\n  ")
    ruff = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--output-format=json", *files],
        capture_output=True, text=True)
    if ruff.returncode not in (0, 1) or not ruff.stdout.strip():
        # ruff missing/broken must fail loudly, never silently pass.
        print(ruff.stdout, ruff.stderr, file=sys.stderr)
        return 2
    findings = json.loads(ruff.stdout)
    kept = new_findings(findings, lines_by_path)
    for f in kept:
        print(f"{f['filename']}:{f['location']['row']}:"
              f"{f['location']['column']}: {f['code']} {f['message']}")
    print(f"{len(kept)} new finding(s) on changed lines "
          f"({len(findings) - len(kept)} pre-existing ignored).")
    return 1 if kept else 0


if __name__ == "__main__":
    raise SystemExit(main())
