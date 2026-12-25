"""AppTest runs of the real app with a pre-seeded browser answer (split from
test_persist.py so CI file shards can parallelize the heavy restore runs;
see tools/ci_test_shard.py WEIGHTS)."""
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


# --------------------------------------------------------------------------
# AppTest: the real app with a pre-seeded browser answer
# --------------------------------------------------------------------------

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
    if hosted:
        monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "1")
    else:
        monkeypatch.delenv("RETIREMENT_SIM_HOSTED", raising=False)
    if profile_env is not None:
        monkeypatch.setenv("RETIREMENT_SIM_PROFILE", str(profile_env))
    at = AppTest.from_file(APP, default_timeout=300)
    at.session_state[ds.STATE_KEY_PREFIX + ds.DEFAULT_KEY] = store
    return at


def test_tab_copy_is_back_before_the_sidebar_and_autorun(monkeypatch):
    prefs = {"theme_mode": "🌙 Dark", "n_simulations": 5000}
    at = _at(monkeypatch, _ready_store(tab=_tab_payload(), prefs=prefs, view_tabs={"mc-tile-deepdives": "Sensitivity"},
                                       narrow=True))
    at.run()
    assert not at.exception
    ss = at.session_state
    assert ss["app_mode"] == "full"
    assert ss["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52
    assert ss["si_comp_customized"] is False
    assert ss["profile"] == persist.CUSTOM_PROFILE
    assert ss["setup"]["step"] == 5 and ss["setup"]["status"] == "active"
    assert ss["n_simulations"] == 5000 and ss["_n_simulations_saved"] == 5000
    assert ss["theme_mode"] == "🌙 Dark"
    assert ss["_view_saved"]["main_view"] == "Spending"
    assert ss["_view_tabs"] == {"mc-tile-deepdives": "Sensitivity"}
    assert ss["_viewport_narrow"] is True
    assert ss["_device_restored"] is True
    # guided setup is showing, on its saved step, not the welcome screen
    assert not [b for b in at.button if b.label == "Open the retirement planner"]


def _owner_file(tmp_path, age=47):
    profile = tmp_path / "owner.json"
    profile.write_text(serialize_overrides(dict(load_sample_household(), TARGET_RETIREMENT_AGE=age)))
    return profile


def test_restore_runs_before_the_sidebar_draws_and_before_the_autorun_starts(monkeypatch):
    """Setup is done, so the sidebar and the first-load simulation both run on the restore run.
    Both must see the browser copy (target age 52), not the preset the session started from."""
    tab = _tab_payload(setup={"status": "done", "step": 0, "seen": []}, view={})   # the planner view, not Spending
    at = _at(monkeypatch, _ready_store(tab=tab, prefs={"n_simulations": 500}))
    # 600 s for this run only: the restore run pays the full autorun at 500
    # sims and measured 310 s and 356 s in CI (2026-12-20), past the 300 s
    # AppTest limit the other persist tests use, so it timed out on both
    # tiered runs while the shard itself finished in ~14 minutes.
    at.run(timeout=600)
    assert not at.exception
    ss = at.session_state
    assert ss["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52
    target = [w for w in at.slider if w.key == "ay_target_age"]
    assert target and target[0].value == 52                    # the sidebar drew the restored value
    assert ss["_autorun_done"] is True and ss["results"] is not None
    from utils.sim_runner import _hashable
    assert ss["last_run_inputs_hash"] == hash((_hashable(ss["user_overrides"]), 500))   # the autorun used it


def test_a_slow_browser_counts_as_continue_and_a_late_answer_still_restores(monkeypatch):
    """After LOAD_TIMEOUT_S the page opens (welcome screen) but the reader stays, so an answer
    that arrives later is used when nothing was edited. Storage is not reported as blocked."""
    import time
    slow = {"status": "loading", "started": time.monotonic() - 10, "read_token": "tok"}
    at = _at(monkeypatch, slow)
    at.run()
    assert not at.exception
    assert [b for b in at.button if b.label == "Open the retirement planner"]     # the page opened
    store = at.session_state[ds.STATE_KEY_PREFIX + ds.DEFAULT_KEY]
    assert store["status"] == "loading" and store["read_token"] == "tok"          # still listening
    assert at.session_state["_device_skip"] is True
    store.update(_ready_store(tab=_tab_payload(setup={"status": "done", "step": 0, "seen": []})))
    store["read_token"] = None
    at.run()
    assert not at.exception
    assert at.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52
    assert at.session_state["app_mode"] == "full"


def test_a_theme_change_after_forget_does_not_write_the_tab_copy_again(monkeypatch):
    at = _at(monkeypatch, _ready_store(tab=_tab_payload(setup={"status": "done", "step": 0, "seen": []}),
                                       prefs={"n_simulations": 500}))
    at.run()
    assert not at.exception
    store = at.session_state[ds.STATE_KEY_PREFIX + ds.DEFAULT_KEY]
    at.session_state["_forgot_pending"] = True                 # what the Forget button leaves behind...
    store["hashes"]["tab"] = None                              # ...with the browser's copy gone
    store["op"] = None
    at.run()
    assert not at.exception
    assert not (store["op"] or {}).get("tab")                  # nothing was edited: nothing is written
    at.session_state["_appearance_saved"] = {"theme_mode": "🌙 Dark"}
    at.run()
    assert not at.exception
    assert not (store["op"] or {}).get("tab")                  # a new theme is not an edit either


def test_tab_copy_in_simple_mode_beats_the_forced_full_mode_for_the_owner(monkeypatch, tmp_path, picker):
    profile = _owner_file(tmp_path)
    picker(monkeypatch, profile)
    tab = {"remember": False, "mode": "simple", "simple": {"age": 44}, "base": persist.file_fp()}
    at = _at(monkeypatch, _ready_store(tab=tab), profile_env=profile, hosted=False)
    at.run()
    assert not at.exception
    assert at.session_state["app_mode"] == "simple"


# Not integration: no real pool/Runtime is needed, and the slow tier is the
# one near its 45-minute cap on slow runners (42m, 2026-12-21) while fast
# shards finish in 10-17m. Two full-app runs at 1000 sims; 600s per run
# like the restore test above -- a run measured past the 300s limit on the
# slow runner while the duplicate run's whole test took 232.7s.
def test_owner_base_match_keeps_the_copy_and_mismatch_loads_the_file(monkeypatch, tmp_path, picker):
    profile = _owner_file(tmp_path, age=47)
    picker(monkeypatch, profile)
    base = persist.file_fp()

    keep = _at(monkeypatch, _ready_store(tab=_tab_payload(base=base, setup={"status": "done", "step": 0, "seen": []})),
               profile_env=profile, hosted=False).run(timeout=600)
    assert not keep.exception
    assert keep.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52
    assert not keep.toast

    stale = _at(monkeypatch, _ready_store(tab=_tab_payload(base="0123456789abcdef")),
                profile_env=profile, hosted=False).run(timeout=600)
    assert not stale.exception
    # the file wins: the browser copy's age (52) is not restored, the file's (47) is shown
    assert stale.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 47
    assert stale.session_state["app_mode"] == "full"                 # the owner's own planner
    assert [t.value for t in stale.toast] == [persist.OWNER_NOTICE]


# Fast tier for the same reason as the owner-base test above (215.5s in the
# passing duplicate run, past the 300s per-run limit in the slow one).
def test_a_file_edit_while_the_server_runs_keeps_the_browser_copy_until_a_restart(monkeypatch, tmp_path, picker):
    """The planner shows the profile as the server loaded it. An edit to the file changes nothing
    until a restart, so a refresh must keep the browser copy and must not claim the file loaded."""
    profile = _owner_file(tmp_path, age=47)
    picker(monkeypatch, profile)
    tab = _tab_payload(base=persist.file_fp(), setup={"status": "done", "step": 0, "seen": []})

    profile.write_text(serialize_overrides(dict(load_sample_household(), TARGET_RETIREMENT_AGE=49)))
    running = _at(monkeypatch, _ready_store(tab=tab), profile_env=profile, hosted=False).run(timeout=600)
    assert not running.exception
    assert running.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52     # browser edits kept
    assert not running.toast                                                          # no false notice

    picker(monkeypatch, profile)                                                      # restart: loads the edit
    restarted = _at(monkeypatch, _ready_store(tab=tab), profile_env=profile, hosted=False).run(timeout=600)
    assert not restarted.exception
    assert restarted.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 49   # the file really loaded
    assert [t.value for t in restarted.toast] == [persist.OWNER_NOTICE]


def test_a_broken_copy_shows_the_failed_text_and_drops_the_tab_copy(monkeypatch):
    # inputs are unreadable but the mode and setup parts are fine: those stay, and the toast says
    # "all", not "fresh" (a part restored, so the visitor is told to check, not that nothing came back)
    dropped = []
    real_drop = ds.drop_tab
    monkeypatch.setattr(ds, "drop_tab", lambda st, *a, **k: (dropped.append(True), real_drop(st, *a, **k))[1])
    at = _at(monkeypatch, _ready_store(tab=_tab_payload(full="{not json")))
    at.run()
    assert not at.exception
    assert [t.value for t in at.toast] == [persist.RESTORE_FAILED]
    assert "starting fresh" not in persist.RESTORE_FAILED.lower()
    assert at.session_state["user_overrides"] != {}                 # the preset seed, not a crash
    assert at.session_state["app_mode"] == "full"                   # the parts that restored stay
    assert at.session_state["setup"]["step"] == 5
    store = at.session_state[ds.STATE_KEY_PREFIX + ds.DEFAULT_KEY]
    assert dropped == [True]                                         # the bad copy was removed...
    assert store["tab"] is not None and store["tab"]["full"] != "{not json"   # ...and a fresh one saved


def test_a_profile_switch_does_not_restore_twice(monkeypatch):
    at = _at(monkeypatch, _ready_store(tab=_tab_payload(setup={"status": "done", "step": 0, "seen": []})))
    at.run()
    assert not at.exception
    assert at.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 52
    at.session_state["ay_target_age"] = 49          # an edit in the sidebar
    at.run()
    assert at.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 49
    assert at.session_state["_device_restored"] is True
    for key in ("_view_saved", "_viewport_narrow", "_view_tabs", "_persist_seed_sig"):
        assert key in persist.PRESERVED_KEYS


def test_preserved_keys_are_in_the_profile_picker_preserve_set():
    import inspect
    from components import profile_picker
    src = inspect.getsource(profile_picker)
    for key in persist.PRESERVED_KEYS:
        assert f'"{key}"' in src, key


def test_prefs_apply_for_a_visitor_with_no_saved_inputs(monkeypatch):
    at = _at(monkeypatch, _ready_store(prefs={"theme_mode": "🌙 Dark"}))
    at.run()
    assert not at.exception
    assert at.session_state["theme_mode"] == "🌙 Dark"
    assert [b.label for b in at.button if b.label == "Open the retirement planner"]   # still the welcome screen


def test_restored_main_view_opens_the_spending_view_without_a_streamlit_warning(monkeypatch):
    tab = _tab_payload(setup={"status": "done", "step": 0, "seen": []}, view={"main_view": "Spending"})
    at = _at(monkeypatch, _ready_store(tab=tab))
    at.run()
    assert not at.exception
    assert at.session_state["main_view"] == "Spending"
    assert not [w for w in at.warning if "main_view" in w.value]

