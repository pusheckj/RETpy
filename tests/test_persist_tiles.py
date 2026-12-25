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
    def indices(self):      # AppTest cannot rerun a page that holds a segmented control; teach it
        values = [self.value] if isinstance(self.value, str) else self.value
        return [self.options.index(self.format_func(v)) for v in values]
    monkeypatch.setattr(et.ButtonGroup, "indices", property(indices))
    # The deferred success-by-age scan drains inline in AppTest (bg pool off)
    # and is most of a run's sims; these tests assert restore/tile state, not
    # the curve (test_deferred_scan covers it). Stub it as already done.
    from utils import sim_runner as _sr
    monkeypatch.setattr(_sr, "plan_age_scan",
                        lambda *a, **k: _sr.Plan("agescan", (), {}, result={}))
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


_LAZY_SCRIPT = """
import sys
sys.path[:0] = [{ui!r}, {root!r}]
import streamlit as st
from utils import persist
from utils.widget_guard import install as _install_widget_guard
_install_widget_guard(st)  # as ui/app.py does; without it mounts_as_held depends on shard order
st.session_state.setdefault("n", 0)
st.session_state.n += 1
if st.session_state.n == 1:
    # the restore run: the lazy tile below is not drawn yet
    persist.apply(st, {{"view": {{"x_dollars_mode": "Future $"}},
                       "extra": {{"le_sex": "Female", "le_conditions": ["b", "c"], "wifc_stock": 30}}}}, "tab")
    st.button("load tile")
else:
    persist.reapply_view(st.session_state)
    radio = st.radio("Dollars", ["Today's $", "Future $"], key="x_dollars_mode")
    sex = st.selectbox("Sex", ["Male", "Female"], key="le_sex")
    conds = st.multiselect("Conditions", ["a", "b", "c"], key="le_conditions")
    from utils.slider_input import slider_with_box
    slider_with_box(st, "Stock allocation (%)", 0, 100, 5, key="wifc_stock", unit="%", value=80)
    st.write("BACKEND", radio, sex, ",".join(conds))
    st.button("again")
"""


