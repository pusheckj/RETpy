"""Shared test helpers.

Tests never read your private "My situation" profile: it lives outside the repo
(~/.config/retirement-sim/my_profile.json) and a clean checkout has none.
Profile-driven tests use the committed, FICTIONAL household in
``fixtures/sample_household.json`` instead. It is a full app export with the
same keys a real saved profile carries, so every input path is still exercised:

* married couple aged 34 and 33, two kids (first next year, second two years
  later), both retiring at 45 (TARGET_RETIREMENT_AGE / PARTNER_RETIREMENT_AGE);
* primary: $180k base + $20k bonus + $120k RSU (bonus + RSU is about 44% of
  total comp), with a year-by-year comp table for ages 34-45; partner: $100k;
* $840k invested; a $600k home with a $400k, 15-year mortgage ($3,800/mo
  all-in);
* a house move at 36 to a $1.0M home with 20% down and a 15-year loan at 6.11%
  plus 1.35%/yr escrow: $800k balance, P&I $6,798.49 + escrow $1,125 = $7,923/mo.
  Either loan is still owed at 42;
* guardrail dicts, return-based spending rules, ACA, LTC, Roth conversions and
  a 100%-stock glide path all switched on.

Derive any number a test pins from this file rather than hard-coding it.
"""
import copy
import os
import sys

import pytest

# The planner's follow-up analyses go to a background process pool by default.
# Existing AppTests step through them one per script run (the fallback path), so
# they keep that. tests/test_bg_extras.py covers the pool.
os.environ.setdefault("RETIREMENT_SIM_BG_EXTRAS", "0")

# Tests never touch the on-disk result cache: a repo-root .sim_cache left by
# an earlier run (or by using the app) would make whichever test runs first
# pay the cold cost and later tests hit warm entries, so cost -- and, if the
# cache were ever wrong, results -- would depend on test order. The in-memory
# caches stay: they are keyed on the inputs and every call is seeded, so a hit
# returns exactly what a recompute would.
os.environ.setdefault("RETIREMENT_SIM_DISK_CACHE", "0")

# Tests never read the owner's real "My situation" profile either: most
# AppTests import profile_picker, which loads it if present, so on the
# owner's machine results (and failures) would depend on private data a
# clean checkout does not have. Point the loader at a missing file for the
# whole suite; tests that exercise the loader set their own path.
os.environ.setdefault("RETIREMENT_SIM_PROFILE",
                      "/nonexistent/retirement-sim-test-profile.json")
# Same for the spending dashboard's owner data folder.
os.environ.setdefault("SPENDING_DATA_DIR", "/nonexistent/retirement-sim-test-spending")


@pytest.fixture(autouse=True)
def _isolate_shared_state():
    """Undo a test's leaks into process-global state before the next test.

    Three things tests routinely mutate and only sometimes restore: the
    shared ``retirement_sim.config`` module (hundreds of direct assignments),
    ``RETIREMENT_SIM_*`` / ``*_TEST_UI*`` environment variables, and
    ``sys.path``. Each is snapshotted before the test and restored after, so
    a test's outcome cannot depend on which tests ran before it. Only plain
    config data is snapshotted (the same set ``mc_parallel.cfg_snapshot``
    sends to workers); modules/functions on the config module are left alone.
    """
    env_before = {k: v for k, v in os.environ.items()
                  if k.startswith("RETIREMENT_SIM_") or "_TEST_UI" in k}
    path_before = list(sys.path)
    try:
        from retirement_sim import config as cfg
    except Exception:                       # pragma: no cover - broken checkout
        cfg = None
    cfg_before = None
    if cfg is not None:
        cfg_before = {k: copy.deepcopy(v) if isinstance(v, (list, dict)) else v
                      for k, v in vars(cfg).items()
                      if not k.startswith("__")
                      and isinstance(v, (int, float, str, bool, list, dict, tuple))}
    yield
    for key in [k for k in os.environ
                if (k.startswith("RETIREMENT_SIM_") or "_TEST_UI" in k)
                and k not in env_before]:
        del os.environ[key]
    os.environ.update(env_before)
    sys.path[:] = path_before
    cfg = sys.modules.get("retirement_sim.config")
    if cfg is not None and cfg_before is not None:
        for key in [k for k, v in vars(cfg).items()
                    if not k.startswith("__") and k not in cfg_before
                    and isinstance(v, (int, float, str, bool, list, dict, tuple))]:
            delattr(cfg, key)
        for key, value in cfg_before.items():
            if getattr(cfg, key, None) != value:
                setattr(cfg, key, value)

