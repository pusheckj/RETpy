"""Downloaded profiles carry the whole session, not just user_overrides.

The envelope's optional extra/simple/pins siblings (utils.persist shapes)
round-trip through profile_io, save_load downloads and applies them, a file
without them (an older download) clears those sections instead of leaving
the previous profile's values behind, and the personal "My situation"
profile loads its sections the same way. deserialize_overrides keeps
returning just the overrides for every existing caller.
"""
import json
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from components import profile_picker, save_load  # noqa: E402
from utils import persist  # noqa: E402
from utils.profile_io import (  # noqa: E402
    deserialize_overrides,
    deserialize_profile,
    serialize_overrides,
    serialize_profile,
)
from utils.simple_finance import normalize_inputs  # noqa: E402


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


EXTRA = {"le_sex": "Female", "le_age": 44, "le_conditions": ["Diabetes"],
         "ms_rate": 3.5, "wifc_stock": 70}
SIMPLE = {"age": 41, "gross_salary_annual": 123_456,
          "debts": [{"name": "Card", "balance": 1_234, "apr_pct": 9, "min_payment": 50}]}
PINS = [{"name": "Mine", "summary": {"success_rate": 0.9}, "engine_fp": "abc123",
         "saved_at": "2026-12-01T00:00:00",
         "overrides": persist.serialize_full({"YOUR_AGE": 40})}]


def _session_with_sections():
    return State(
        user_overrides={"YOUR_AGE": 41, "TARGET_RETIREMENT_AGE": 55},
        simple_inputs=dict(SIMPLE),
        pinned_scenarios={"Mine": {"summary": {"success_rate": 0.9},
                                   "overrides": {"YOUR_AGE": 40},
                                   "engine_fp": "abc123",
                                   "saved_at": "2026-12-01T00:00:00"}},
        evil_key="nope", wifc_result={"plot": [1, 2]},
        **EXTRA,
    )


def _stale_st():
    return FakeSt(
        user_overrides={"YOUR_AGE": 99},
        le_sex="Male", ms_barista=99_999,
        _widget_pending={"le_sex": "Male", "ms_barista": 99_999},
        simple_inputs={"age": 99}, _simple_inputs_synced={"age": 99},
        pinned_scenarios={"Old": {"summary": {}, "overrides": {"YOUR_AGE": 99}}},
        goal_try=("stamp", "later-3"),
        goal_undo={"label": "x", "prev": {"YOUR_AGE": 98}, "applied": {"YOUR_AGE": 99}},
        results={"stale": True},
    )


# ---------------------------------------------------------------------------
# profile_io: optional envelope siblings
# ---------------------------------------------------------------------------

def test_sections_round_trip_as_envelope_siblings():
    text = serialize_overrides({"YOUR_AGE": 41}, extra=EXTRA, simple=SIMPLE,
                               pins=PINS, label="My situation (A & B)")
    payload = json.loads(text)
    assert payload["extra"] == EXTRA and payload["simple"] == SIMPLE
    assert payload["pins"] == PINS and payload["label"] == "My situation (A & B)"
    profile = deserialize_profile(text)
    assert profile["overrides"] == {"YOUR_AGE": 41}
    assert profile["extra"] == EXTRA and profile["simple"] == SIMPLE
    assert profile["pins"] == PINS and profile["label"] == "My situation (A & B)"
    # The wrapper existing callers use: overrides only, nothing leaks in.
    assert deserialize_overrides(text) == {"YOUR_AGE": 41}
    # And a whole profile re-serializes to the same sections.
    assert deserialize_profile(serialize_profile(profile["overrides"], profile)) == profile


def test_plain_serialize_is_the_old_file_shape():
    payload = json.loads(serialize_overrides({"YOUR_AGE": 41}))
    assert set(payload) == {"version", "app", "saved_at", "overrides"}
    # An explicitly empty section is written empty (absent != empty in the file).
    payload = json.loads(serialize_overrides({}, extra={}, pins=[]))
    assert payload["extra"] == {} and payload["pins"] == []


def test_old_format_and_bare_dict_have_no_sections():
    old = json.dumps({"version": "1.0", "app": "retirement-monte-carlo",
                      "saved_at": "2025-01-01T00:00:00",
                      "overrides": {"YOUR_AGE": 52}})
    assert deserialize_profile(old) == {"overrides": {"YOUR_AGE": 52}}
    assert deserialize_overrides(old) == {"YOUR_AGE": 52}
    # A bare legacy dict: "extra" there is an override key, as it always was.
    bare = json.dumps({"YOUR_AGE": 52, "extra": {"le_sex": "Female"}})
    profile = deserialize_profile(bare)
    assert profile == {"overrides": {"YOUR_AGE": 52, "extra": {"le_sex": "Female"}}}