class TestRestoredValuesShowInTheBrowser:
    def _lazy_app(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(_LAZY_SCRIPT.format(ui=_UI, root=_ROOT), default_timeout=60)
        at.run()
        assert not at.exception
        at.button[0].click().run()
        assert not at.exception
        return at

    def test_a_lazy_tile_shows_what_the_code_uses(self):
        at = self._lazy_app()
        assert at.radio[0].value == shown(at.radio[0]) == "Future $"
        assert at.selectbox[0].value == shown(at.selectbox[0]) == "Female"
        assert at.multiselect[0].value == shown(at.multiselect[0]) == ["b", "c"]
        assert all(mounts_as_held(w) for w in (at.radio[0], at.selectbox[0], at.multiselect[0]))
        slider = at.slider[0]                                  # what-if inputs (slider with a typed box)
        assert slider.value == 30 and list(slider.proto.value) == [30] and slider.proto.set_value
        assert at.number_input[0].value == 30

    def test_the_shown_choice_survives_the_next_rerun_and_a_change_wins(self):
        at = self._lazy_app()
        at.button[0].click().run()                                    # "again": a rerun, nothing edited
        assert at.radio[0].value == shown(at.radio[0]) == "Future $"
        assert mounts_as_held(at.radio[0])
        at.radio[0].set_value("Today's $").run()
        assert at.radio[0].value == shown(at.radio[0]) == "Today's $"
        assert mounts_as_held(at.radio[0])
        at.button[0].click().run()
        assert at.radio[0].value == "Today's $"                       # not overwritten by the restored value
        assert at.selectbox[0].value == shown(at.selectbox[0]) == "Female"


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




def test_the_life_expectancy_tile_inputs_show_the_restored_values(monkeypatch):
    tab = _ready_planner_tab(extra={"le_sex": "Female", "le_conditions": ["Diabetes"]})
    from components.life_expectancy_section import CONDITIONS
    cond = next(iter(CONDITIONS))
    tab["extra"]["le_conditions"] = [cond]
    at = _at(monkeypatch, _ready_store(tab=tab))
    # 600 s for the restore run, like test_persist_apptest.py: it pays the
    # full cold autorun at 500 hosted sims and measured past the 300 s
    # AppTest limit on slow runners; later tile runs are cache-warm.
    at.run(timeout=600)
    assert not at.exception
    _draw_lazy_tile(at, "_lz_lifespan", lambda a: [w for w in a.selectbox if w.key == "le_sex"])
    sex = [w for w in at.selectbox if w.key == "le_sex"]
    conds = [w for w in at.multiselect if w.key == "le_conditions"]
    assert sex and conds, "the life expectancy tile did not draw"
    assert sex[0].value == shown(sex[0]) == "Female"
    assert conds[0].value == shown(conds[0]) == [cond]
    assert mounts_as_held(sex[0]) and mounts_as_held(conds[0])


def _whatif_widgets(at):
    return [w for coll in (at.toggle, at.number_input, at.slider, at.selectbox, at.radio)
            for w in coll if w.key and w.key.startswith("wifc_")]


def test_the_whatif_tile_mounts_with_the_restored_levers_as_its_defaults(monkeypatch):
    """The what-if levers are saved even when they equal their defaults. Assigning them again
    before the tile draws must leave each widget with its held value as its own default."""
    from components.whatif_retirement_curve import _SCENARIOS
    tab = _ready_planner_tab(extra={"wifc_ss": True, "wifc_savings": 0, "wifc_stock": 80.0,
                                    "wifc_scenario": _SCENARIOS[-1]})
    at = _at(monkeypatch, _ready_store(tab=tab))
    at.run()
    assert not at.exception
    drawn = _draw_lazy_tile(at, "_lz_whatif", lambda a: [t for t in a.toggle if t.key == "wifc_ss"])
    assert drawn, "the what-if tile did not draw"
    assert all(mounts_as_held(w) for w in _whatif_widgets(at))
    again = _draw_lazy_tile(at, "_lz_whatif", lambda a: [t for t in a.toggle if t.key == "wifc_ss"])
    assert again and all(mounts_as_held(w) for w in _whatif_widgets(at))
    box = [w for w in at.selectbox if w.key == "wifc_scenario"][0]
    assert box.value == _SCENARIOS[-1] and shown(box) == box.format_func(_SCENARIOS[-1])


def test_a_non_default_whatif_value_also_mounts_as_held(monkeypatch):
    tab = _ready_planner_tab(extra={"wifc_savings": 5000, "wifc_ss": False})
    at = _at(monkeypatch, _ready_store(tab=tab))
    at.run()
    assert not at.exception
    _draw_lazy_tile(at, "_lz_whatif", lambda a: [t for t in a.toggle if t.key == "wifc_ss"])
    assert all(mounts_as_held(w) for w in _whatif_widgets(at))
    assert [n for n in at.number_input if n.key == "wifc_savings"][0].value == 5000
    assert [t for t in at.toggle if t.key == "wifc_ss"][0].value is False


def test_a_choice_made_in_the_session_survives_its_tile_closing_and_opening_again(monkeypatch):
    """Finishing a simulation closes every lazy tile. Two runs later the tile opens again.
    The browser must show the choice the code uses (round-2 review, issue 1)."""
    key = "income_over_time_main_dollars_mode"
    at = _at(monkeypatch, _ready_store(tab=_ready_planner_tab()))
    at.run()
    radios = _draw_lazy_tile(at, "_lz_income", lambda a: [r for r in a.radio if r.key == key])
    assert radios
    radios[0].set_value("Future $").run()
    assert at.session_state["_view_saved"].get(key) == "Future $"
    at.session_state["_lz_income"] = False
    at.run()
    at.run()
    at.session_state["_lz_income"] = True
    at.run()
    radio = [r for r in at.radio if r.key == key]
    assert radio and radio[0].value == shown(radio[0]) == "Future $"
    assert mounts_as_held(radio[0])


_CLOSE_REOPEN_SCRIPT = """
import sys
sys.path[:0] = [{ui!r}, {root!r}]
import streamlit as st
from utils import persist
persist.reapply_view(st.session_state)
if st.checkbox("tile open", key="open", value=True):
    st.radio("Dollars", ["Today's $", "Future $"], key="x_dollars_mode")
st.button("rerun")
st.session_state["_view_saved"] = persist.mirror_view(st.session_state)
"""


def test_close_and_reopen_a_tile_with_no_app_around_it():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(_CLOSE_REOPEN_SCRIPT.format(ui=_UI, root=_ROOT), default_timeout=60)
    at.run()
    at.radio[0].set_value("Future $").run()
    at.checkbox[0].uncheck().run()
    at.button[0].click().run()
    at.checkbox[0].check().run()
    assert at.radio[0].value == shown(at.radio[0]) == "Future $"
    at.radio[0].set_value("Today's $").run()          # a change after the reopen still wins
    at.button[0].click().run()
    assert at.radio[0].value == shown(at.radio[0]) == "Today's $"


# --------------------------------------------------------------------------
# Loading a file (or switching profile) wipes the inputs, and a restored value must not return
# --------------------------------------------------------------------------

_RESET_SCRIPT = """
import sys
sys.path[:0] = [{ui!r}, {root!r}]
import streamlit as st
from utils import persist
from utils.widget_sync import reset_input_widget_state
st.session_state.setdefault("n", 0)
st.session_state.n += 1
if st.session_state.n == 1:
    persist.apply(st, {{"view": {{"x_dollars_mode": "Future $"}},
                       "extra": {{"le_sex": "Female", "ms_rate": 3.5, "ms_barista": 12000}}}}, "tab")
persist.reapply_view(st.session_state)
if st.button("load json"):
    reset_input_widget_state(st)
    st.rerun()
st.selectbox("Sex", ["Male", "Female"], key="le_sex")
st.number_input("Rate", key="ms_rate", min_value=0.0, max_value=10.0, step=0.25,
                on_change=lambda: st.session_state.__setitem__("_rate_cb", st.session_state["ms_rate"]))
st.number_input("Barista", key="ms_barista", min_value=0, max_value=100000, step=1000)
st.radio("Dollars", ["Today's $", "Future $"], key="x_dollars_mode")
"""


def _reset_app():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(_RESET_SCRIPT.format(ui=_UI, root=_ROOT), default_timeout=60)
    at.run()
    at.run()
    return at


class TestLoadingAFileAfterARestore:
    def test_restored_values_show_before_the_load(self):
        at = _reset_app()
        assert at.selectbox[0].value == "Female"
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 3.5
        assert [n for n in at.number_input if n.key == "ms_barista"][0].value == 12000

    def test_a_load_clears_the_restored_values_for_good(self):
        at = _reset_app()
        at.button[0].click().run()
        assert at.selectbox[0].value == "Male"
        assert "ms_rate" not in at.session_state or [n for n in at.number_input
                                                     if n.key == "ms_rate"][0].value == 0.0
        at.run()
        assert at.selectbox[0].value == "Male"
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 0.0
        assert at.session_state[persist.PENDING_KEY].get("le_sex") is None

    def test_the_view_choice_is_not_an_input_and_stays_after_a_load(self):
        at = _reset_app()
        at.button[0].click().run()
        assert at.radio[0].value == shown(at.radio[0]) == "Future $"

    def test_a_typed_rate_after_the_restore_is_kept(self):
        at = _reset_app()
        [n for n in at.number_input if n.key == "ms_rate"][0].set_value(4.25).run()
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 4.25
        assert at.session_state["_rate_cb"] == 4.25                   # its on_change callback ran
        at.run()
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 4.25

    def test_a_rate_the_code_writes_wins_over_the_restored_one(self):
        """freedom_milestones writes ms_rate from a callback ("Use my safe rate")."""
        at = _reset_app()
        at.session_state["ms_rate"] = 5.0           # what the callback does, before the next draw
        at.run()
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 5.0
        at.run()
        assert [n for n in at.number_input if n.key == "ms_rate"][0].value == 5.0


def test_reset_input_widget_state_drops_pending_values_of_the_inputs_it_clears():
    from utils.widget_sync import reset_input_widget_state
    st = FakeSt()
    persist.apply(st, {"view": {"x_dollars_mode": "Future $"},
                       "extra": {"le_sex": "Female", "ms_rate": 3.5, "wifc_stock": 30}}, "tab")
    assert set(st.session_state[persist.PENDING_KEY]) >= {"le_sex", "ms_rate", "wifc_stock", "x_dollars_mode"}
    reset_input_widget_state(st)
    persist.reapply_view(st.session_state)
    for key in ("le_sex", "ms_rate", "wifc_stock"):
        assert key not in st.session_state
    assert st.session_state["x_dollars_mode"] == "Future $"        # a view choice is not an input


def test_loading_a_json_file_after_a_restore_starts_clean():
    """save_load._apply_restored is the Load button's path: the file's inputs replace the restored ones."""
    from components import save_load
    st = FakeSt()
    persist.apply(st, {"view": {"income_over_time_main_dollars_mode": "Future $"},
                       "extra": {"le_sex": "Female", "ms_rate": 3.5, "wifc_scenario": "pessimistic"}}, "tab")
    persist.reapply_view(st.session_state)
    assert st.session_state["le_sex"] == "Female"
    save_load._apply_restored(st, load_sample_household(), "file.json")
    persist.reapply_view(st.session_state)
    persist.reapply_view(st.session_state)
    for key in ("le_sex", "ms_rate", "wifc_scenario"):
        assert key not in st.session_state, key
    assert st.session_state["income_over_time_main_dollars_mode"] == "Future $"


def test_a_fragment_rerun_saves_the_tab_copy(monkeypatch):
    """A chart's Today's/Future $ switch reruns only its fragment, which skips main()'s save.
    persist.fragment must save after it, so a refresh right after keeps the choice."""
    from types import SimpleNamespace
    from utils import device_store
    calls = []
    st = SimpleNamespace(session_state={}, fragment=lambda fn: fn)
    monkeypatch.setattr(device_store, "in_full_run", lambda _st: False)
    monkeypatch.setattr(persist, "SAVE_HOOK", lambda: calls.append("saved"))
    persist.fragment(st, lambda: calls.append("drawn"))()
    assert calls == ["drawn", "saved"]
    calls.clear()
    monkeypatch.setattr(device_store, "in_full_run", lambda _st: True)   # main() saves a full run
    persist.fragment(st, lambda: calls.append("drawn"))()
    assert calls == ["drawn"]