_TESTS = os.path.dirname(os.path.abspath(__file__))
_UI = os.path.join(os.path.dirname(_TESTS), "ui")

SAMPLE_HOUSEHOLD_PATH = os.path.join(_TESTS, "fixtures", "sample_household.json")


def load_sample_household() -> dict:
    """A fresh overrides dict for the sample household, loaded the way the app
    loads a saved profile (``profile_io``), so comp-table keys come back as ints."""
    if _UI not in sys.path:
        sys.path.insert(0, _UI)
    from utils.profile_io import deserialize_overrides

    with open(SAMPLE_HOUSEHOLD_PATH, encoding="utf-8") as fh:
        return deserialize_overrides(fh.read())


@pytest.fixture
def sample_household() -> dict:
    return load_sample_household()


def cap_app_simulations(monkeypatch, cap=40):
    """For full-app AppTests that assert layout/widgets, not numbers.

    The planner's first draw autoruns the primary analysis at production
    size (500 hosted / 1,000 local paths) and then queues follow-up sweeps
    (age scan, FI, SWR, mortgage, goal levers) that drain one per rerun.
    A layout test pays minutes for numbers it never reads. This caps the
    primary/full analyses at ``cap`` real engine paths -- same result
    shape, same rendering paths, seeded as usual -- and stubs the
    follow-up plans as already done with an empty result (their own
    tests cover them: test_deferred_scan, test_fi_number,
    test_results_tiles_wording, test_goal_levers_card, test_bg_extras).

    Do NOT use in a test that asserts a success rate, an earliest age, or
    any follow-up result: those keep production-size runs.
    """
    if _UI not in sys.path:
        sys.path.insert(0, _UI)
    from utils import sim_runner as sr

    original = getattr(sr, "plan_primary_analysis", None)
    if original is not None:
        def capped(overrides, n_simulations=1000, *args, _orig=original, **kwargs):
            return _orig(overrides, min(int(n_simulations), cap), *args, **kwargs)

        monkeypatch.setattr(sr, "plan_primary_analysis", capped)
    # plan_full_analysis is the what-if baseline follow-up in the app (it
    # carries its own 51-age scan, so capping its path count barely helps);
    # stub it with the other follow-ups.
    for name in ("plan_full_analysis", "plan_age_scan", "plan_networth_analysis",
                 "plan_swr_analysis", "plan_mortgage_paydown"):
        if hasattr(sr, name):
            monkeypatch.setattr(
                sr, name,
                lambda *a, _kind=name, **k: sr.Plan(_kind, (), {}, result={}))
    try:
        from utils import goal_levers
        monkeypatch.setattr(
            goal_levers, "plan_goal_levers",
            lambda *a, **k: sr.Plan("levers", (), {}, result={}))
    except Exception:  # pragma: no cover - goal levers always present today
        pass


def _side_panel():
    import importlib
    import os
    import sys
    sys.path[:0] = [os.environ["SEAM_TEST_UI"], os.path.dirname(os.environ["SEAM_TEST_UI"])]
    import streamlit as st
    for name in ("sec_about_you", "sec_family", "sec_income", "sec_taxes", "sec_house",
                 "sec_expenses", "sec_debts", "account_inputs", "sec_investments",
                 "sec_retirement_goals", "sec_assumptions"):        # app.py's order
        importlib.import_module("components." + name).render(st)


