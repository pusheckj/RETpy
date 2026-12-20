"""A widget key written through session state must reach the browser as the widget's own default.

The app writes widget keys (``widget_sync.sync_widgets_from_overrides`` after the guided
setup is skipped or a profile is restored, ``coerce.ensure_default``) right before the widgets
first draw. Streamlit sends such a value as a one-shot ``set_value``. The browser mounts the
widget with the proto default (a slider's minimum, a radio's first option) and applies the
value a render later, or never when the writing run was replaced. A rerun request in that gap
reports the default and the server adopts it (a target age of 60 became 25).

The fix (``utils/widget_guard.py``): every guarded widget carries its session-state value as
its own default. These tests pin that for the real app, replay the race, and cover the guard
per widget type.
"""
import datetime
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
APP_PATH = os.path.join(_UI, "app.py")
if _UI not in sys.path:
    sys.path.insert(0, _UI)

from utils import widget_guard as wg  # noqa: E402


def _teach_segmented_control(mp):
    """AppTest reads a segmented control's single choice as a list; teach it so the page can rerun."""
    from streamlit.testing.v1 import element_tree as et

    def indices(self):
        values = [self.value] if isinstance(self.value, str) else self.value
        return [self.options.index(self.format_func(v)) for v in values]
    mp.setattr(et.ButtonGroup, "indices", property(indices))


