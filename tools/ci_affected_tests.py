"""Select the tests affected by a change, for PR CI.

Usage:
    python tools/ci_affected_tests.py --base <sha> --head <sha> [--shard I N]
    python tools/ci_affected_tests.py --full [--shard I N] [--tier slow]
    python tools/ci_affected_tests.py path/to/changed.py [...] [--shard I N]

Prints test files (repo-relative, one per line) for pytest to run.
``--explain`` also prints the mode and per-file reasons to stderr.

Modes:
  * full     -- every test file (sharded like tools/ci_test_shard.py).
                Used on pushes to main, and as the fail-safe whenever the
                change cannot be mapped confidently.
  * selected -- only the tests mapped from the changed files.
  * none     -- docs-only changes; prints nothing, CI skips pytest.

Mapping, in order (first match wins per changed file):
  1. Core/shared code (engine, config, app entry, conftest, dependency
     files, CI itself, shared UI plumbing) -> full. These are imported
     by effectively everything, so "affected" would be the whole suite
     anyway, minus the risk of a mapping gap.
  2. Docs/templates/assets with no test coverage -> none, except the
     methodology/tax docs, which have a pin test.
  3. A changed test file -> itself.
  4. Source files -> tests that import the module (directly or through
     other source modules), tests that mention the file/module by name,
     and tests whose filename shares the module's topic keywords.
     Education changes select all education tests; component/style
     changes also select a small UI smoke set, since components are
     mostly exercised through the full app rather than imported.
  5. Anything unrecognised, a source file mapping to no tests, an empty
     or unreadable diff -> full. Fail safe, never silently skip.

The full suite still runs on every push to main, so a mapping gap on a
PR is caught at merge time rather than never.
"""
import argparse
import ast
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Imported by (nearly) everything, or defines the run itself.
CORE_FILES = {
    "retirement_sim/__init__.py",
    "retirement_sim/account_simulation.py",   # the engine
    "retirement_sim/config.py",               # every knob, imported everywhere
    "ui/app.py",                              # entry point for all AppTests
    "tests/conftest.py",
    "pyproject.toml",
    "requirements.txt",
    "ui/requirements.txt",
    "ui/requirements-ui.txt",
    "tools/ci_test_shard.py",
    "tools/ci_affected_tests.py",
    # Shared UI plumbing: session state, persistence, run orchestration.
    "ui/utils/persist.py",
    "ui/utils/sim_runner.py",
    "ui/utils/config_builder.py",
    "ui/utils/derived.py",
    "ui/utils/overrides.py",
    "ui/utils/widget_guard.py",
    "ui/utils/widget_sync.py",
    "ui/utils/privacy.py",
    "ui/utils/session_wake.py",
}
CORE_PREFIXES = (".github/workflows/", ".streamlit/")

# Docs with a pin test; other Markdown has no test coverage.
DOC_TESTS = {
    "docs/METHODOLOGY.md": ["tests/test_docs_methodology_tax.py"],
    "docs/TAX_MODEL.md": ["tests/test_docs_methodology_tax.py"],
    # Setup guide pinned by the locked-requirements test; without this
    # it fell through as unrecognised and ran the full suite (PR #39).
    "ui/README_UI.md": ["tests/test_infra_round2.py"],
}
NONE_SUFFIXES = (".md", ".rst", ".txt", ".svg", ".png", ".jpg", ".jpeg",
                 ".gif", ".ico")
NONE_FILES = {"LICENSE", ".gitignore", ".github/pull_request_template.md"}
NONE_PREFIXES = (".github/ISSUE_TEMPLATE/", "design/", "tests/e2e/")

# Data directories -> test filename keywords.
DATA_KEYWORDS = {
    "retirement_sim/data/healthcare/": ["healthcare", "aca", "irmaa"],
    "ui/data/budget/": ["budget", "childcare", "spending_benchmark",
                        "place_cost"],
}

# Extra tests for areas exercised through the full app, not by import.
UI_SMOKE = ["tests/test_ui_seam.py", "tests/test_responsive_layout.py",
            "tests/test_welcome_routing.py"]
STYLE_TESTS = UI_SMOKE + ["tests/test_accessibility.py",
                          "tests/test_top_card_layout.py",
                          "tests/test_css_minify.py",
                          "tests/test_design_tokens.py",
                          "tests/test_theme_persistence.py",
                          "tests/test_collapsible_tiles.py",
                          "tests/test_mode_switch_sidebar.py"]

# Topic keywords too generic to map by filename.
STOPWORDS = {"test", "ui", "utils", "components", "education", "data",
             "section", "tab", "mode", "area", "view", "panel", "chart"}


def _all_test_files():
    return sorted(os.path.relpath(p, ROOT)
                  for p in glob.glob(os.path.join(ROOT, "tests", "test_*.py")))


