"""View/tile restore tests (split from test_persist.py so CI file shards can
parallelize; see tools/ci_test_shard.py WEIGHTS)."""
import json
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tests.conftest import load_sample_household  # noqa: E402
from utils import device_store as ds  # noqa: E402
from utils import persist  # noqa: E402
from utils.profile_io import deserialize_overrides, serialize_overrides  # noqa: E402

FIXTURE = os.path.join(_ROOT, "tests", "fixtures", "retpy_v1.json")
APP = os.path.join(_ROOT, "ui", "app.py")
SIM_OPTIONS = [500, 1000, 5000, 10000, 25000]


class State(dict):
    """A stand-in for st.session_state (attribute access too)."""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)

    def __setattr__(self, k, v):
        self[k] = v


class FakeSt:
    def __init__(self, **state):
        self.session_state = State(state)


@pytest.fixture
def picker(monkeypatch):
    """``picker(monkeypatch, profile_path)`` starts "a server" for the owner: the profile picker
    is imported again, so it reads the profile file now and keeps those bytes until the next call.
    The module is put back to a no-profile import after the test."""
    import importlib
    from components import profile_picker

    def restart(mp, path):
        mp.setenv("RETIREMENT_SIM_PROFILE", str(path))
        mp.delenv("RETIREMENT_SIM_HOSTED", raising=False)
        importlib.reload(profile_picker)
        return profile_picker
    yield restart
    monkeypatch.undo()
    monkeypatch.setenv("RETIREMENT_SIM_PROFILE", os.devnull + ".none")
    importlib.reload(profile_picker)
    monkeypatch.undo()


def _planner_state(**extra):
    ov = load_sample_household()
    state = {"app_mode": "full", "user_overrides": ov, "profile": "Mid-career couple (40, kids)",
             "si_comp_customized": True, "setup": {"status": "done", "step": 3, "seen": ["age"], "checkup": None},
             "simple_inputs": {"age": 40}, "remember_device": False, "_full_touched": True}
    state.update(extra)
    return State(state)


def _ready_store(tab=None, device=None, prefs=None, view_tabs=None, narrow=None):
    return {"status": "ready", "tab": tab, "device": device, "prefs": prefs,
            "view_client": {"tabs": view_tabs or {}} if view_tabs else None, "narrow": narrow,
            "targets": {"tab": "ok", "device": "ok", "prefs": "ok"}}


def _tab_payload(**over):
    ov = load_sample_household()
    ov["TARGET_RETIREMENT_AGE"] = 52
    payload = {"remember": False, "mode": "full", "full": persist.serialize_full(ov),
               "setup": {"status": "active", "step": 5, "seen": ["age", "income"], "checkup": None},
               "comp_customized": False,
               "view": {"main_view": "Spending"}}
    payload.update(over)
    return payload


def mounts_as_held(widget):
    """True when the widget's OWN default (what the browser mounts with, before it applies any
    ``set_value``) is the value the code holds. Widgets whose key is written through session
    state carry that value as their default (``utils/widget_guard.py``). Without it a rerun
    request sent before ``set_value`` lands reports the proto default and the server adopts it."""
    p, kind = widget.proto, widget.type
    if kind in ("radio", "selectbox"):
        return (kind == "radio" or p.HasField("default")) and p.default == widget.index
    if kind == "multiselect":
        return list(p.default) == list(widget.indices)
    if kind == "slider":
        v = widget.value
        return list(p.default) == (list(v) if isinstance(v, (list, tuple)) else [v])
    return p.default == widget.value                       # toggle, number_input


def _at(monkeypatch, store, profile_env=None, hosted=True):
    from streamlit.testing.v1 import AppTest, element_tree as et
    from tests.conftest import cap_app_simulations
    cap_app_simulations(monkeypatch)  # restore state only; numbers not asserted
    def indices(self):      # AppTest cannot rerun a page that holds a segmented control; teach it
        values = [self.value] if isinstance(self.value, str) else self.value
        return [self.options.index(self.format_func(v)) for v in values]
    monkeypatch.setattr(et.ButtonGroup, "indices", property(indices))
    if hosted:
        monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "1")
    else:
        monkeypatch.delenv("RETIREMENT_SIM_HOSTED", raising=False)
    if profile_env is not None:
        monkeypatch.setenv("RETIREMENT_SIM_PROFILE", str(profile_env))
    at = AppTest.from_file(APP, default_timeout=300)
    at.session_state[ds.STATE_KEY_PREFIX + ds.DEFAULT_KEY] = store
    return at


class TestReapplyView:
    def test_puts_back_a_choice_whose_widget_was_not_drawn(self):
        state = State(_view_saved={"income_over_time_main_dollars_mode": "Future $", "tax_tab_view": "% of income",
                                   "main_view": "Spending", "evil": "x"})
        state["tax_tab_view"] = "Dollar amount"          # drawn this run: left alone
        persist.reapply_view(state)
        assert state["income_over_time_main_dollars_mode"] == "Future $"
        assert state["tax_tab_view"] == "Dollar amount"
        assert "main_view" not in state and "evil" not in state

    def test_nothing_saved_is_fine(self):
        persist.reapply_view(State())

    def test_a_restored_value_is_assigned_again_on_every_run_until_the_visitor_changes_it(self):
        st = FakeSt()
        persist.apply(st, {"view": {"x_dollars_mode": "Future $"}, "extra": {"le_sex": "Female"}}, "tab")
        state = st.session_state
        assert state["x_dollars_mode"] == "Future $" and state["le_sex"] == "Female"
        sets = []

        class Spy(State):
            def __setitem__(self, k, v):
                sets.append(k)
                super().__setitem__(k, v)
        spy = Spy(state)
        persist.reapply_view(spy)
        assert {"x_dollars_mode", "le_sex"} <= set(sets)          # assigned again, so the browser is told
        spy["x_dollars_mode"] = "Today's $"                       # the visitor picked the other option
        persist.reapply_view(spy)
        assert spy["x_dollars_mode"] == "Today's $"               # their choice stays
        del spy["x_dollars_mode"]                                  # Streamlit forgot it after a run without the widget
        persist.reapply_view(spy)
        assert spy["x_dollars_mode"] == "Today's $"               # and comes back as their choice, not the restored one

    def test_a_widget_already_drawn_in_this_run_is_skipped_not_a_crash(self):
        class Locked(State):
            def __setitem__(self, k, v):
                if k == "le_sex":
                    raise RuntimeError("cannot be modified after the widget is instantiated")
                super().__setitem__(k, v)
        st = FakeSt()
        persist.apply(st, {"extra": {"le_sex": "Female", "le_age": 50}}, "tab")
        locked = Locked(st.session_state)
        persist.reapply_view(locked)
        assert locked["le_age"] == 50