@pytest.fixture(scope="session")
def after_side_panel():
    """{preset name: (preset, its overrides after the planner's side panel drew it)},
    for every built-in preset, picked the way profile_picker picks one."""
    from streamlit.testing.v1 import AppTest
    if _UI not in sys.path:
        sys.path.insert(0, _UI)
    from components.profile_picker import PROFILES, PRESET_NAMES
    os.environ["SEAM_TEST_UI"] = _UI
    out = {}
    for name in [n for n in PROFILES if n in PRESET_NAMES and PROFILES[n]]:
        at = AppTest.from_function(_side_panel, default_timeout=120)
        at.session_state["user_overrides"] = dict(PROFILES[name])
        at.session_state["si_comp_customized"] = "YOUR_COMPENSATION_BY_AGE" in PROFILES[name]
        at.run()
        assert not at.exception, at.exception
        out[name] = (dict(PROFILES[name]), dict(at.session_state["user_overrides"]))
    assert len(out) == 4
    return out


# ---------------------------------------------------------------------------
# CI failure annotations
#
# GitHub Actions logs need a sign-in to read; run annotations do not. Under
# Actions, each failing test is also reported as an ::error:: annotation (and
# the slowest tests as one ::warning::), so a red run names its failures on
# the run page and through the API, without opening the log. Actions keeps
# only the first few annotations per step, so failures are chunked into a
# handful of long messages instead of one per test. Local runs are untouched.

_CI_FAILURES: list = []          # (nodeid, short failure text)
_CI_DURATIONS: list = []         # (seconds, nodeid), call phase only


def _in_actions() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def pytest_collectreport(report) -> None:
    # Fresh-machine failures (a missing dependency, a syntax/import error in
    # a test module) happen at collection, before any test runs, so
    # runtest_logreport never sees them and a red run named no culprit.
    if not _in_actions():
        return
    if report.failed:
        text = str(report.longrepr) if report.longrepr else ""
        _CI_FAILURES.append((f"collection: {report.nodeid}", text[-1500:]))


def pytest_runtest_logreport(report) -> None:
    if not _in_actions():
        return
    if report.when == "call":
        _CI_DURATIONS.append((report.duration, report.nodeid))
    if report.failed:
        text = str(report.longrepr) if report.longrepr else ""
        _CI_FAILURES.append((report.nodeid, text[-1500:]))


def _annotation(level: str, title: str, body: str) -> None:
    esc = body.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    # The leading newline matters: sessionfinish runs while pytest's -q
    # progress line ("[100%]") is still unterminated, and the Actions runner
    # only parses workflow commands at the start of a line. Without it the
    # failures annotation was glued to the progress line and silently
    # dropped (2026-12-20 tiered runs: red shards, no named failures),
    # while the slowest-tests annotation after it parsed fine.
    os.write(1, f"\n::{level} title={title}::{esc}\n".encode())


def pytest_sessionfinish(session, exitstatus) -> None:
    if not _in_actions():
        return
    if exitstatus not in (0, None) and not _CI_FAILURES:
        # Usage/internal/no-tests-collected exits produce no per-test report;
        # still name the failure instead of a silent red run.
        _CI_FAILURES.append((f"pytest exit status {exitstatus}",
                             "No per-test failure was reported; see the job log."))
    if _CI_FAILURES:
        blocks = [f"FAILED {nodeid}\n{text}" for nodeid, text in _CI_FAILURES]
        chunks, chunk = [], ""
        for block in blocks:
            if chunk and len(chunk) + len(block) > 6000:
                chunks.append(chunk)
                chunk = ""
            chunk += block + "\n\n"
        if chunk:
            chunks.append(chunk)
        for i, chunk in enumerate(chunks, 1):
            _annotation("error", f"pytest failures {i}/{len(chunks)} "
                                 f"({len(_CI_FAILURES)} failing)", chunk.rstrip())
    slowest = sorted(_CI_DURATIONS, reverse=True)[:30]
    if slowest:
        body = "\n".join(f"{secs:8.1f}s  {nodeid}" for secs, nodeid in slowest)
        _annotation("warning", "pytest slowest tests", body)
