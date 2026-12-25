"""Split the test files into CI shards (one fresh pytest process per shard).

Usage: python tools/ci_test_shard.py [--slow] <shard-index> <shard-count>

Without ``--slow``: the fast tier's files. With it: only the files that
contain slow/integration-marked tests, balanced by SLOW_WEIGHTS, so the
slow+integration tier can be sharded the same way instead of running as
one job that also collects all ~160 test files to run ~40 tests. (The
workflow still runs it as one job; adopting ``--slow`` there is a
workflow change.)

Prints the shard's test files, one per line. Files are assigned greedily by
estimated duration (heaviest first, each to the currently lightest shard),
which is deterministic for a given checkout. Sharding by file -- rather than
pytest-xdist -- gives each shard a fresh process, so process-global state
(config module, caches, Streamlit Runtime) cannot leak between shards.

Why not balance by file size (the previous scheme)? Measured CI durations
(2026-12-20 runs) showed size is a poor proxy: one shard held
test_persist.py (~950s of full-app AppTest runs), test_mc_jobs.py (~320s),
test_results_tiles_wording.py (~170s) and test_fi_number.py (~110s) at once
and hit the 30-minute job cap, while another shard finished in ~10 minutes.
The weights below are those measured per-file seconds for the heavy files
(fast tier only: integration/slow-marked tests in a file do not count);
everything else is estimated from size plus a charge per AppTest entry
point, since a full-app AppTest run costs minutes at production simulation
counts while a component-level one costs seconds. Update a weight when a
file's measured duration changes materially -- the slowest-tests annotation
each CI run emits is the source.
"""
import glob
import os
import re
import sys

# Measured fast-tier seconds per file (GitHub Actions, 2026-12-20).
WEIGHTS = {
    "test_persist.py": 120,               # unit/fake-session only since the AppTest split below
    # Restore autorun AppTests, split three ways 2026-12-24: at 4 shards the
    # estimated 25.7m/shard still timed shard 0 out twice on PR #18 (weights
    # understated post-validation sim cost), so CI now runs 6 fast shards.
    "test_persist_apptest.py": 380,
    "test_persist_apptest_b.py": 520,   # shard 2 cancelled at 30m 2026-12-25; was 380
    "test_persist_apptest_c.py": 380,
    "test_persist_tiles.py": 300,       # same shard-2 timeout; was 180         # view/tile tests; income-tile AppTest split out below
    "test_persist_income_tile.py": 420,   # one full-app restore+autorun run (309s on a slow VM)
    "test_education_ux.py": 60,           # dashboard/lesson AppTests (no simulation)
    "test_education_integration.py": 60,  # Learn-mode AppTests (no simulation)
    "test_education_sandbox_panel.py": 60,  # dashboard/panel AppTests (no simulation)
    "test_education_profile_context.py": 20,
    "test_education_content2.py": 20,
    "test_deferred_scan.py": 60,
    "test_mc_jobs.py": 220,  # est. after tiny-plan hand-off tests (was 320); re-measure
    "test_results_tiles_wording.py": 210,  # two sweep tests measured ~97s + ~92s
    "test_fi_number.py": 170,           # was 110
    "test_assumption_presets_ui.py": 60,  # planner AppTest is integration now
    "test_autorun_once.py": 30,           # stopped-run AppTest is integration now
    "test_mode_switch_sidebar.py": 220,  # planner-radios test measured 212s
    "test_collapsible_tiles.py": 200,
    "test_debts_ui.py": 120,
    "test_top_card_layout.py": 210,       # cold planner draw 168.8s pre-validation, +25% sim cost
    "test_freedom_milestones_section.py": 70,
    "test_bg_extras.py": 20,              # lifecycle tests are tiny-plan unit tests now
    "test_welcome_routing.py": 20,        # welcome screen only, no simulation
    "test_theme_persistence.py": 80,  # dark-mode test measured 71.1s/79.2s in CI
    "test_guided_setup.py": 40,
    "test_r2_debts_flows.py": 60,     # check-up trip test: 20.2s one run, >120s a run the next
    "test_privacy.py": 150,
    "test_widget_default_race.py": 150,
    "test_stable_slots.py": 120,
    "test_page_script.py": 180,         # cold planner AppTest; was 60
    "test_profile_selectbox_echo.py": 60,
    "test_investments_section.py": 150,   # planner sidebar test measured 200.6s total in CI (slow runner)
    "test_consistent_numbers.py": 80,
    "test_ui_seam.py": 60,
}