def _shard_module():
    path = os.path.join(ROOT, "tools", "ci_test_shard.py")
    spec = importlib.util.spec_from_file_location("ci_test_shard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _module_names(relpath):
    """Dotted names a source file can be imported as."""
    stem = relpath[:-3] if relpath.endswith(".py") else relpath
    parts = stem.split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    names = {".".join(parts)}
    # ui/ is on sys.path in the app and tests: ui/utils/x.py is utils.x.
    if parts[0] == "ui" and len(parts) > 1:
        names.add(".".join(parts[1:]))
    if parts[0] == "tools" and len(parts) > 1:
        names.add(parts[-1])
    return names


def _imports_of(relpath):
    """Top-level imported dotted names in a Python file (best effort)."""
    try:
        with open(os.path.join(ROOT, relpath), encoding="utf-8",
                  errors="ignore") as fh:
            tree = ast.parse(fh.read())
    except (OSError, SyntaxError):
        return set()
    package = relpath.rsplit("/", 1)[0].replace("/", ".") \
        if "/" in relpath else ""
    if package.startswith("ui."):
        package = package[3:]
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative: resolve against the file's package
                base = package.split(".")[:len(package.split(".")) - node.level + 1] \
                    if package else []
                mod = ".".join(base + ([node.module] if node.module else []))
            else:
                mod = node.module or ""
            if mod:
                out.add(mod)
                out.update(f"{mod}.{a.name}" for a in node.names)
    return out


def _source_files():
    out = []
    for base in ("retirement_sim", "ui", "tools"):
        for path in glob.glob(os.path.join(ROOT, base, "**", "*.py"),
                              recursive=True):
            out.append(os.path.relpath(path, ROOT))
    return sorted(out)


class Selector:
    def __init__(self):
        self.test_files = _all_test_files()
        self._test_text = {}
        self._dependents = None  # module name -> source files importing it

    def test_text(self, relpath):
        if relpath not in self._test_text:
            try:
                with open(os.path.join(ROOT, relpath), encoding="utf-8",
                          errors="ignore") as fh:
                    self._test_text[relpath] = fh.read()
            except OSError:
                self._test_text[relpath] = ""
        return self._test_text[relpath]

    def dependents(self):
        """module name -> set of source files that import it (transitively
        closed by the caller walking this graph)."""
        if self._dependents is None:
            graph = {}
            for src in _source_files():
                for mod in _imports_of(src):
                    graph.setdefault(mod, set()).add(src)
            self._dependents = graph
        return self._dependents

    def tests_for_source(self, relpath):
        """Tests affected by one source file, via imports/mentions/topics."""
        names = _module_names(relpath)
        # Walk importers two hops: a change to utils.x also affects tests
        # of modules that import utils.x. Stop at core/hub files (config,
        # the engine, app.py, shared plumbing): everything imports those,
        # so traversing through them selects the whole suite and defeats
        # the point. The full suite on main is the backstop for hub paths.
        affected_modules = set(names)
        frontier = set(names)
        graph = self.dependents()
        seen_files = {relpath}
        for _hop in range(2):
            importers = set()
            for mod in frontier:
                importers |= graph.get(mod, set())
            importers = {s for s in importers - seen_files
                         if s not in CORE_FILES}
            seen_files |= importers
            frontier = set()
            for src in importers:
                for name in _module_names(src):
                    if name not in affected_modules:
                        affected_modules.add(name)
                        frontier.add(name)
        basename = os.path.basename(relpath)
        stem = basename.rsplit(".", 1)[0]
        keywords = [w for w in stem.split("_")
                    if len(w) > 2 and w not in STOPWORDS]
        selected = set()
        for test in self.test_files:
            if test == "tests/test_ci_affected_tests.py":
                continue  # mentions example paths; runs on full/main
            test_stem = os.path.basename(test)[5:-3]  # strip test_/.py
            if any(k in test_stem for k in keywords):
                selected.add(test)
                continue
            text = self.test_text(test)
            if basename in text:
                selected.add(test)
                continue
            imported = _imports_of(test)
            if imported & affected_modules or any(
                    imp.startswith(m + ".") for imp in imported
                    for m in affected_modules):
                selected.add(test)
        if relpath.startswith("ui/education/"):
            selected.update(t for t in self.test_files
                            if "test_education_" in t)
        if relpath.startswith(("ui/components/", "ui/styles/")):
            selected.update(UI_SMOKE)
        if relpath.startswith("ui/styles/"):
            selected.update(STYLE_TESTS)
        return {t for t in selected if t in self.test_files}

    def select(self, changed):
        """Return (mode, sorted test files, reasons dict)."""
        reasons = {}
        if not changed:
            return "full", self.test_files, {"<empty diff>": "fail safe"}
        selected = set()
        for raw in changed:
            path = raw.strip()
            if path.startswith("./"):
                path = path[2:]
            if not path:
                continue
            if path in CORE_FILES or path.startswith(CORE_PREFIXES) \
                    or path.endswith("/__init__.py"):
                return "full", self.test_files, {path: "core/shared"}
            if path in DOC_TESTS:
                selected.update(DOC_TESTS[path])
                reasons[path] = "doc pin test"
                continue
            if path in NONE_FILES or path.startswith(NONE_PREFIXES) \
                    or (path.endswith(NONE_SUFFIXES)
                        and not path.startswith(("retirement_sim/", "ui/",
                                                 "tests/"))):
                reasons[path] = "docs-only"
                continue
            if re.fullmatch(r"tests/test_[^/]+\.py", path):
                if path in self.test_files:
                    selected.add(path)
                    reasons[path] = "changed test"
                else:  # deleted/renamed test: cannot map, fail safe
                    return "full", self.test_files, {path: "unknown test"}
                continue
            data_keywords = next((kw for prefix, kw in DATA_KEYWORDS.items()
                                  if path.startswith(prefix)), None)
            if data_keywords is not None:
                hits = {t for t in self.test_files
                        if any(k in os.path.basename(t)
                               for k in data_keywords)}
                if not hits:
                    return "full", self.test_files, {path: "unmapped data"}
                selected.update(hits)
                reasons[path] = f"{len(hits)} data tests"
                continue
            if path.startswith(("retirement_sim/", "ui/", "tools/")) \
                    and path.endswith((".py", ".css", ".html", ".js")):
                hits = self.tests_for_source(path)
                if not hits:
                    return "full", self.test_files, {path: "no mapped tests"}
                selected.update(hits)
                reasons[path] = f"{len(hits)} mapped tests"
                continue
            return "full", self.test_files, {path: "unrecognised path"}
        if not selected:
            return "none", [], reasons
        return "selected", sorted(selected), reasons


def changed_files(base, head):
    """Changed paths base...head, or None if the diff cannot be read."""
    try:
        out = subprocess.run(
            ["git", "-C", ROOT, "diff", "--name-only", f"{base}...{head}"],
            capture_output=True, text=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return [line for line in out.stdout.splitlines() if line.strip()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="changed paths")
    parser.add_argument("--base", help="base SHA for git diff")
    parser.add_argument("--head", default="HEAD", help="head SHA")
    parser.add_argument("--full", action="store_true",
                        help="select the full suite (main pushes)")
    parser.add_argument("--shard", nargs=2, type=int, metavar=("I", "N"),
                        help="print only shard I of N (duration-balanced)")
    parser.add_argument("--tier", choices=("fast", "slow"), default="fast",
                        help="slow: only files with slow/integration tests")
    parser.add_argument("--plan", action="store_true",
                        help="print a JSON CI plan (mode, shard count, "
                             "whether the slow tier is needed) instead "
                             "of test files; used by the workflow plan job")
    parser.add_argument("--explain", action="store_true",
                        help="print mode and reasons to stderr")
    args = parser.parse_args(argv)

    selector = Selector()
    if args.full:
        mode, files, reasons = "full", selector.test_files, {"--full": "main"}
    elif args.base:
        changed = changed_files(args.base, args.head)
        if changed is None:
            mode, files, reasons = "full", selector.test_files, \
                {"<diff>": "unreadable, fail safe"}
        else:
            mode, files, reasons = selector.select(changed)
    else:
        mode, files, reasons = selector.select(args.paths)

    if args.plan:
        # CI plan: how many fast shards this selection warrants (target
        # ~7 min of weighted test time per shard, capped at the usual 6;
        # a one-file change gets one shard instead of six near-empty jobs
        # each paying checkout + dependency install), and whether any
        # selected file carries slow/integration tests. Docs-only plans
        # zero shards, so the workflow skips the test jobs entirely.
        shard_mod = _shard_module()
        abs_files = [os.path.join(ROOT, f) for f in files]
        weight = sum(shard_mod.file_weight(f) for f in abs_files)
        shards = 0 if not files else min(6, max(1, math.ceil(weight / 420)))
        print(json.dumps({
            "mode": mode,
            "files": len(files),
            "weight_seconds": round(weight),
            "shards": list(range(shards)),
            "shard_count": shards,
            "slow": bool(shard_mod.slow_files(abs_files)),
        }))
        if args.explain:
            print(f"mode={mode} files={len(files)} shards={shards}",
                  file=sys.stderr)
            for path, why in sorted(reasons.items()):
                print(f"  {path}: {why}", file=sys.stderr)
        return 0

    if args.tier == "slow" and files:
        slow = set(_shard_module().slow_files(
            [os.path.join(ROOT, f) for f in files]))
        files = [f for f in files if os.path.join(ROOT, f) in slow]
    if args.shard and files:
        index, count = args.shard
        if not 0 <= index < count:
            parser.error(f"shard index {index} out of range for {count}")
        abs_files = [os.path.join(ROOT, f) for f in files]
        weight = _shard_module().slow_weight if args.tier == "slow" \
            else _shard_module().file_weight
        files = [os.path.relpath(p, ROOT) for p in
                 _shard_module().shard_files(abs_files, index, count,
                                             weight=weight)]
    if args.explain:
        print(f"mode={mode} tier={args.tier} files={len(files)}",
              file=sys.stderr)
        for path, why in sorted(reasons.items()):
            print(f"  {path}: {why}", file=sys.stderr)
    for path in files:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
