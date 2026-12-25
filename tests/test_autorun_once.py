"""Auto-run must fire EXACTLY ONCE per session, on first page open.

The whole point of warming the page automatically is that the user doesn't
click buttons. The hazard is the opposite failure: Streamlit reruns the entire
script on every keystroke, so anything that re-arms the guard turns a single
slider nudge into a ~95s simulation sweep.

The bug these pin: ``_autorun_done`` was not in profile_picker's ``_PRESERVE``
set, so switching profiles wildcard-deleted it AND cleared ``results`` --
re-arming the auto-run. Switching profiles is very much "changing a value" from
the user's point of view.
"""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

GUARD = "_autorun_done"


def _autorun_would_fire(state: dict) -> bool:
    """Mirror of app._autorun_all's gate (it can't be imported without a live
    Streamlit runtime, so the condition is asserted directly)."""
    if state.get(GUARD):
        return False
    if state.get("results") is not None:
        return False
    return True


# ---------------------------------------------------------------------------
# The gate itself
# ---------------------------------------------------------------------------

def test_fires_on_a_cold_first_open():
    assert _autorun_would_fire({"results": None}) is True


def test_does_not_fire_once_the_guard_is_set():
    assert _autorun_would_fire({GUARD: True, "results": None}) is False


def test_does_not_fire_when_results_already_exist():
    """e.g. the user clicked Run before the warm-up got there."""
    assert _autorun_would_fire({"results": {"x": 1}}) is False


def test_does_not_fire_after_a_sidebar_edit():
    """An edit leaves results in place (marked stale) -- no re-simulation."""
    state = {GUARD: True, "results": {"x": 1}}
    state["user_overrides"] = {"YOUR_AGE": 33}      # the "edit"
    assert _autorun_would_fire(state) is False


# ---------------------------------------------------------------------------
# The profile-switch regression
# ---------------------------------------------------------------------------

def test_profile_switch_preserves_the_autorun_guard():
    """THE regression: a profile switch must not re-arm the auto-run."""
    import components.profile_picker as pp
    import inspect
    src = inspect.getsource(pp.render)
    assert '"_autorun_done"' in src, (
        "_autorun_done is missing from profile_picker's _PRESERVE set, so a "
        "profile switch will delete it and silently start a full simulation "
        "sweep"
    )


def test_profile_switch_simulation_does_not_refire():
    """Simulate the switch: clear results + wildcard-drop non-preserved keys,
    then assert the auto-run stays off."""
    import components.profile_picker as pp
    import inspect
    import re

    src = inspect.getsource(pp.render)
    m = re.search(r"_PRESERVE = \{(.*?)\}", src, re.DOTALL)
    assert m, "could not locate _PRESERVE"
    preserve = set(re.findall(r'"([^"]+)"', m.group(1)))

    state = {GUARD: True, "results": {"x": 1}, "profile": "A",
             "user_overrides": {}, "se_food": 2000}
    # what _apply_profile does:
    state["results"] = None
    for k in list(state):
        if k not in preserve:
            del state[k]

    assert GUARD in state, "guard was dropped by the profile switch"
    assert _autorun_would_fire(state) is False


def test_json_load_also_does_not_refire():
    """save_load clears results but leaves the guard -> no auto-simulation."""
    state = {GUARD: True, "results": {"x": 1}}
    state["results"] = None          # what _apply_restored does
    assert _autorun_would_fire(state) is False


# ---------------------------------------------------------------------------
# The sidebar payoff projection must not recompute every rerun
# ---------------------------------------------------------------------------

def test_sidebar_payoff_projection_is_memoised():
    """_payoff_projection_for monkeypatches cfg and recomputes every derived
    constant; the sidebar reruns on every keystroke, so it must be cached."""
    import components.sec_house as house
    import inspect
    src = inspect.getsource(house._extra_principal)
    assert "_bp_payoff_memo" in src, (
        "the sidebar payoff projection is not memoised -- it mutates global "
        "engine state on every keystroke"
    )


# ---------------------------------------------------------------------------
# A first run that Streamlit stops (an edit arrived) starts again
# ---------------------------------------------------------------------------

@pytest.mark.integration  # full-app AppTest, ~200-225s in CI; 317.7s total on a slow runner
def test_a_stopped_first_run_starts_again_on_the_next_rerun(monkeypatch):
    """Streamlit stops a running script when new input arrives. The stop is a BaseException, so
    the guard must stay unset and the next rerun must run the plan. Before, an edit during the
    first automatic run left the page without results for the whole session."""
    from streamlit.testing.v1 import AppTest
    from streamlit.runtime.scriptrunner_utils.exceptions import StopException
    from streamlit.testing.v1 import element_tree as et
    from utils import sim_runner as sr

    def indices(self):            # AppTest reads a segmented control's single choice as a list
        values = [self.value] if isinstance(self.value, str) else self.value
        return [self.options.index(self.format_func(v)) for v in values]
    monkeypatch.setattr(et.ButtonGroup, "indices", property(indices))
    monkeypatch.setenv("RETIREMENT_SIM_PROFILE", "/nonexistent/retirement-sim-test-profile.json")
    monkeypatch.delenv("RETIREMENT_SIM_HOSTED", raising=False)
    real = sr.plan_primary_analysis
    calls = {"n": 0}

    def stopped_once(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise StopException()
        return real(*a, **k)

    # 600s like the persist restore/owner runs: one script run here measured
    # past the old 300s limit in CI (317.7s whole-test) on a slow runner.
    at = AppTest.from_file(os.path.join(_UI, "app.py"), default_timeout=600).run()
    at.button(key="device_skip").click().run()
    next(b for b in at.button if b.label == "Open the retirement planner").click().run()
    monkeypatch.setattr(sr, "plan_primary_analysis", stopped_once)
    at.button(key="gs_skip").click().run()
    assert calls["n"] >= 1
    if at.session_state["results"] is None:                 # the stopped run left nothing
        assert not at.session_state[GUARD] if GUARD in at.session_state else True
        at.run()
    assert at.session_state["results"] is not None
    assert calls["n"] >= 2
