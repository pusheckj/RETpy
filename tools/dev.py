#!/usr/bin/env python3
"""Standard developer commands for RETpy (cross-platform; Makefile wraps this).

Usage:
    python tools/dev.py check            # <30s: compile + ruff (if present) + smoke tests
    python tools/dev.py test-education   # education feature tests
    python tools/dev.py test-ui          # UI / layout / AppTest-lite tests
    python tools/dev.py test-engine      # financial engine tests
    python tools/dev.py test-tax         # tax tests + reference benchmarks
    python tools/dev.py test-integration # slow + integration tier
    python tools/dev.py test-full        # everything except opt-in e2e
    python tools/dev.py affected [ref]   # tests affected vs ref (default origin/main)

Extra args after `--` are passed to pytest. Exit code is pytest's.
No tests are silently skipped: each group lists its files before running,
and a group matching zero files is an error.
"""
from __future__ import annotations

import compileall
import fnmatch
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"

# Filename-pattern groups (tests/test_<name>.py). Patterns are explicit so
# selection is auditable; docs/TEST_SELECTION.md explains when to use each.
GROUPS: dict[str, list[str]] = {
    "test-education": ["education_*"],
    "test-tax": [
        "tax_*", "federal_tax_*", "state_tax_*", "ss_gains_taxability",
        "taxable_*", "docs_methodology_tax", "child_credit_*", "roth_*",
        "mega_backdoor", "rmd_*", "hsa_*", "aca_*", "healthcare_irmaa_*",
    ],
    "test-engine": [
        "simulation", "mc_*", "lifecycle_*", "withdrawal_*", "accumulation_*",
        "historical_*", "bond_tent_*", "conservation_*", "extra_principal_*",
        "mortgage_*", "pension*", "ss_payable", "early_access_*", "edge_cases",
        "accuracy_fixes", "coverage_gaps", "fix_engine", "qa_engine_*",
        "latent_defects_*", "remaining_gaps", "engine_control_wiring",
        "scenario*", "stress_*", "sweep_engine_*", "home_*", "debts",
        "childcare_cost", "family_childcare", "healthcare_validation",
        "healthcare_data", "budget_data", "place_costs_data",
    ],
    "test-ui": [
        "*_ui", "*_ui_*", "responsive_layout", "accessibility", "css_minify",
        "design_tokens", "top_card_layout", "collapsible_tiles",
        "mode_switch_sidebar", "welcome_routing", "chart_*", "theme_*",
        "privacy", "simple_finance", "checkup_from_planner", "guided_setup",
        "stale_sim_runner", "deferred_scan", "hosted_run_perf",
        "goal_levers*", "milestone*", "results_tiles_wording",
        "guardrail_*", "spending_dashboard", "net_worth_box", "print_summary",
        "export_page", "fix_ui-core", "fix_presentation", "ui_seam",
        "page_script", "show_chart", "slider_input", "widget_*",
        "profile_selectbox_echo", "b3_*", "b4_*", "autorun_once",
        "bg_extras", "cache_panel_hosted", "session_wake_runtime",
        "sim_runner_stability", "browser_compute_component", "file_reader",
        "device_store", "persist*",
    ],
}

SMOKE = [
    "tests/test_ci_affected_tests.py",
    "tests/test_education_content.py",
    "tests/test_tax_benchmarks_2026.py",
]
FAST_MARK = "not slow and not integration and not e2e"


def group_files(name: str) -> list[str]:
    files: set[str] = set()
    for pat in GROUPS[name]:
        for p in TESTS.glob("test_*.py"):
            if fnmatch.fnmatch(p.stem.removeprefix("test_"), pat):
                files.add(f"tests/{p.name}")
    return sorted(files)


def run_pytest(args: list[str]) -> int:
    cmd = [sys.executable, "-m", "pytest", "-q", *args]
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def check(extra: list[str]) -> int:
    ok = compileall.compile_dir(ROOT / "retirement_sim", quiet=1) and \
        compileall.compile_dir(ROOT / "ui", quiet=1, maxlevels=3)
    if not ok:
        print("compileall FAILED")
        return 1
    print("compile: ok")
    ruff = shutil.which("ruff")
    if ruff:
        rc = subprocess.call([ruff, "check", "retirement_sim", "ui", "tools", "tests"],
                             cwd=ROOT)
        if rc:
            return rc
    else:
        print("ruff not installed (pip install ruff==0.6.9) - lint skipped, NOT passed")
    return run_pytest([*SMOKE, "-m", FAST_MARK, *extra])


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    extra = rest[rest.index("--") + 1:] if "--" in rest else []
    if cmd == "check":
        return check(extra)
    if cmd in GROUPS:
        files = group_files(cmd)
        if not files:
            print(f"{cmd}: matched zero test files - refusing to pass silently")
            return 2
        print(f"{cmd}: {len(files)} files")
        return run_pytest([*files, "-m", FAST_MARK, *extra])
    if cmd == "test-integration":
        return run_pytest(["tests/", "-m", "slow or integration", *extra])
    if cmd == "test-full":
        return run_pytest(["tests/", "-m", "not e2e", *extra])
    if cmd == "affected":
        ref = rest[0] if rest and not rest[0].startswith("-") else "origin/main"
        sys.path.insert(0, str(ROOT / "tools"))
        import ci_affected_tests as sel  # noqa: PLC0415
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", f"{ref}...HEAD"], cwd=ROOT, text=True
        ).splitlines()
        mode, files, _reasons = sel.Selector().select(changed)
        print(f"affected vs {ref}: mode={mode}")
        if not files:
            print("affected: no tests selected (docs-only change?)")
            return 0
        print(f"affected vs {ref}: {len(files)} files")
        return run_pytest([*files, "-m", FAST_MARK, *extra])
    print(f"unknown command: {cmd}\n{__doc__}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
