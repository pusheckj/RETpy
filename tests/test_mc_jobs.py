"""Simulation batches that can run on the server or in the visitor's browser:
retirement_sim/mc_jobs.py (the shared work unit), sim_runner plans, and
utils/browser_compute.py (hand-off, validation, server takeover)."""
import json
import math
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim import mc_jobs  # noqa: E402
from utils import browser_compute as bc  # noqa: E402
from utils import sim_runner as sr  # noqa: E402

# A plan that names its household (ages) is filled in like the side panel's (config_builder.
# sidebar_defaults): rent, living costs, Auto-allocate. The pay and rent are chosen so the
# success rate at 50 sits mid-range, where a small input change can move it both ways.
SINGLE = {"YOUR_AGE": 30, "PARTNER_AGE": 0, "FILING_STATUS": "Single", "YOUR_BASE_SALARY": 130_000,
          "YOUR_401K": 40_000, "YOUR_CASH": 20_000, "TARGET_RETIREMENT_AGE": 55,
          "SPEND_RENT_MONTHLY": 500}


@pytest.fixture(autouse=True)
def _no_disk_cache(monkeypatch):
    monkeypatch.setattr(sr, "_disk", lambda: None)
    sr.clear_cache(include_disk=False)
    yield
    sr.clear_cache(include_disk=False)


# ---------------------------------------------------------------- codec + config state

def test_codec_round_trips_what_json_cannot_hold():
    obj = {"t": (1, 2.5, "x"), 3: "int key", (1, 2): [np.float64(1.5), np.int64(7)],
           "inf": float("inf"), "neg": float("-inf"), "$dollar": True, "arr": np.array([1.0, 2.0])}
    back = mc_jobs.loads(mc_jobs.dumps(obj))
    assert back["t"] == (1, 2.5, "x") and back[3] == "int key" and back[(1, 2)] == [1.5, 7]
    assert back["inf"] == math.inf and back["neg"] == -math.inf and back["$dollar"] is True
    assert back["arr"] == [1.0, 2.0]
    assert math.isnan(mc_jobs.loads(mc_jobs.dumps(float("nan"))))
    json.loads(mc_jobs.dumps(obj))                      # strict JSON: no bare Infinity/NaN


def test_config_state_restores_everything():
    before = mc_jobs.snapshot()
    with mc_jobs.config_state({"YOUR_AGE": 77, "BRAND_NEW_KEY": 1}):
        assert cfg.YOUR_AGE == 77 and cfg.BRAND_NEW_KEY == 1
    assert mc_jobs.snapshot() == before and not hasattr(cfg, "BRAND_NEW_KEY")
    assert mc_jobs.diff({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 4}) == {"b": 3, "c": 4}


# ---------------------------------------------------------------- early-stopping age scan

def test_scan_stops_early_only_far_from_the_target():
    orig = sr._apply_overrides(sr.build_config_overrides(SINGLE))
    try:
        hopeless = mc_jobs.scan_age(31, 200, 1, 0.80)          # retire next year: plainly fails
        assert hopeless["n"] < 200 and hopeless["successes"] / hopeless["n"] < 0.5
        again = mc_jobs.scan_age(31, 200, 1, 0.80)
        assert again == hopeless                                 # deterministic
        # near the target nothing stops: same as running every simulation
        near = mc_jobs.scan_age(31, 200, 1, hopeless["successes"] / hopeless["n"])
        assert near["n"] == 200
    finally:
        sr._restore_overrides(orig)


# ---------------------------------------------------------------- server == browser

_CHILD = r'''
import sys, json
sys.path.insert(0, sys.argv[1])
from retirement_sim import mc_jobs
job = sys.stdin.read()
n = mc_jobs.browser_load("j", job)
print(json.dumps([mc_jobs.browser_run("j", i) for i in range(n)]))
'''