# Estimated slow+integration seconds per file. Only files with a slow or
# integration marker appear here. Anchored where a duration is recorded in
# the test itself (autorun, assumption-presets UI); the rest are estimates
# from simulation counts, to be replaced by the slowest-tests annotation
# after the first sharded run. The tier as one job measured 42 minutes
# (2026-12-21, near its 45-minute cap) while fast shards take ~23.
SLOW_WEIGHTS = {
    "test_bg_extras.py": 600,             # real FI/SWR equality + real pool + 3 planner AppTests
    "test_autorun_once.py": 220,          # recorded ~200-225s in CI
    "test_assumption_presets_ui.py": 170,  # recorded ~170s in CI
    "test_ui_seam.py": 240,
    "test_engine_control_wiring.py": 240,  # 4 slow full analyses
    "test_lifecycle_events.py": 180,      # 2,000-simulation baseline
    "test_assumption_presets.py": 120,
    "test_derived_wiring.py": 90,
    "test_session_wake_runtime.py": 90,
    "test_sim_runner_stability.py": 90,
    "test_rmd_attribution.py": 30,
    "test_mortgage_paydown.py": 15,
}

_SLOW_MARKER = re.compile(r"mark\.(?:slow|integration)\b")
_FULL_APP = re.compile(r"AppTest\.from_file\((?:APP|os\.path\.join\([^)]*app\.py)")


def file_weight(path):
    """Estimated fast-tier seconds for one test file."""
    known = WEIGHTS.get(os.path.basename(path))
    if known is not None:
        return known
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            source = fh.read()
    except OSError:
        source = ""
    return (5 + os.path.getsize(path) / 3000
            + 120 * len(_FULL_APP.findall(source))
            + 25 * source.count("AppTest.from_function"))


def slow_weight(path):
    """Estimated slow+integration seconds for one test file."""
    return SLOW_WEIGHTS.get(os.path.basename(path), 60)


def slow_files(files):
    """The files containing at least one slow/integration-marked test."""
    out = []
    for path in files:
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                if _SLOW_MARKER.search(fh.read()):
                    out.append(path)
        except OSError:
            continue
    return out


def shard_files(files, index, count, weight=file_weight):
    """The files belonging to shard ``index`` of ``count`` (duration-balanced)."""
    shards = [[] for _ in range(count)]
    loads = [0.0] * count
    for path in sorted(files, key=lambda p: (-weight(p), p)):
        lightest = min(range(count), key=lambda i: (loads[i], i))
        shards[lightest].append(path)
        loads[lightest] += weight(path)
    return sorted(shards[index])


def main(argv):
    args = [a for a in argv[1:] if a != "--slow"]
    slow = "--slow" in argv[1:]
    if len(args) != 2:
        raise SystemExit("usage: ci_test_shard.py [--slow] <shard-index> <shard-count>")
    index, count = int(args[0]), int(args[1])
    if not 0 <= index < count:
        raise SystemExit(f"shard index {index} out of range for {count} shards")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = glob.glob(os.path.join(root, "tests", "test_*.py"))
    if slow:
        files = shard_files(slow_files(files), index, count, weight=slow_weight)
    else:
        files = shard_files(files, index, count)
    for path in files:
        print(os.path.relpath(path, root))


if __name__ == "__main__":
    main(sys.argv)