def test_nested_wrapper_collects_sections_outermost_wins():
    inner = {"version": "1.0", "overrides": {"YOUR_AGE": 41},
             "extra": {"le_sex": "Female"}, "simple": {"age": 41}}
    outer = {"version": "1.0", "overrides": inner, "extra": {"le_sex": "Male"}}
    profile = deserialize_profile(json.dumps(outer))
    assert profile["overrides"] == {"YOUR_AGE": 41}
    assert profile["extra"] == {"le_sex": "Male"}       # outermost layer wins
    assert profile["simple"] == {"age": 41}             # inner-only section kept


def test_malformed_sections_are_dropped_not_fatal():
    payload = {"version": "1.0", "overrides": {"YOUR_AGE": 41},
               "extra": ["not", "a", "dict"], "simple": "junk",
               "pins": {"Mine": {}}, "label": 42}
    assert deserialize_profile(json.dumps(payload)) == {"overrides": {"YOUR_AGE": 41}}
    # The overrides themselves still fail loudly when unreadable.
    with pytest.raises(ValueError):
        deserialize_profile(json.dumps({"version": "1.0", "overrides": [1, 2],
                                        "extra": EXTRA}))
    with pytest.raises(TypeError):
        serialize_overrides({}, extra=[1])
    with pytest.raises(TypeError):
        serialize_overrides({}, pins={"Mine": {}})


# ---------------------------------------------------------------------------
# persist: building and applying sections
# ---------------------------------------------------------------------------

def test_profile_sections_uses_the_persist_allow_list_and_pin_shape():
    sections = persist.profile_sections(_session_with_sections())
    assert sections["extra"] == EXTRA            # evil_key / wifc_result left out
    assert sections["simple"] == SIMPLE
    assert sections["pins"] == PINS
    assert persist.profile_sections(State()) == {}
    # An extra still waiting for its widget counts towards the download.
    pending = State(_widget_pending={"le_sex": "Female", "evil": 1})
    assert persist.profile_sections(pending) == {"extra": {"le_sex": "Female"}}


def test_apply_profile_sections_filters_malformed_contents():
    st = _stale_st()
    persist.apply_profile_sections(st, {
        "extra": {"le_sex": "Female", "evil": 1, "le_conditions": {"x": 1},
                  "ms_rate": [3.5]},
        "simple": {"age": "not a number", "junk": 1},
        "pins": [{"name": 42},
                 {"name": "Bad", "overrides": "{not json"},
                 {"name": "Dict pin", "summary": {"success_rate": 0.5},
                  "overrides": {"YOUR_AGE": 33}}],
    })
    ss = st.session_state
    assert ss["le_sex"] == "Female" and "evil" not in ss
    assert "le_conditions" not in ss and "ms_rate" not in ss   # non-scalars dropped
    assert "ms_barista" not in ss                              # stale extra cleared
    assert ss["simple_inputs"] == normalize_inputs({"age": "not a number"})
    assert list(ss["pinned_scenarios"]) == ["Dict pin"]        # bad pins skipped
    assert ss["pinned_scenarios"]["Dict pin"]["overrides"] == {"YOUR_AGE": 33}


# ---------------------------------------------------------------------------
# save_load: download -> fresh restore, and absent sections clear
# ---------------------------------------------------------------------------

def test_download_then_load_restores_the_whole_session():
    source = _session_with_sections()
    text = serialize_overrides(source["user_overrides"],
                               **persist.profile_sections(source))
    st = _stale_st()
    save_load._apply_restored(st, deserialize_profile(text), "mine.json")
    ss = st.session_state
    assert ss["user_overrides"] == {"YOUR_AGE": 41, "TARGET_RETIREMENT_AGE": 55}
    for key, value in EXTRA.items():
        assert ss[key] == value
    assert "ms_barista" not in ss
    assert "ms_barista" not in ss.get("_widget_pending", {})
    assert ss["simple_inputs"] == normalize_inputs(SIMPLE)
    assert ss["_simple_inputs_synced"] is None
    pins = ss["pinned_scenarios"]
    assert list(pins) == ["Mine"]
    assert pins["Mine"]["summary"] == {"success_rate": 0.9}
    assert pins["Mine"]["overrides"] == {"YOUR_AGE": 40}
    assert pins["Mine"]["engine_fp"] == "abc123"
    assert pins["Mine"]["saved_at"] == "2026-12-01T00:00:00"
    assert "goal_try" not in ss and "goal_undo" not in ss
    assert ss["results"] is None and ss["profile"] == persist.CUSTOM_PROFILE