def test_a_fresh_interpreter_with_only_the_job_matches_the_server():
    """What the browser does: start from config defaults, apply the job's plain
    data snapshot, run the calls. Must equal the server, bit for bit."""
    ov = {**SINGLE, "HOME_VALUE": 400_000, "MORTGAGE_BALANCE": 250_000, "MORTGAGE_MONTHLY": 2_000,
          "MORTGAGE_YEARS_REMAINING": 25, "HOUSE_MOVE_ENABLED": True,
          "YOUR_401K_CONTRIBUTION": 5_000}      # stated, so the extra payment is the only change
    plan = sr.plan_mortgage_paydown(ov, 40, 55, extra_grid=[0, 12_000])
    assert plan.job["patches"][1] == {"EXTRA_MORTGAGE_PAYMENT_ANNUAL": 12_000.0}
    server = [mc_jobs.dumps(r) for r in sr.run_plan_calls(plan)]
    out = subprocess.run([sys.executable, "-c", _CHILD, _ROOT], input=mc_jobs.dumps(plan.job),
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == server


def test_a_fresh_interpreter_matches_the_server_with_three_children():
    """Children travel as a plain list in the config snapshot: three of them,
    one with college funding (its own 529), plus a younger partner whose
    plan-until age lengthens the plan."""
    kid = {"leaves_home_age": 18, "college_annual_cost": 30_000, "college_years": 4,
           "college_funding_pct": 0.0}
    ov = {**SINGLE, "PARTNER_AGE": 24, "FILING_STATUS": "Married filing jointly",
          "CHILDREN": [{**kid, "years_until_birth": -4, "monthly_cost": 1_200,
                        "college_funding_pct": 0.5},
                       {**kid, "years_until_birth": 1, "monthly_cost": 900},
                       {**kid, "years_until_birth": 4, "monthly_cost": 900}],
          "HOME_VALUE": 400_000, "MORTGAGE_BALANCE": 250_000, "MORTGAGE_MONTHLY": 2_000,
          "MORTGAGE_YEARS_REMAINING": 25}
    plan = sr.plan_mortgage_paydown(ov, 40, 55, extra_grid=[0, 12_000])
    assert len(plan.job["base"]["CHILDREN"]) == 3
    server = [mc_jobs.dumps(r) for r in sr.run_plan_calls(plan)]
    out = subprocess.run([sys.executable, "-c", _CHILD, _ROOT], input=mc_jobs.dumps(plan.job),
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == server


def test_a_two_move_housing_timeline_matches_the_server():
    """HOME_EVENTS (a list of dicts) is plain data: a renter who buys at 35 and
    sells to rent at 70 runs identically in a fresh interpreter."""
    ov = {**SINGLE, "SPEND_RENT_MONTHLY": 1_800, "HOME_EVENTS": [
        {"age": 35, "action": "buy", "price": 400_000, "down_pct": 0.2, "rate": 0.06,
         "years": 30, "costs": 10_000},
        {"age": 70, "action": "sell_rent", "rent": 2_200, "costs": 5_000}]}
    plan = sr.plan_mortgage_paydown(ov, 40, 55, extra_grid=[0, 12_000])
    assert plan.job["base"]["HOME_EVENTS"] == ov["HOME_EVENTS"]
    server = [mc_jobs.dumps(r) for r in sr.run_plan_calls(plan)]
    out = subprocess.run([sys.executable, "-c", _CHILD, _ROOT], input=mc_jobs.dumps(plan.job),
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == server


def test_split_plan_equals_the_all_server_run():
    plan = sr.plan_full_analysis(SINGLE, 120, 55)
    assert plan.local and all(plan.job["calls"][i][0] == "batch" for i in plan.local)
    whole = sr.execute_plan(sr.plan_full_analysis(SINGLE, 120, 55, (25, 76, 1)))
    sr.clear_cache(include_disk=False)
    plan = sr.plan_full_analysis(SINGLE, 120, 55)
    results = [None] * len(plan.job["calls"])
    for i, r in zip(plan.local, sr.run_plan_calls(plan, list(plan.local))):
        results[i] = r
    remote = [i for i in range(len(results)) if results[i] is None]
    with mc_jobs.config_state(mc_jobs.snapshot()):        # browser_run sets config globally
        mc_jobs.browser_load("t", mc_jobs.dumps(plan.job))
        for i in remote:
            results[i] = mc_jobs.loads(mc_jobs.browser_run("t", i))
    split = sr.finish_plan(plan, results)
    assert split["success_rate_by_age"] == whole["success_rate_by_age"]
    assert split["earliest_retirement_age"] == whole["earliest_retirement_age"]
    assert split["primary_result"]["success_rate"] == whole["primary_result"]["success_rate"]


def test_no_mortgage_means_no_paydown_sweep():
    plan = sr.plan_mortgage_paydown(SINGLE, 2000, 55)
    assert plan.result is not None and plan.result["no_mortgage"] and plan.result["curve"] == []


# ---------------------------------------------------------------- hand-off rules

class _St:
    def __init__(self):
        self.session_state = {}


@pytest.fixture
def fake_st(monkeypatch):
    monkeypatch.setenv("RETIREMENT_SIM_BROWSER_COMPUTE", "1")
    return _St()


def _browser_reply(job):
    """What the component would post for ``job``."""
    with mc_jobs.config_state(mc_jobs.snapshot()):
        n = mc_jobs.browser_load(job["id"], job["payload"])
        texts = [mc_jobs.browser_run(job["id"], i) for i in range(n)]
    return "[" + ",".join(texts) + "]"


def _submit(st, ov=SINGLE, n=60):
    sr.clear_cache(include_disk=False)              # a fresh job each time, not a cache hit
    got = {}
    plan = sr.plan_networth_analysis(ov, n_simulations=n)
    bc.submit(st, "fi", plan, lambda r: got.setdefault("result", r))
    return got, bc.pending(st, "fi")[0]


def _tiny_plan():
    """2 calls x 2 paths, for hand-off tests that assert protocol, not FI.

    ``_submit``'s real FI plan runs 16 x 300 paths despite ``n=60`` (the
    ``max(300, ...)`` floor), and the bad-reply / error tests execute it
    two or three times each (browser reply serially, then server takeover).
    The real FI hand-off stays covered by
    ``test_result_is_taken_once_and_matches_the_server``.
    """
    # 2 calls < _PARALLEL_MIN_TASKS, so no real pool spins up for these.
    calls = [["mc", -1, [55, 2, mc_jobs.PATH_SEED + 2 * i]] for i in range(2)]
    original = sr._apply_overrides(sr.build_config_overrides(SINGLE))
    try:
        base = mc_jobs.snapshot()
    finally:
        sr._restore_overrides(original)
    job = {"base": base, "patches": [], "calls": calls}
    return sr.Plan("fi", ("tiny", "fi"), dict(SINGLE), job,
                   finish=lambda results: {"rates": [r["success_rate"] for r in results]})


def _submit_tiny(st):
    got = {}
    bc.submit(st, "fi", _tiny_plan(), lambda r: got.setdefault("result", r))
    return got, bc.pending(st, "fi")[0]


def test_result_is_taken_once_and_matches_the_server(fake_st):
    got, job = _submit(fake_st)
    msg = {"type": "result", "id": job["id"], "results": _browser_reply(job), "boot": "b1", "seq": 1}
    assert bc._receive(fake_st, msg) is True and not bc.pending(fake_st)
    assert bc._receive(fake_st, msg) is False                     # Streamlit re-delivers: ignored
    assert fake_st.session_state[bc.STATE]["ack"] == {"boot": "b1", "seq": 1}
    sr.clear_cache(include_disk=False)
    assert got["result"] == sr.run_networth_analysis(SINGLE, n_simulations=60)


def test_bad_reply_makes_the_server_do_it(fake_st):
    got, job = _submit_tiny(fake_st)
    forged = json.loads(_browser_reply(job))
    forged[0] = json.dumps({"success_rate": 7.0})                 # impossible rate
    msg = {"type": "result", "id": job["id"], "results": "[" + ",".join(
        f if isinstance(f, str) else json.dumps(f) for f in forged) + "]", "boot": "b", "seq": 1}
    assert bc._receive(fake_st, msg) is True
    assert all(0.0 <= rate <= 1.0 for rate in got["result"]["rates"])
    got2, job2 = _submit_tiny(fake_st)
    bc._receive(fake_st, {"type": "result", "id": job2["id"], "results": "not json", "boot": "b", "seq": 2})
    assert "result" in got2 and not bc.pending(fake_st)


def test_error_and_unavailable_hand_work_back(fake_st, monkeypatch):
    got, job = _submit_tiny(fake_st)
    bc._receive(fake_st, {"type": "error", "id": job["id"], "reason": "boom", "boot": "b", "seq": 1})
    assert "result" in got
    got, job = _submit_tiny(fake_st)
    bc._receive(fake_st, {"type": "status", "state": "unavailable", "reason": "no wasm", "boot": "b", "seq": 2})
    assert not bc.usable(fake_st) and bc.overdue(fake_st) == [job]
    assert bc.take_over_one(fake_st) and "result" in got and not bc.pending(fake_st)


def test_mobile_browser_is_not_usable_unless_allowed(fake_st, monkeypatch):
    monkeypatch.delenv("RETIREMENT_SIM_BROWSER_COMPUTE_MOBILE", raising=False)
    bc._receive(fake_st, {"type": "status", "state": "loading", "has_files": True,
                          "mobile": True, "boot": "b", "seq": 1})
    assert not bc.usable(fake_st) and not bc.ready(fake_st)
    monkeypatch.setenv("RETIREMENT_SIM_BROWSER_COMPUTE_MOBILE", "1")
    assert bc.usable(fake_st)


def test_browser_result_is_cached_for_the_session_only(fake_st):
    got, job = _submit_tiny(fake_st)
    bc._receive(fake_st, {"type": "result", "id": job["id"],
                          "results": _browser_reply(job), "boot": "b", "seq": 1})
    assert "result" in got and not bc.pending(fake_st)
    # Same inputs again: answered from the session cache, no new browser job,
    # and mutating the first result cannot poison the cached copy.
    got["result"]["rates"][0] = 9.9
    got2 = {}
    bc.submit(fake_st, "fi", _tiny_plan(), lambda r: got2.setdefault("result", r))
    assert not bc.pending(fake_st)
    assert got2["result"]["rates"][0] != 9.9
    # A different session recomputes: untrusted results never cross sessions.
    other = _St()
    bc.submit(other, "fi", _tiny_plan(), lambda r: None)
    assert bc.pending(other, "fi")


def test_unavailable_followup_reroutes_to_the_pool(fake_st, monkeypatch):
    submitted = {}

    class _Handle:
        dropped = False

    def fake_submit(plan, generation=0, executor=None, on_done=None):
        submitted["plan"] = plan
        return _Handle()

    monkeypatch.setattr(sr, "bg_extras_enabled", lambda: True)
    monkeypatch.setattr(sr, "submit_plan_bg", fake_submit)
    got, job = _submit_tiny(fake_st)
    bc._receive(fake_st, {"type": "error", "id": job["id"], "boot": "b", "seq": 1,
                          "reason": "browser compute unavailable: mobile device"})
    assert "result" not in got and not bc.pending(fake_st)   # not run inline
    kind, _handle, store = fake_st.session_state["_extras_bg"][0]
    assert kind == "fi" and submitted["plan"] is job["plan"]
    store({"rates": [0.5]})                                  # drain delivers via on_done
    assert got["result"] == {"rates": [0.5]}


def test_job_payload_is_sent_once_per_boot(fake_st, monkeypatch):
    import contextlib
    calls = []
    monkeypatch.setattr(bc, "_component", lambda: lambda **kw: calls.append(kw))
    fake_st.container = lambda key=None: contextlib.nullcontext()
    _got, job = _submit_tiny(fake_st)
    bc.render(fake_st)
    bc.render(fake_st)                       # rerun while it computes
    assert calls[0]["jobs"][0]["json"] == job["payload"]
    assert calls[1]["jobs"][0]["json"] is None
    assert calls[0]["allow_mobile"] is False
    # Component remounts (new boot): payloads go out again.
    bc._receive(fake_st, {"type": "status", "state": "loading", "has_files": True,
                          "boot": "new-boot", "seq": 1})
    bc.render(fake_st)
    assert calls[2]["jobs"][0]["json"] == job["payload"]


def test_deadline_and_silent_component(fake_st, monkeypatch):
    got, job = _submit_tiny(fake_st)
    assert bc.overdue(fake_st) == []
    job["submitted"] -= bc.DEADLINE_EXTRA_S + 1
    assert bc.overdue(fake_st) == [job]
    s = fake_st.session_state[bc.STATE]
    s["seen"] = time.time() - bc.SILENT_COMPONENT_S - 1           # never heard from the browser
    assert not bc.usable(fake_st)


def test_disabled_locally_by_default(monkeypatch):
    monkeypatch.delenv("RETIREMENT_SIM_BROWSER_COMPUTE", raising=False)
    monkeypatch.delenv("RETIREMENT_SIM_HOSTED", raising=False)
    monkeypatch.setattr(bc, "is_hosted", lambda: False)
    assert not bc.enabled()
    monkeypatch.setattr(bc, "is_hosted", lambda: True)
    assert bc.enabled()
    monkeypatch.setenv("RETIREMENT_SIM_BROWSER_COMPUTE", "0")
    assert not bc.enabled()


def test_engine_bundle_is_the_engine_package():
    eng = bc.engine()
    assert set(eng["files"]) >= {"retirement_sim/__init__.py", "retirement_sim/config.py",
                                 "retirement_sim/account_simulation.py", "retirement_sim/mc_jobs.py",
                                 "retirement_sim/mc_parallel.py"}
    assert len(eng["hash"]) == 16


def test_a_job_submitted_after_drawing_asks_for_a_rerun(fake_st):
    assert not bc.unsent(fake_st)
    _submit_tiny(fake_st)
    assert bc.unsent(fake_st)            # app.main reruns so the component gets the job


def test_main_result_only_waits_for_a_ready_browser(fake_st):
    assert bc.usable(fake_st) and not bc.ready(fake_st)           # nothing heard yet: not ready
    bc._receive(fake_st, {"type": "status", "state": "loading", "has_files": True, "boot": "b", "seq": 1})
    assert bc.usable(fake_st) and not bc.ready(fake_st)           # extras may queue; main runs here
    bc._receive(fake_st, {"type": "status", "state": "ready", "engine": "x", "boot": "b", "seq": 2})
    assert bc.ready(fake_st)


def test_curve_uses_the_main_run_at_the_target_age():
    """The earliest age and the headline success rate come from one estimate at
    the target age, so they can't contradict each other."""
    r = sr.execute_plan(sr.plan_full_analysis(SINGLE, 160, 55))
    assert r["success_rate_by_age"][55] == r["primary_result"]["success_rate"]
    target = r["config_snapshot"]["TARGET_SUCCESS_RATE"]
    if r["primary_result"]["success_rate"] < target:
        assert r["earliest_retirement_age"] is None or r["earliest_retirement_age"] != 55


# ---------------------------------------------------------------- one seed per path

def test_a_path_does_not_depend_on_the_paths_before_it():
    """Path i of a batch is seeded seed + i: the last six paths of a 12-path
    batch are exactly a 6-path batch that starts six seeds later."""
    from retirement_sim import mc_parallel
    orig = sr._apply_overrides(sr.build_config_overrides(SINGLE))
    try:
        whole = mc_parallel.sim_task((60, 12, 0, 500))
        tail = mc_parallel.sim_task((60, 6, 0, 506))
    finally:
        sr._restore_overrides(orig)
    assert all(tail["finals"]) and whole["finals"][6:] == tail["finals"]


def test_results_do_not_depend_on_how_the_run_is_split(monkeypatch):
    """Split into 3 chunks or 8, the target-age run simulates the same paths,
    keeps the same ones for the charts, and gives the same numbers."""
    runs = {}
    for chunks in (3, 8):
        monkeypatch.setattr(sr, "_PRIMARY_CHUNKS", chunks)
        sr.clear_cache(include_disk=False)
        plan = sr.plan_full_analysis(SINGLE, 120, 55, (55, 56, 1))
        assert sum(c[0] == "batch" for c in plan.job["calls"]) == chunks
        runs[chunks] = sr.execute_plan(plan)["primary_result"]
    for key in ("success_rate", "median_final", "p10_final", "p90_final",
                "median_trajectory", "sample_paths", "withdrawals_by_year"):
        assert runs[3][key] == runs[8][key], key


def test_a_tiny_spending_change_moves_the_success_rate_a_little():
    """$200 a year more spending can only tip the few paths that were on the
    edge. With one random stream per chunk it reshuffled every later path and
    the rate jumped by points."""
    def rate(extra):
        sr.clear_cache(include_disk=False)
        ov = {**SINGLE, "SPEND_OTHER_MONTHLY": 300 + extra / 12}
        return sr.execute_plan(sr.plan_full_analysis(ov, 300, 50, (50, 51, 1)))[
            "primary_result"]["success_rate"]
    rates = [rate(200 * k) for k in range(4)]
    assert 0.05 < rates[0] < 0.95                       # a rate that can move both ways
    assert max(abs(b - a) for a, b in zip(rates, rates[1:])) <= 0.01 + 1e-9, rates
