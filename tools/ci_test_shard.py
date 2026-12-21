"""Split the test files into CI shards (one fresh pytest process per shard).

Usage: python tools/ci_test_shard.py <shard-index> <shard-count>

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
    "test_persist.py": 830,               # restore autorun 310-356s + owner tests back in fast tier (~450s)
    "test_mc_jobs.py": 320,
    "test_results_tiles_wording.py": 210,  # two sweep tests measured ~97s + ~92s
    "test_fi_number.py": 110,
    "test_assumption_presets_ui.py": 60,  # planner AppTest is integration now
    "test_autorun_once.py": 30,           # stopped-run AppTest is integration now
    "test_mode_switch_sidebar.py": 220,  # planner-radios test measured 212s
    "test_collapsible_tiles.py": 200,
    "test_debts_ui.py": 120,
    "test_top_card_layout.py": 170,       # cold planner draw measured 168.8s total
    "test_freedom_milestones_section.py": 70,
    "test_bg_extras.py": 40,              # most of the file is integration tier
    "test_welcome_routing.py": 20,        # welcome screen only, no simulation
    "test_theme_persistence.py": 80,  # dark-mode test measured 71.1s/79.2s in CI
    "test_guided_setup.py": 40,
    "test_r2_debts_flows.py": 60,     # check-up trip test: 20.2s one run, >120s a run the next
    "test_privacy.py": 150,
    "test_widget_default_race.py": 150,
    "test_stable_slots.py": 120,
    "test_page_script.py": 60,
    "test_profile_selectbox_echo.py": 60,
    "test_investments_section.py": 150,   # planner sidebar test measured 200.6s total in CI (slow runner)
    "test_consistent_numbers.py": 80,
    "test_ui_seam.py": 60,
}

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


def shard_files(files, index, count):
    """The files belonging to shard ``index`` of ``count`` (duration-balanced)."""
    shards = [[] for _ in range(count)]
    loads = [0.0] * count
    for path in sorted(files, key=lambda p: (-file_weight(p), p)):
        lightest = min(range(count), key=lambda i: (loads[i], i))
        shards[lightest].append(path)
        loads[lightest] += file_weight(path)
    return sorted(shards[index])


def main(argv):
    index, count = int(argv[1]), int(argv[2])
    if not 0 <= index < count:
        raise SystemExit(f"shard index {index} out of range for {count} shards")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = glob.glob(os.path.join(root, "tests", "test_*.py"))
    for path in shard_files(files, index, count):
        print(os.path.relpath(path, root))


if __name__ == "__main__":
    main(sys.argv)
