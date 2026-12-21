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
import os
import sys

import pytest

# The planner's follow-up analyses go to a background process pool by default.
# Existing AppTests step through them one per script run (the fallback path), so
# they keep that. tests/test_bg_extras.py covers the pool.
os.environ.setdefault("RETIREMENT_SIM_BG_EXTRAS", "0")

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


# --- TEMPORARY CI DIAGNOSTIC (muse/fix-failing-ci): remove before merge ---
# The Actions log is not readable without sign-in, so surface each failure as a
# workflow-command annotation (public via the check-runs API) and run the
# newest test files first so a failure there shows up in minutes, not an hour.
def pytest_collection_modifyitems(items):
    first = ("test_privacy.py", "test_widget_default_race.py",
             "test_lifecycle_events.py", "test_persist.py")
    items.sort(key=lambda i: 0 if any(f in str(i.path) for f in first) else 1)


def pytest_runtest_logreport(report):
    if report.failed:
        lines = [f"::error::FAILED {report.nodeid}"]
        try:
            tail = [ln for ln in str(report.longrepr).splitlines() if ln.strip()][-2:]
            lines += [f"::error::{report.nodeid} :: {ln[:220]}" for ln in tail]
        except Exception:
            pass
        for ln in lines:
            os.write(1, (ln + "\n").encode("utf-8", "replace"))