def _skipped_planner():
    """The hosted app after the guided setup was skipped: the moment the race lives in."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP_PATH, default_timeout=300).run()
    at.button(key="device_skip").click().run()
    next(b for b in at.button if b.label == "Open the retirement planner").click().run()
    at.button(key="gs_skip").click().run()
    assert not at.exception, at.exception
    return at


@pytest.fixture
def skipped_planner():
    mp = pytest.MonkeyPatch()
    mp.setenv("RETIREMENT_SIM_HOSTED", "1")
    _teach_segmented_control(mp)
    try:
        yield _skipped_planner()
    finally:
        mp.undo()


_BASIC = ("number_input", "slider", "toggle", "radio", "selectbox", "multiselect")
_ALL = _BASIC + ("text_input", "text_area", "checkbox", "select_slider", "button_group")


def _keyed(at, kinds=_BASIC):
    """(kind, widget) for every keyed widget of these kinds whose key is in session state."""
    ss = at.session_state
    for kind in kinds:
        for w in getattr(at, kind) if kind != "button_group" else at.get("button_group"):
            if w.key and w.key in ss:
                yield kind, w


def _default_and_value(kind, w):
    """(what the browser draws before any set_value, what the code holds), comparable."""
    p = w.proto
    if kind == "number_input":
        return (p.default if p.HasField("default") else None), w.value
    if kind == "slider":
        v = w.value
        return list(p.default), list(v) if isinstance(v, (list, tuple)) else [v]
    if kind in ("toggle", "checkbox", "text_input", "text_area"):
        return p.default, w.value
    if kind == "radio":
        return p.default, w.index
    if kind == "selectbox":
        return (p.default if p.HasField("default") else None), w.index
    if kind == "multiselect":
        return list(p.default), w.indices
    if kind == "select_slider":
        v = w.value
        held = v if isinstance(v, (list, tuple)) else [v]
        return list(p.default), [float(w.options.index(w.format_func(x))) for x in held]
    return list(p.default), list(w.indices)                          # pills / segmented control


# --------------------------------------------------------------------------
# (a) The invariant, on the real app
# --------------------------------------------------------------------------

def test_every_keyed_widget_carries_its_value_as_its_own_default(skipped_planner):
    bad, total = [], 0
    seen = set()
    for kind, w in _keyed(skipped_planner, _ALL):
        total += 1
        seen.add(kind)
        default, value = _default_and_value(kind, w)
        if default != pytest.approx(value) if isinstance(value, float) else default != value:
            bad.append((kind, w.key, default, value))
    assert total > 100, f"the probe saw only {total} keyed widgets"
    assert {"text_input", "button_group"} <= seen, seen            # main_view and the debt names are covered
    assert not bad, f"{len(bad)} of {total} widgets mount with a default that is not their value: {bad[:12]}"


# --------------------------------------------------------------------------
# (b) Replay the race
# --------------------------------------------------------------------------

def _replay_defaults(mp, at, leave=()):
    """Make the next run report every guarded widget (but the keys in ``leave``) at its own proto
    default: what a browser sends when it rerenders before the written value landed."""
    from streamlit.proto.WidgetStates_pb2 import WidgetState
    from streamlit.testing.v1 import element_tree as et

    def stale(cls, build, original):
        mp.setattr(cls, "_widget_state", property(
            lambda self: build(self) if getattr(self, "_replay", False) else original.fget(self)))

    def radio(self):
        ws = WidgetState()
        ws.id = self.id
        ws.int_value = self.proto.default
        return ws

    def selectbox(self):
        ws = WidgetState()
        ws.id = self.id
        if self.proto.HasField("default") and len(self.options):
            ws.string_value = self.options[self.proto.default]
        return ws

    def multiselect(self):
        ws = WidgetState()
        ws.id = self.id
        ws.int_array_value.data[:] = list(self.proto.default)
        return ws

    for cls, build in ((et.Radio, radio), (et.Selectbox, selectbox), (et.Multiselect, multiselect)):
        stale(cls, build, cls.__dict__["_widget_state"])
    n = 0
    for kind, w in _keyed(at, _BASIC + ("text_input", "text_area", "checkbox")):
        if w.key in leave:
            continue
        n += 1
        p = w.proto
        if kind == "number_input":
            w.set_value(p.default if p.HasField("default") else None)
        elif kind == "slider":
            d = list(p.default)
            w.set_value(d[0] if len(d) == 1 else tuple(d))
        elif kind in ("toggle", "checkbox", "text_input", "text_area"):
            w.set_value(p.default)
        else:
            w._replay = True
    return n


_SWITCHES = ("mode_switch_full", "mode_switch_full_sidebar")


@pytest.mark.parametrize("leave", [(), _SWITCHES], ids=["all widgets", "planner stays up"])
def test_a_rerun_before_the_written_values_land_changes_nothing(skipped_planner, leave):
    """With the version switch replayed too, main flipped the app to the check-up. With it left
    alone the planner stays up and its own inputs take the defaults (target age 60 -> 25)."""
    at = skipped_planner
    ss = at.session_state
    before = {k: ss["user_overrides"].get(k) for k in ("YOUR_AGE", "TARGET_RETIREMENT_AGE")}
    claim_before = ss["user_overrides"].get("SS_CLAIM_AGE")
    assert before["TARGET_RETIREMENT_AGE"] == 60 and claim_before == 67        # the hosted sample
    mp = pytest.MonkeyPatch()
    try:
        assert _replay_defaults(mp, at, leave) > 100
        at.run()
    finally:
        mp.undo()
    assert not at.exception, at.exception
    ss = at.session_state
    after = {k: ss["user_overrides"].get(k) for k in ("YOUR_AGE", "TARGET_RETIREMENT_AGE")}
    assert after == before
    assert ss["user_overrides"].get("SS_CLAIM_AGE") == claim_before
    assert ss["app_mode"] == "full"


# --------------------------------------------------------------------------
# (c) A replaced run: the keys were written, then the run stopped before the widgets drew
# --------------------------------------------------------------------------

def _replaced_run_script():
    import streamlit as st
    from utils import widget_guard
    widget_guard.install(st)
    if "written" not in st.session_state:
        st.session_state["written"] = True
        st.session_state["s"] = 63
        st.session_state["n"] = 41
        st.session_state["t"] = True
        st.session_state["b"] = "Beta"
        st.stop()                                    # the writing run is replaced before it draws
    st.slider("S", 18, 90, key="s")
    st.number_input("N", 0, 100, key="n")
    st.toggle("T", key="t")
    st.selectbox("B", ["Alpha", "Beta", "Gamma"], key="b")


def test_a_key_written_in_a_run_that_was_replaced_still_mounts_with_its_value(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.syspath_prepend(_UI)
    at = AppTest.from_function(_replaced_run_script, default_timeout=60).run()
    assert not at.exception, at.exception
    assert not at.slider and not at.toggle                       # nothing drew in the first run
    at.run()
    assert not at.exception, at.exception
    assert at.slider[0].proto.default == [63] and at.slider[0].value == 63
    assert at.number_input[0].proto.default == 41 and at.number_input[0].value == 41
    assert at.toggle[0].proto.default is True
    assert at.selectbox[0].proto.default == 1 and at.selectbox[0].value == "Beta"


# --------------------------------------------------------------------------
# (d) The guard, per widget type
# --------------------------------------------------------------------------

class _State(dict):
    """A stand-in for ``st.session_state``."""


def _own(name, args=(), kwargs=None, value=None):
    return wg._own_default(name, tuple(args), dict(kwargs or {}), value)


class TestNumberInput:
    def test_value_replaces_a_keyword_default(self):
        args, kw = _own("number_input", ("N", 0, 100), {"value": 10, "key": "n"}, 41)
        assert kw["value"] == 41 and args == ("N", 0, 100)

    def test_value_replaces_a_positional_default_and_is_not_also_a_keyword(self):
        args, kw = _own("number_input", ("N", 0, 100, 10), {"key": "n"}, 41)
        assert args == ("N", 0, 100, 41) and "value" not in kw

    def test_a_missing_default_is_added(self):
        _, kw = _own("number_input", ("N", 0, 100), {"key": "n"}, 41)
        assert kw["value"] == 41

    def test_ints_stay_ints_and_floats_stay_floats(self):
        assert _own("number_input", ("N", 0, 100), {"key": "n"}, 41.0)[1]["value"] == 41
        assert type(_own("number_input", ("N", 0, 100), {"key": "n"}, 41.0)[1]["value"]) is int
        _, kw = _own("number_input", ("N", 0.0, 1.0), {"key": "n", "step": 0.01}, 1)
        assert kw["value"] == 1.0 and type(kw["value"]) is float

    def test_a_box_with_no_bounds_stays_a_float_box(self):
        _, kw = _own("number_input", ("N",), {"key": "n"}, 5)
        assert kw["value"] == 5.0 and type(kw["value"]) is float

    def test_one_int_bound_makes_an_int_box(self):
        _, kw = _own("number_input", ("N",), {"key": "n", "min_value": 0}, 5.0)
        assert type(kw["value"]) is int

    def test_mixed_types_are_left_to_the_caller(self):
        args, kw = _own("number_input", ("N", 0, 1.0), {"key": "n"}, 0.5)
        assert "value" not in kw

    def test_none_is_skipped(self):
        assert "value" not in _own("number_input", ("N", 0, 100), {"key": "n"}, None)[1]

    def test_an_explicit_value_none_means_may_be_empty(self):
        _, kw = _own("number_input", ("N", 0, 100), {"key": "n", "value": None}, 5)
        assert kw["value"] is None

    def test_out_of_range_or_not_a_number_is_skipped(self):
        assert "value" not in _own("number_input", ("N", 0, 100), {"key": "n"}, 500)[1]
        assert "value" not in _own("number_input", ("N", 0, 100), {"key": "n"}, "x")[1]
        assert "value" not in _own("number_input", ("N", 0, 100), {"key": "n"}, True)[1]
        assert "value" not in _own("number_input", ("N", 0, 100), {"key": "n"}, float("nan"))[1]


class TestSlider:
    def test_int_slider_positional_and_keyword(self):
        args, kw = _own("slider", ("S", 18, 90, 30), {"key": "s"}, 63)
        assert args == ("S", 18, 90, 63) and "value" not in kw
        _, kw = _own("slider", ("S", 18, 90), {"key": "s", "value": 30}, 63)
        assert kw["value"] == 63

    def test_cast_to_the_type_of_the_bounds(self):
        _, kw = _own("slider", ("S", 0.0, 1.0), {"key": "s", "step": 0.01}, 1)
        assert type(kw["value"]) is float
        _, kw = _own("slider", ("S", 0, 10), {"key": "s"}, 4.0)
        assert type(kw["value"]) is int

    def test_a_pair_stays_a_pair(self):
        _, kw = _own("slider", ("S", 0, 100), {"key": "s", "value": (10, 20)}, (30, 40))
        assert kw["value"] == (30, 40)
        _, kw = _own("slider", ("S", 0.0, 1.0), {"key": "s"}, [0, 1])
        assert kw["value"] == [0.0, 1.0] and all(type(v) is float for v in kw["value"])

    def test_a_bad_pair_or_out_of_range_is_skipped(self):
        assert "value" not in _own("slider", ("S", 0, 100), {"key": "s"}, (40, 30))[1]
        assert "value" not in _own("slider", ("S", 0, 100), {"key": "s"}, (1, 2, 3))[1]
        assert "value" not in _own("slider", ("S", 0, 100), {"key": "s"}, 500)[1]

    def test_dates_and_times_pass_unchanged(self):
        d0, d1, d = datetime.date(2020, 1, 1), datetime.date(2020, 12, 31), datetime.date(2020, 6, 1)
        _, kw = _own("slider", ("S", d0, d1), {"key": "s"}, d)
        assert kw["value"] is d
        t0, t1 = datetime.time(8), datetime.time(18)
        _, kw = _own("slider", ("S",), {"key": "s", "min_value": t0, "max_value": t1}, (t0, t1))
        assert kw["value"] == (t0, t1)

    def test_none_is_skipped(self):
        assert "value" not in _own("slider", ("S", 0, 100), {"key": "s"}, None)[1]


class TestToggleAndCheckbox:
    @pytest.mark.parametrize("name", ["toggle", "checkbox"])
    def test_bool_positional_and_keyword(self, name):
        args, kw = _own(name, ("T", False), {"key": "t"}, True)
        assert args == ("T", True) and "value" not in kw
        _, kw = _own(name, ("T",), {"key": "t"}, True)
        assert kw["value"] is True

    @pytest.mark.parametrize("name", ["toggle", "checkbox"])
    def test_none_and_non_bool_are_skipped(self, name):
        assert "value" not in _own(name, ("T",), {"key": "t"}, None)[1]
        assert "value" not in _own(name, ("T",), {"key": "t"}, "yes")[1]
        assert "value" not in _own(name, ("T",), {"key": "t"}, 1)[1]


class TestRadioAndSelectbox:
    OPTIONS = ["Alpha", "Beta", "Gamma"]

    @pytest.mark.parametrize("name", ["radio", "selectbox"])
    def test_index_of_the_value(self, name):
        _, kw = _own(name, ("L", self.OPTIONS), {"key": "k"}, "Gamma")
        assert kw["index"] == 2

    @pytest.mark.parametrize("name", ["radio", "selectbox"])
    def test_positional_index_is_replaced_not_duplicated(self, name):
        args, kw = _own(name, ("L", self.OPTIONS, 0), {"key": "k"}, "Beta")
        assert args == ("L", self.OPTIONS, 1) and "index" not in kw

    @pytest.mark.parametrize("name", ["radio", "selectbox"])
    def test_index_keyword_replaced(self, name):
        _, kw = _own(name, ("L", self.OPTIONS), {"key": "k", "index": 0}, "Beta")
        assert kw["index"] == 1

    @pytest.mark.parametrize("name", ["radio", "selectbox"])
    def test_skipped_cases(self, name):
        assert "index" not in _own(name, ("L", self.OPTIONS), {"key": "k"}, "Delta")[1]      # not an option
        assert "index" not in _own(name, ("L", self.OPTIONS), {"key": "k"}, None)[1]
        assert _own(name, ("L", self.OPTIONS), {"key": "k", "index": None}, "Beta")[1]["index"] is None
        gen = (o for o in self.OPTIONS)
        assert "index" not in _own(name, ("L", gen), {"key": "k"}, "Beta")[1]                 # a generator is not read
        assert list(gen) == self.OPTIONS                                                     # and not consumed

    def test_accept_new_options_is_skipped(self):
        _, kw = _own("selectbox", ("L", self.OPTIONS), {"key": "k", "accept_new_options": True}, "Beta")
        assert "index" not in kw

    def test_format_func_does_not_matter_only_raw_equality(self):
        _, kw = _own("radio", ("L", [10, 20, 30]), {"key": "k", "format_func": lambda v: f"${v}"}, 20)
        assert kw["index"] == 1

    def test_tuple_range_and_dict_options(self):
        assert _own("radio", ("L", ("a", "b")), {"key": "k"}, "b")[1]["index"] == 1
        assert _own("radio", ("L", range(3, 6)), {"key": "k"}, 5)[1]["index"] == 2
        assert _own("radio", ("L", {"x": 1, "y": 2}), {"key": "k"}, "y")[1]["index"] == 1

    def test_options_given_by_keyword(self):
        _, kw = _own("radio", ("L",), {"key": "k", "options": self.OPTIONS}, "Beta")
        assert kw["index"] == 1


class TestMultiselectAndPills:
    OPTIONS = ["a", "b", "c"]

    def test_multiselect_default_positional_and_keyword(self):
        args, kw = _own("multiselect", ("L", self.OPTIONS, ["a"]), {"key": "k"}, ["b", "c"])
        assert args == ("L", self.OPTIONS, ["b", "c"]) and "default" not in kw
        _, kw = _own("multiselect", ("L", self.OPTIONS), {"key": "k"}, ["b"])
        assert kw["default"] == ["b"]

    def test_multiselect_skips(self):
        assert "default" not in _own("multiselect", ("L", self.OPTIONS), {"key": "k"}, ["z"])[1]
        assert "default" not in _own("multiselect", ("L", self.OPTIONS), {"key": "k"}, None)[1]
        assert "default" not in _own("multiselect", ("L", self.OPTIONS),
                                     {"key": "k", "max_selections": 1}, ["a", "b"])[1]
        assert _own("multiselect", ("L", self.OPTIONS), {"key": "k"}, [])[1]["default"] == []

    @pytest.mark.parametrize("name", ["pills", "segmented_control"])
    def test_pills_default_is_keyword_only(self, name):
        args, kw = _own(name, ("L", self.OPTIONS), {"key": "k"}, "b")
        assert args == ("L", self.OPTIONS) and kw["default"] == "b"
        _, kw = _own(name, ("L", self.OPTIONS), {"key": "k", "selection_mode": "multi"}, ["a", "c"])
        assert kw["default"] == ["a", "c"]

    @pytest.mark.parametrize("name", ["pills", "segmented_control"])
    def test_pills_skips(self, name):
        assert "default" not in _own(name, ("L", self.OPTIONS), {"key": "k"}, "z")[1]
        assert "default" not in _own(name, ("L", self.OPTIONS), {"key": "k"}, ["a"])[1]      # single mode, a list
        assert "default" not in _own(name, ("L", self.OPTIONS),
                                     {"key": "k", "selection_mode": "multi"}, "a")[1]
        assert "default" not in _own(name, ("L", self.OPTIONS),
                                     {"key": "k", "selection_mode": "multi", "max_selections": 1}, ["a", "b"])[1]


class TestSelectSlider:
    OPTIONS = ["S", "M", "L", "XL"]

    def test_value_positional_and_keyword(self):
        args, kw = _own("select_slider", ("L", self.OPTIONS, "S"), {"key": "k"}, "L")
        assert args == ("L", self.OPTIONS, "L") and "value" not in kw
        _, kw = _own("select_slider", ("L", self.OPTIONS), {"key": "k"}, "M")
        assert kw["value"] == "M"

    def test_a_range_is_kept(self):
        _, kw = _own("select_slider", ("L", self.OPTIONS), {"key": "k"}, ("M", "XL"))
        assert kw["value"] == ("M", "XL")

    def test_skips(self):
        assert "value" not in _own("select_slider", ("L", self.OPTIONS), {"key": "k"}, "Q")[1]
        assert "value" not in _own("select_slider", ("L", self.OPTIONS), {"key": "k"}, ("M", "Q"))[1]
        assert "value" not in _own("select_slider", ("L", self.OPTIONS), {"key": "k"}, None)[1]


class TestText:
    @pytest.mark.parametrize("name", ["text_input", "text_area"])
    def test_value_positional_and_keyword(self, name):
        args, kw = _own(name, ("L", "old"), {"key": "k"}, "Car loan")
        assert args == ("L", "Car loan") and "value" not in kw
        _, kw = _own(name, ("L",), {"key": "k"}, "Car loan")
        assert kw["value"] == "Car loan"

    @pytest.mark.parametrize("name", ["text_input", "text_area"])
    def test_an_empty_string_is_a_value(self, name):
        assert _own(name, ("L", "old"), {"key": "k"}, "")[0] == ("L", "")

    @pytest.mark.parametrize("name", ["text_input", "text_area"])
    def test_skips(self, name):
        assert "value" not in _own(name, ("L",), {"key": "k"}, None)[1]
        assert "value" not in _own(name, ("L",), {"key": "k"}, 5)[1]                     # not a string
        assert _own(name, ("L",), {"key": "k", "value": None}, "x")[1]["value"] is None  # may be empty
        assert "value" not in _own(name, ("L",), {"key": "k", "max_chars": 3}, "abcd")[1]
        assert _own(name, ("L",), {"key": "k", "max_chars": 4}, "abcd")[1]["value"] == "abcd"
        assert "value" not in _own(name, ("L", "", 3), {"key": "k"}, "abcd")[1]          # positional max_chars


def test_a_held_value_the_cast_would_change_is_skipped():
    assert "value" not in _own("number_input", ("N",), {"key": "n", "max_value": 10}, 2.5)[1]
    assert "value" not in _own("slider", ("S",), {"key": "s"}, 2.5)[1]
    assert "value" not in _own("slider", ("S",), {"key": "s"}, (1.5, 2))[1]
    assert _own("number_input", ("N",), {"key": "n", "max_value": 10}, 2.0)[1]["value"] == 2


def test_unknown_widget_is_untouched():
    args, kw = ("L",), {"key": "k"}
    assert wg._own_default("date_input", args, kw, "x") == (args, kw)


def test_the_callers_arguments_are_not_changed_in_place():
    args, kw = ("N", 0, 100, 10), {"key": "n"}
    wg._own_default("number_input", args, kw, 41)
    assert args == ("N", 0, 100, 10) and kw == {"key": "n"}


def test_the_wrapper_never_crashes_when_the_default_cannot_be_set(monkeypatch):
    def boom(*a):
        raise RuntimeError("boom")
    monkeypatch.setitem(wg._OWN_DEFAULT, "number_input", boom)
    seen = {}

    class FakeSt:
        session_state = {"n": 5}

    def original(*args, **kwargs):
        seen["args"], seen["kwargs"] = args, kwargs
        return 5
    guarded = wg._wrap(FakeSt, original, lambda *a: None, "number_input")
    assert guarded("N", 0, 100, key="n") == 5
    assert seen["args"] == ("N", 0, 100) and seen["kwargs"] == {"key": "n"}


# --------------------------------------------------------------------------
# The element id does not depend on the injected default
# --------------------------------------------------------------------------

def _id_script():
    import streamlit as st
    from utils import widget_guard
    widget_guard.install(st)
    ss = st.session_state
    ss.setdefault("ids", [])
    ids = []
    st.slider("S", 18, 90, 30, key="s")
    st.number_input("N", 0, 100, key="n")
    st.toggle("T", key="t")
    st.checkbox("C", key="c")
    st.radio("R", ["a", "b", "c"], key="r")
    st.selectbox("B", ["a", "b", "c"], key="b")
    st.multiselect("M", ["a", "b", "c"], key="m")
    st.select_slider("SS", ["a", "b", "c"], key="ss")
    st.session_state["_seen"] = True


def test_the_element_id_is_the_same_whatever_default_is_injected(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.syspath_prepend(_UI)
    at = AppTest.from_function(_id_script, default_timeout=60).run()
    assert not at.exception, at.exception

    def ids(at):
        return {w.key: w.id for coll in (at.slider, at.number_input, at.toggle, at.checkbox, at.radio,
                                         at.selectbox, at.multiselect, at.select_slider) for w in coll}
    first = ids(at)
    assert len(first) == 8
    at.session_state["s"], at.session_state["n"], at.session_state["t"] = 77, 12, True
    at.session_state["c"], at.session_state["r"], at.session_state["b"] = True, "c", "b"
    at.session_state["m"], at.session_state["ss"] = ["a", "c"], "c"
    at.run()
    assert not at.exception, at.exception
    assert at.slider[0].proto.default == [77]                    # the default really changed
    assert at.radio[0].proto.default == 2
    assert ids(at) == first


# --------------------------------------------------------------------------
# (e) The config option, and no Streamlit warning for a written key
# --------------------------------------------------------------------------

def test_the_config_file_turns_off_the_duplication_warning():
    import toml
    cfg = toml.load(os.path.join(_ROOT, ".streamlit", "config.toml"))
    assert cfg["global"]["disableWidgetStateDuplicationWarning"] is True


def test_a_written_key_shows_no_session_state_api_warning(monkeypatch):
    """AppTest reads ``.streamlit/config.toml`` from the working directory (the repo root for
    pytest), so no test needs to set the option itself."""
    from streamlit import config
    from streamlit.elements.lib import policies
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(_ROOT)
    config.get_config_options(force_reparse=True)                # read the file from the repo root
    monkeypatch.setattr(policies, "_shown_default_value_warning", False)
    monkeypatch.syspath_prepend(_UI)
    assert config.get_option("global.disableWidgetStateDuplicationWarning") is True

    def script():
        import streamlit as st
        from utils import widget_guard
        widget_guard.install(st)
        st.session_state.setdefault("s", 63)
        st.slider("S", 18, 90, 30, key="s")
        st.toggle("T", value=False, key="t")
    at = AppTest.from_function(script, default_timeout=60)
    at.session_state["t"] = True
    at.run()
    assert not at.exception, at.exception
    assert not [w for w in at.warning if "Session State API" in w.value]
    assert at.slider[0].proto.default == [63] and at.toggle[0].proto.default is True


# --------------------------------------------------------------------------
# A held value survives a change of range or options; a form is left alone
# --------------------------------------------------------------------------

def _range_script():
    import streamlit as st
    from utils import widget_guard
    widget_guard.install(st)
    st.slider("S", 0, st.session_state.get("hi", 100), key="s")
    st.selectbox("B", st.session_state.get("opts", ["a", "b"]), key="b")
    st.pills("P", st.session_state.get("opts", ["a", "b"]), key="p")


def test_a_held_value_is_kept_when_the_range_or_the_options_change(monkeypatch):
    """Streamlit resets a widget to the caller's default when min/max/options change. The guard
    reads the session value first, so the widget now keeps what it held while that still fits."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.syspath_prepend(_UI)
    at = AppTest.from_function(_range_script, default_timeout=60)
    at.session_state["s"], at.session_state["b"], at.session_state["p"] = 50, "b", "b"
    at.run()
    assert not at.exception, at.exception
    at.session_state["hi"], at.session_state["opts"] = 90, ["a", "b", "c"]
    at.run()
    assert not at.exception, at.exception
    assert at.slider[0].value == 50 and at.slider[0].proto.default == [50]
    assert at.selectbox[0].value == "b" and at.selectbox[0].proto.default == 1
    assert list(at.get("button_group")[0].proto.default) == [1]
    at.session_state["hi"], at.session_state["opts"] = 40, ["x", "y"]       # no longer fits
    at.run()
    assert not at.exception, at.exception
    assert at.slider[0].value == 40                                          # moved into range by the fitter
    assert at.selectbox[0].value == "x" and at.selectbox[0].proto.default == 0


def _form_script():
    import streamlit as st
    from utils import widget_guard
    widget_guard.install(st)
    with st.form("f", clear_on_submit=True):
        cols = st.columns(2)
        with cols[0]:
            st.text_input("Name", value="Scenario 2", key="name")
        st.number_input("N", 0, 10, 3, key="n")
        st.form_submit_button("Pin")
    st.text_input("Outside", value="x", key="out")


def test_widgets_inside_a_form_keep_the_callers_default(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.syspath_prepend(_UI)
    at = AppTest.from_function(_form_script, default_timeout=60)
    at.session_state["name"], at.session_state["n"], at.session_state["out"] = "Scenario 1", 7, "typed"
    at.run()
    assert not at.exception, at.exception
    by_key = {w.key: w for w in list(at.text_input) + list(at.number_input)}
    assert by_key["name"].proto.default == "Scenario 2"          # clear_on_submit clears to this
    assert by_key["n"].proto.default == 3
    assert by_key["out"].proto.default == "typed"                # outside a form: the held value