def test_old_format_load_clears_absent_sections_and_goal_state():
    old = serialize_overrides({"YOUR_AGE": 52})        # no sections at all
    st = _stale_st()
    profile = deserialize_profile(old)
    save_load._apply_restored(st, profile["overrides"], "old.json", sections=profile)
    ss = st.session_state
    assert ss["user_overrides"] == {"YOUR_AGE": 52}
    assert "le_sex" not in ss and "ms_barista" not in ss
    assert not ss.get("_widget_pending")
    assert "simple_inputs" not in ss and ss["_simple_inputs_synced"] is None
    assert ss["pinned_scenarios"] == {}
    assert "goal_try" not in ss and "goal_undo" not in ss


def test_bare_overrides_call_also_clears_sections():
    # Older callers pass just the overrides dict: same clearing.
    st = _stale_st()
    save_load._apply_restored(st, {"YOUR_AGE": 52}, "old.json")
    ss = st.session_state
    assert "simple_inputs" not in ss and ss["pinned_scenarios"] == {}
    assert "le_sex" not in ss and "goal_undo" not in ss


class _RenderSt(FakeSt):
    """Just enough Streamlit for save_load.render, capturing the download."""
    def __init__(self, **state):
        super().__init__(**state)
        self.download = None

    def expander(self, *a, **k):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def download_button(self, label, data, **k):
        self.download = data

    def caption(self, *a, **k):
        pass

    def markdown(self, *a, **k):
        pass

    def success(self, *a, **k):
        pass

    def error(self, *a, **k):
        raise AssertionError(a)

    def button(self, *a, **k):
        return True

    def rerun(self):
        pass


def test_render_downloads_sections_and_load_applies_them(monkeypatch):
    staged = [None]
    monkeypatch.setattr(save_load, "read_file",
                        lambda st, label, key, **k: staged[0])
    source = _RenderSt(**_session_with_sections())
    save_load.render(source)
    payload = json.loads(source.download)
    assert payload["extra"] == EXTRA and payload["simple"] == SIMPLE
    assert payload["pins"] == PINS

    staged[0] = {"name": "mine.json", "text": source.download}
    target = _RenderSt(**_stale_st().session_state)
    save_load.render(target)
    ss = target.session_state
    assert ss["user_overrides"]["YOUR_AGE"] == 41
    assert ss["le_sex"] == "Female" and "ms_barista" not in ss
    assert ss["simple_inputs"]["age"] == 41
    assert list(ss["pinned_scenarios"]) == ["Mine"]
    assert "goal_undo" not in ss
    assert "Loaded 2 inputs from mine.json" in ss["_save_load_msg"]


# ---------------------------------------------------------------------------
# profile_picker: the personal profile's sections
# ---------------------------------------------------------------------------

def test_personal_profile_sections_load_and_apply(tmp_path, monkeypatch):
    path = tmp_path / "mine.json"
    path.write_text(serialize_overrides(
        {"YOUR_AGE": 41}, extra=EXTRA, simple=SIMPLE, pins=PINS,
        label="My situation (A & B)"), encoding="utf-8")
    monkeypatch.delenv("RETIREMENT_SIM_HOSTED", raising=False)
    # The (label, overrides) accessor is unchanged for existing callers.
    assert profile_picker.load_personal_profile(str(path)) == \
        ("My situation (A & B)", {"YOUR_AGE": 41})
    sections = profile_picker.load_personal_sections(str(path))
    assert sections["extra"] == EXTRA and sections["simple"] == SIMPLE
    assert sections["pins"] == PINS

    monkeypatch.setattr(profile_picker, "PERSONAL_PROFILE_SECTIONS", sections)
    st = _stale_st()
    assert profile_picker.apply_personal_sections(st) is True
    ss = st.session_state
    assert ss["le_sex"] == "Female" and "ms_barista" not in ss
    assert ss["simple_inputs"] == normalize_inputs(SIMPLE)
    assert list(ss["pinned_scenarios"]) == ["Mine"]

    # No personal profile: no change at all.
    monkeypatch.setattr(profile_picker, "PERSONAL_PROFILE_SECTIONS", None)
    st = _stale_st()
    assert profile_picker.apply_personal_sections(st) is False
    assert st.session_state["pinned_scenarios"].keys() == {"Old"}


def test_picker_applies_personal_sections_only_for_the_personal_entry():
    import inspect
    src = inspect.getsource(profile_picker.render)
    assert "selected == PERSONAL_PROFILE_LABEL" in src
    assert "apply_personal_sections(st)" in src
    assert 'pop("goal_try"' in src and 'pop("goal_undo"' in src