class TestMirrorView:
    def test_a_choice_equal_to_the_widget_default_is_not_saved(self):
        state = State(income_over_time_main_dollars_mode="Today's $", tax_tab_view="Dollar amount",
                      main_view="Retirement plan")
        assert persist.mirror_view(state) == {}

    def test_going_back_to_the_default_removes_the_saved_choice(self):
        state = State(_view_saved={"x_dollars": "Future $"}, x_dollars="Today's $")
        assert persist.mirror_view(state) == {}

    def test_a_choice_that_differs_is_saved_and_a_widget_not_drawn_keeps_its_saved_value(self):
        state = State(_view_saved={"y_dollars": "Future $"}, tax_tab_view="% of income")
        assert persist.mirror_view(state) == {"y_dollars": "Future $", "tax_tab_view": "% of income"}

    def test_first_draw_of_a_tile_does_not_change_the_saved_payload(self):
        before = _planner_state()
        tab_before, _, _ = persist.build_payload(before)
        after = _planner_state(x_dollars_mode="Today's $", tax_tab_view="Dollar amount")
        after["_view_saved"] = persist.mirror_view(after)
        tab_after, _, _ = persist.build_payload(after)
        assert tab_before == tab_after and "view" not in tab_after


class TestMainViewDefault:
    def test_follows_the_last_choice_after_a_run_that_did_not_draw_the_control(self):
        state = State(_view_saved={"main_view": "Spending"}, _main_view_default="Retirement plan")
        assert persist.main_view_default(state) == "Spending"        # control gone from the session
        state["main_view"] = "Spending"
        state["_view_saved"] = {}                                     # saved copy changes, control still drawn
        assert persist.main_view_default(state) == "Spending"        # default must not move while drawn

    def test_default_is_the_planner_view(self):
        assert persist.main_view_default(State()) == "Retirement plan"


# --------------------------------------------------------------------------
# A restored value must show in the browser, not only in the code
# --------------------------------------------------------------------------

def shown(widget):
    """The option the browser draws for a widget. A value that was not sent with ``set_value``
    is invisible to the browser: it draws the widget's own default."""
    proto, options = widget.proto, list(widget.options)
    if widget.type == "radio":
        return options[proto.value if proto.set_value else proto.default]
    if widget.type == "selectbox":
        return proto.raw_value if proto.set_value else options[proto.default]
    return list(proto.raw_values) if proto.set_value else [options[i] for i in proto.default]


def _ready_planner_tab(**over):
    """Setup finished, on the planner view (not Spending)."""
    over.setdefault("view", {})
    return _tab_payload(setup={"status": "done", "step": 0, "seen": []}, **over)


def _draw_lazy_tile(at, flag, found):
    """Open a lazy tile (the browser does this by scrolling to it). Finishing a simulation closes
    every tile again, and the first-load queue can finish after the restore run, so ask again."""
    for _ in range(4):
        at.session_state[flag] = True
        at.run()
        assert not at.exception
        widgets = found(at)
        if widgets:
            return widgets
    return []


def _skip_extras(mp):
    """Stub the follow-up analyses (goal levers, what-if, FI, SWR, mortgage) as
    already done with no result. With the background pool off, AppTest drains
    them inline inside the one at.run() -- measured 2026-12-24 on this
    household: main analysis 136s, FI sweep alone 177s, so the run blows the
    300s AppTest timeout before the tile ever draws. The main analysis (which
    feeds the income tile) still runs for real; the extras have their own
    tests (test_bg_extras, test_fi_number, ...)."""
    from utils import goal_levers
    from utils import sim_runner as sr
    empty = lambda *a, **k: sr.Plan("extra", (), {}, result={})  # noqa: E731
    for name in ("plan_networth_analysis", "plan_swr_analysis", "plan_mortgage_paydown",
                 "plan_age_scan"):
        mp.setattr(sr, name, empty)
    mp.setattr(goal_levers, "plan_goal_levers", empty)
    mp.setattr(sr, "active_lifecycle_toggles", lambda overrides: [])


def test_the_income_tile_radio_shows_future_dollars_after_a_restore(monkeypatch):
    """The real app: the restore run does not draw the income tile; the radio draws on a later
    run, and the browser must be told its restored value."""
    _skip_extras(monkeypatch)
    tab = _ready_planner_tab(view={"income_over_time_main_dollars_mode": "Future $"})
    at = _at(monkeypatch, _ready_store(tab=tab))
    at.run()
    assert not at.exception
    radios = _draw_lazy_tile(at, "_lz_income",
                             lambda a: [r for r in a.radio if r.key == "income_over_time_main_dollars_mode"])
    assert radios, "the income tile did not draw its radio"
    assert radios[0].value == shown(radios[0]) == "Future $"
    assert mounts_as_held(radios[0])

