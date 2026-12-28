"""Performance KPI harness for RETpy (efficiency work, Dec 2026).

Measures, with fixed inputs and cold caches:
  startup_import_s     import ui.utils.sim_runner + education dashboard
  primary_500_s        plan_primary_analysis(500 sims) executed on server
  age_scan_s           plan_age_scan (51 ages, early-stop) executed on server
  full_plan_s          plan_full_analysis(500) with $1-different spending
  learn_render_s       Learn dashboard AppTest first run (topic 8, seeded)
  learn_rerun_s        same AppTest second run (Streamlit rerun cost)
  payload_*_bytes      plan job JSON, primary result pickle, static assets
  browser_calls        calls the visitor's browser would run (phone heat)

Usage: python tools/perf_kpi.py [--out baseline.json] [--sims 500] [--skip-full]
Append-only history: each run prints one JSON object; keep them in a .jsonl
to plot KPI vs time since kickoff.
"""
import argparse
import json
import os
import pickle
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui"))

OVERRIDES = {
    "YOUR_AGE": 45, "PARTNER_AGE": 43, "YOUR_401K": 400_000,
    "YOUR_ROTH_IRA": 100_000, "YOUR_BROKERAGE": 150_000, "YOUR_CASH": 50_000,
    "HOME_VALUE": 600_000, "MORTGAGE_BALANCE": 200_000,
    "YOUR_SS_MONTHLY_FRA": 2_500, "CURRENT_ANNUAL_EXPENSES": 72_000,
    "STOCK_ALLOCATION": 0.7, "EXPECTED_INFLATION": 0.03, "PLAN_UNTIL_AGE": 95,
}
LEARN_OVERRIDES = {**OVERRIDES, "YOUR_AGE": 67, "YOUR_ROTH_IRA": 200_000,
                   "YOUR_PENSION_MONTHLY": 1_000}


def timed(fn):
    t0 = time.perf_counter()
    out = fn()
    return out, round(time.perf_counter() - t0, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--sims", type=int, default=500)
    ap.add_argument("--skip-full", action="store_true")
    args = ap.parse_args()
    os.environ.setdefault("RETIREMENT_SIM_CACHE_DIR",
                          tempfile.mkdtemp(prefix="retpy-kpi-cache-"))
    kpi = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "sims": args.sims}
    try:
        kpi["git"] = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            text=True).strip()
    except Exception:
        kpi["git"] = None

    def _import():
        from utils import sim_runner  # noqa
        from education import dashboard  # noqa
    _, kpi["startup_import_s"] = timed(_import)
    from utils import sim_runner as sr

    plan = sr.plan_primary_analysis(dict(OVERRIDES), args.sims, 55)
    kpi["primary_calls"] = len(plan.job["calls"]) if plan.job else 0
    kpi["browser_calls_primary"] = kpi["primary_calls"] - len(plan.local)
    if plan.job:
        kpi["payload_job_json_bytes"] = len(json.dumps(plan.job, default=str))
    result, kpi["primary_500_s"] = timed(lambda: sr.execute_plan(plan))
    kpi["primary_success_rate"] = (result.get("primary_result") or {}).get("success_rate")
    kpi["payload_result_pickle_bytes"] = len(pickle.dumps(result))

    scan = sr.plan_age_scan(dict(OVERRIDES), args.sims, 55,
                            primary_success_rate=kpi["primary_success_rate"])
    kpi["scan_calls"] = len(scan.job["calls"]) if scan.job else 0
    kpi["browser_calls_scan"] = kpi["scan_calls"] - len(scan.local)
    _, kpi["age_scan_s"] = timed(lambda: sr.execute_plan(scan))

    if not args.skip_full:
        ov2 = {**OVERRIDES, "CURRENT_ANNUAL_EXPENSES": 72_001}
        full = sr.plan_full_analysis(ov2, args.sims, 55)
        kpi["full_calls"] = len(full.job["calls"]) if full.job else 0
        _, kpi["full_plan_s"] = timed(lambda: sr.execute_plan(full))

    from streamlit.testing.v1 import AppTest
    script = ("import sys; sys.path.insert(0, 'ui')\n"
              "from education.dashboard import render_dashboard\nrender_dashboard()\n")
    at = AppTest.from_string(script)
    at.session_state["user_overrides"] = dict(LEARN_OVERRIDES)
    at.session_state["education-subject"] = "Investing"
    at.session_state["education-topic"] = "8. Sequence-of-returns risk"
    _, kpi["learn_render_s"] = timed(lambda: at.run(timeout=180))
    assert not at.exception, at.exception
    kpi["learn_elements"] = sum(len(getattr(at, a, []) or []) for a in
                                ("markdown", "number_input", "slider", "button",
                                 "selectbox", "radio", "metric", "dataframe"))
    _, kpi["learn_rerun_s"] = timed(lambda: at.run(timeout=180))
    assert not at.exception, at.exception

    static = [ROOT / "ui/app.py", *sorted((ROOT / "ui/styles").glob("*.css")),
              *sorted((ROOT / "ui/components/browser_compute").rglob("*"))]
    kpi["payload_static_bytes"] = sum(p.stat().st_size for p in static if p.is_file())
    kpi["payload_css_bytes"] = sum(p.stat().st_size
                                   for p in (ROOT / "ui/styles").glob("*.css"))
    print(json.dumps(kpi, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(kpi, indent=2) + "\n")
    return kpi


if __name__ == "__main__":
    main()
