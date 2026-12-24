"""What the app keeps in the visitor's browser, and how it comes back after a refresh.

Pure helpers with no Streamlit import at module level, so every rule is unit-testable.
The transport (sessionStorage, localStorage, one reader round trip) is
``utils/device_store.py``. The full design is in ``perf/persistence_design.md``.

Three things are built from the session each run:

* the tab copy (always on): the visitor's inputs, mode, setup step, pinned scenarios and a
  little view state. A refresh keeps it. Closing the tab erases it.
* the device copy (only while "Remember me on this device" is on): the same, without the view
  state. It stays after the tab closes.
* display prefs (always on, no inputs): theme, font, palette and simulation count.

At start-up ``pick`` chooses one copy (tab, then device, then the owner's profile file) and
``apply`` puts it back before the sidebar and the auto-run draw. Each part is restored in its
own try, so one bad part never drops the others.

Never saved: results, uploaded statements, the salted input hash, the browser-compute and lazy-load
flags, undo stacks, and every widget key that ``DIRECT_MAPPINGS`` already mirrors from the inputs
(saving both would give two sources of truth).
"""
from __future__ import annotations

import functools
import hashlib
import json
from typing import Any, Iterable, Mapping

CAP_BYTES = 200_000                  # one stored item; pins go first when it is over, then the view
MAX_PINS = 10
CUSTOM_PROFILE = "Custom (keep current values)"

OWNER_NOTICE = "Your profile file changed, so the planner loaded it. Your earlier browser copy was replaced."
RESTORE_FAILED = "We couldn't bring back all of your last inputs. Please check your numbers."

# Plain session keys this module relies on across a profile switch (the profile picker
# wipes every key that is not in its preserve set).
PRESERVED_KEYS = ("_view_saved", "_viewport_narrow", "_view_tabs", "_persist_seed_sig", "_persist_base",
                  "_main_view_default")

# Restored values of widgets that are not drawn on the restore run (a lazy tile, a closed section):
# {widget key: value}. Not preserved across a profile switch, which resets those inputs on purpose.
PENDING_KEY = "_widget_pending"

# Inputs that are not in user_overrides but belong to the visitor.
_EXTRA_PREFIXES = ("le_",)
_EXTRA_NAMES = ("ms_rate", "ms_barista",
                "wifc_scenario", "wifc_stock", "wifc_spend", "wifc_savings", "wifc_fee", "wifc_infl",
                "wifc_ss", "wifc_ss_claim")
_VIEW_NAMES = ("main_view", "tax_tab_view")
_VIEW_SUFFIXES = ("_dollars", "_dollars_mode")
_APPEARANCE_KEYS = ("theme_mode", "font_choice", "palette_choice")
_HIDE_AMOUNTS = "hide_amounts"       # utils.privacy.KEY: kept with the display prefs
_SETUP_KEYS = ("status", "step", "seen", "checkup")
MAIN_VIEW_DEFAULT = "Retirement plan"


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _plain(value: Any) -> Any:
    """JSON round trip that also turns numpy numbers into plain ones."""
    def fallback(obj):
        item = getattr(obj, "item", None)
        if callable(item):
            return item()
        return str(obj)
    return json.loads(json.dumps(value, default=fallback, ensure_ascii=False))


def _is_scalar_or_str_list(value: Any) -> bool:
    if isinstance(value, (str, int, float, bool)):
        return True
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def engine_fp() -> str:
    """Fingerprint of the model code (a pin made with other code is out of date)."""
    try:
        from utils import disk_cache
        return disk_cache.engine_fingerprint()
    except Exception:
        return ""


def serialize_full(overrides: dict) -> str:
    """The inputs as the same JSON text a profile download holds (it loads with
    ``deserialize_overrides``), minus the timestamp and with sorted keys, so two
    builds of the same inputs are the same text and the same hash."""
    from utils import profile_io
    envelope = {"version": profile_io.SCHEMA_VERSION, "app": profile_io.APP_TAG,
                "overrides": profile_io._stringify_keys(overrides)}
    return json.dumps(envelope, default=str, sort_keys=True, separators=(",", ":"))


def file_fp_of(path: str) -> str | None:
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()[:16]
    except OSError:
        return None


def file_fp() -> str | None:
    """Short hash of the owner's profile as this server loaded it, or None when hosted or there
    was no file. It is the hash of the bytes ``profile_picker`` read at start-up, not of the
    file on disk now: the planner shows what was loaded, so an edit made while the server runs
    changes nothing until a restart (and a browser copy made before it stays valid)."""
    try:
        from utils.hosting import is_hosted
        if is_hosted():
            return None
        from components import profile_picker
        return profile_picker.PERSONAL_PROFILE_FP
    except Exception:
        return None


# --------------------------------------------------------------------------
# Building what gets saved
# --------------------------------------------------------------------------

def _extras(state: Mapping) -> dict:
    out = {}
    for key in list(state.keys()):
        if not isinstance(key, str):
            continue
        if (key in _EXTRA_NAMES or key.startswith(_EXTRA_PREFIXES)) and _is_scalar_or_str_list(state[key]):
            out[key] = state[key]
    return out


def _pins(state: Mapping) -> list:
    pins = state.get("pinned_scenarios")
    if not isinstance(pins, dict) or not pins:
        return []
    current = engine_fp()
    out = []
    for name, entry in list(pins.items())[-MAX_PINS:]:
        if not isinstance(entry, dict):
            continue
        overrides = entry.get("overrides")
        pin = {"name": str(name), "summary": _plain(entry.get("summary") or {}),
               "engine_fp": entry.get("engine_fp") or current}
        if isinstance(overrides, dict):
            pin["overrides"] = serialize_full(overrides)
        if isinstance(entry.get("saved_at"), str):
            pin["saved_at"] = entry["saved_at"]
        out.append(pin)
    return out


def trim(payload: dict, cap: int = CAP_BYTES) -> dict:
    """Drop optional parts until the payload fits: pins first, then the view.
    The inputs are never dropped (a payload that still does not fit is not stored)."""
    for part in ("pins", "view"):
        if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) <= cap:
            break
        payload.pop(part, None)
    return payload


def _is_view_key(key: Any) -> bool:
    return isinstance(key, str) and (key in _VIEW_NAMES or key.endswith(_VIEW_SUFFIXES))


def _view_default(key: str) -> str:
    """What the widget shows when nothing was chosen (a value equal to it is not worth saving)."""
    if key == "main_view":
        return MAIN_VIEW_DEFAULT
    if key == "tax_tab_view":
        return "Dollar amount"
    return "Today's $"


def mirror_view(state: Mapping) -> dict:
    """The view choices (main view, Today's/Future $ radios, tax view) as a plain dict. Streamlit
    drops a widget's value on any run that does not draw it, so the last seen value is kept here
    and a value is replaced only when the widget is drawn with a new one. A choice equal to the
    widget's default is left out, so a tile that merely draws for the first time saves nothing."""
    saved = dict(state.get("_view_saved") or {})
    for key in list(state.keys()):
        if _is_view_key(key) and isinstance(state[key], str):
            if state[key] == _view_default(key):
                saved.pop(key, None)
            else:
                saved[key] = state[key]
    return saved


def main_view_default(state) -> str:
    """The option the main view control opens on. A widget with a default gets a new identity
    when the default changes, so the default only moves on a run that starts with the control
    gone from the session (it was not drawn on the last run): then it follows the last choice."""
    if "main_view" not in state:
        last = (state.get("_view_saved") or {}).get("main_view")
        state["_main_view_default"] = last if isinstance(last, str) else None
    return state.get("_main_view_default") or MAIN_VIEW_DEFAULT


def pend(state, key: str, value: Any) -> None:
    """Put a restored value into a widget's key and remember it for ``reapply_view``."""
    state[key] = value
    pending = state.get(PENDING_KEY)
    if not isinstance(pending, dict):
        pending = state[PENDING_KEY] = {}
    pending[key] = value


def reapply_view(state) -> None:
    """Call at the start of every script run and fragment rerun, before any widget is drawn.

    A value set through ``session_state`` reaches the browser only with the run that sets it. A
    restored value for a widget that is not drawn until later (a lazy tile) is old state by
    then: Streamlit returns it to the code but tells the browser nothing, so the widget shows
    its default while the code uses the restored value. So each restored value is assigned
    again on every run until the visitor picks another one. Seeing a different value in the
    session means they did, and that value is the one to keep from then on.

    Saved view choices (``_view_saved``) get the same treatment: a choice made in this session
    is held like a restored one, so a tile that closes and opens again shows what the code uses."""
    pending = state.get(PENDING_KEY)
    saved = state.get("_view_saved")
    if isinstance(saved, dict):
        for key, value in saved.items():
            if key != "main_view" and _is_view_key(key) and isinstance(value, str):
                if not isinstance(pending, dict):
                    pending = state[PENDING_KEY] = {}
                pending.setdefault(key, value)
    if not isinstance(pending, dict):
        return
    for key in list(pending):
        if key in state and state[key] != pending[key]:
            pending[key] = state[key]
        try:
            state[key] = pending[key]
        except Exception:               # the widget was already drawn in this run: leave it
            pass


def build_prefs(state: Mapping) -> dict:
    saved = state.get("_appearance_saved")
    prefs = {k: saved[k] for k in _APPEARANCE_KEYS if isinstance(saved, dict) and isinstance(saved.get(k), str)}
    sims = state.get("_n_simulations_saved")
    if isinstance(sims, int) and not isinstance(sims, bool):
        prefs["n_simulations"] = sims
    if state.get(_HIDE_AMOUNTS) is True:          # only when on: unchanged prefs for everyone else
        prefs[_HIDE_AMOUNTS] = True
    return prefs


def build_payload(state: Mapping) -> tuple:
    """``(tab, device, prefs)`` for this run. ``tab`` is None until a version is chosen
    (so a welcome-screen visit never hides a remembered copy), ``device`` is None unless
    Remember me is on. No timestamps or counters, so equal inputs give equal hashes."""
    prefs = build_prefs(state)
    mode = state.get("app_mode")
    if mode not in ("simple", "full", "education"):
        return None, None, prefs
    remember = bool(state.get("remember_device"))
    payload: dict = {"remember": remember, "mode": mode}
    if isinstance(state.get("simple_inputs"), dict):
        payload["simple"] = _plain(state["simple_inputs"])
    overrides = state.get("user_overrides")
    if mode == "education":
        # Lessons only: carry the le_ extras (learning progress) and the
        # full plan untouched, so switching back loses nothing.
        if isinstance(overrides, dict):
            payload["full"] = serialize_full(overrides)
            payload["comp_customized"] = bool(state.get("si_comp_customized"))
        extra = _extras(state)
        if extra:
            payload["extra"] = _plain(extra)
    if (mode == "full" or state.get("_full_touched")) and isinstance(overrides, dict):
        payload["full"] = serialize_full(overrides)
        payload["comp_customized"] = bool(state.get("si_comp_customized"))
        extra = _extras(state)
        if extra:
            payload["extra"] = _plain(extra)
    setup = state.get("setup")
    if isinstance(setup, dict):
        payload["setup"] = {k: setup.get(k) for k in _SETUP_KEYS}
    pins = _pins(state)
    if pins:
        payload["pins"] = pins
    base = state.get("_persist_base")
    if isinstance(base, str) and base:
        payload["base"] = base
    device = trim(dict(payload)) if remember else None
    view = state.get("_view_saved")
    if isinstance(view, dict) and view:
        payload["view"] = _plain(view)
    return trim(payload), device, prefs


def profile_sections(state: Mapping) -> dict:
    """The ``extra``/``simple``/``pins`` sections of a downloaded profile, built
    from the session with the same allow-list and pin shape as the browser
    copy. A section with nothing in it is left out: loading a profile clears
    an absent section, so "none" and "absent" restore the same way. Restored
    extras still waiting for their widget (``_widget_pending``) count too, so
    downloading before that widget next draws does not drop them."""
    sections: dict = {}
    pending = state.get(PENDING_KEY)
    merged = dict(pending) if isinstance(pending, dict) else {}
    merged.update(state)
    extra = _extras(merged)
    if extra:
        sections["extra"] = _plain(extra)
    if isinstance(state.get("simple_inputs"), dict):
        sections["simple"] = _plain(state["simple_inputs"])
    pins = _pins(state)
    if pins:
        sections["pins"] = pins
    return sections


# --------------------------------------------------------------------------
# Choosing a copy
# --------------------------------------------------------------------------

def pick(tab: Any, device: Any, fp: str | None = None) -> tuple:
    """``(source, data)``: the tab copy, else the device copy (if Remember me was on), else
    nothing. ``("file", None)`` means a copy exists but the owner's profile file changed
    after it was made (its ``base`` differs from ``fp``), so the file wins."""
    for source, data in (("tab", tab), ("device", device)):
        if not isinstance(data, dict) or not data:
            continue
        if source == "device" and not data.get("remember"):
            continue
        base = data.get("base")
        if fp and isinstance(base, str) and base and base != fp:
            return "file", None
        return source, data
    return "none", None


# --------------------------------------------------------------------------
# Putting a copy back
# --------------------------------------------------------------------------

def _apply_remember(st, data: dict, source: str) -> None:
    st.session_state["remember_device"] = bool(data.get("remember"))


def _apply_mode(st, data: dict, source: str) -> None:
    if data.get("mode") in ("simple", "full", "education"):
        st.session_state["app_mode"] = data["mode"]


def _apply_simple(st, data: dict, source: str) -> None:
    if isinstance(data.get("simple"), dict):
        from utils.simple_finance import normalize_inputs
        st.session_state["simple_inputs"] = normalize_inputs(data["simple"])


def _apply_full(st, data: dict, source: str) -> None:
    if not isinstance(data.get("full"), str):
        return
    from utils.profile_io import deserialize_overrides
    from utils.widget_sync import sync_widgets_from_overrides
    overrides = deserialize_overrides(data["full"])
    st.session_state["user_overrides"] = overrides
    st.session_state["_full_touched"] = True
    sync_widgets_from_overrides(st)


def _apply_extras(st, data: dict, source: str) -> None:
    extra = data.get("extra")
    if not isinstance(extra, dict):
        return
    for key, value in extra.items():
        if isinstance(key, str) and (key in _EXTRA_NAMES or key.startswith(_EXTRA_PREFIXES)) \
                and _is_scalar_or_str_list(value) and key not in st.session_state:
            pend(st.session_state, key, value)


def _apply_profile(st, data: dict, source: str) -> None:
    if not isinstance(data.get("full"), str):
        return
    customized = data.get("comp_customized")
    if not isinstance(customized, bool):
        customized = bool((st.session_state.get("user_overrides") or {}).get("YOUR_COMPENSATION_BY_AGE"))
    st.session_state["si_comp_customized"] = customized
    st.session_state["profile"] = CUSTOM_PROFILE
    from components.profile_picker import seed_selectbox
    seed_selectbox(st.session_state, CUSTOM_PROFILE)


def _apply_pins(st, data: dict, source: str) -> None:
    pins = data.get("pins")
    if not isinstance(pins, list):
        return
    from utils.profile_io import deserialize_overrides
    restored = {}
    for pin in pins[-MAX_PINS:]:
        if not isinstance(pin, dict) or not isinstance(pin.get("name"), str):
            continue
        entry = {"summary": pin.get("summary") if isinstance(pin.get("summary"), dict) else {},
                 "engine_fp": pin.get("engine_fp")}
        if isinstance(pin.get("saved_at"), str):
            entry["saved_at"] = pin["saved_at"]
        try:
            raw = pin.get("overrides")
            if isinstance(raw, str):
                entry["overrides"] = deserialize_overrides(raw)
            elif isinstance(raw, dict):
                # A hand-edited downloaded profile may carry the pin's inputs
                # as a plain dict instead of the nested JSON text we write.
                entry["overrides"] = deserialize_overrides(serialize_full(raw))
            else:
                entry["overrides"] = {}
        except Exception:
            continue
        restored[pin["name"]] = entry
    if restored:
        st.session_state["pinned_scenarios"] = restored


def _is_extra_key(key: Any) -> bool:
    return isinstance(key, str) and (key in _EXTRA_NAMES or key.startswith(_EXTRA_PREFIXES))


def apply_profile_sections(st, sections: Any) -> None:
    """Replace the session's extra/simple/pins with a loaded profile's sections.

    Unlike the start-up restore (``apply``, which fills a fresh session), a
    profile load is a whole-session snapshot: a section the file does not
    carry is cleared, not left holding the previous profile's values, and a
    section it does carry replaces rather than merges. Malformed contents
    are filtered by the same readers the browser copy uses (the extra
    allow-list, the check-up normalizer, the pin reader), so a damaged
    section clears to empty/defaults instead of crashing or going stale.
    """
    data = sections if isinstance(sections, dict) else {}
    state = st.session_state
    # Extras: drop every allow-listed key (and its pending copy, which
    # reapply_view would otherwise resurrect), then fill from the file.
    for key in [k for k in list(state.keys()) if _is_extra_key(k)]:
        state.pop(key, None)
    pending = state.get(PENDING_KEY)
    if isinstance(pending, dict):
        for key in [k for k in list(pending) if _is_extra_key(k)]:
            pending.pop(key, None)
    _apply_extras(st, data, "profile")
    # Check-up answers: replace, or clear back to the defaults a fresh
    # session opens on. Either way the widgets reseed on their next draw.
    if isinstance(data.get("simple"), dict):
        _apply_simple(st, data, "profile")
    else:
        state.pop("simple_inputs", None)
    state["_simple_inputs_synced"] = None
    state.pop("_simple_inputs_drawn", None)
    # Pins: replace even when the file's list is empty or all malformed.
    state["pinned_scenarios"] = {}
    _apply_pins(st, data, "profile")


def _apply_view(st, data: dict, source: str) -> None:
    view = data.get("view")
    if source != "tab" or not isinstance(view, dict):
        return
    clean = {k: v for k, v in view.items() if _is_view_key(k) and isinstance(v, str)}
    for key, value in clean.items():
        if key == "main_view":
            # A segmented control with a default must not also get its value from session_state
            # (Streamlit warns). It opens on this default instead, fixed for the whole session.
            st.session_state["_main_view_default"] = value
        else:
            pend(st.session_state, key, value)
    st.session_state["_view_saved"] = clean


def _apply_setup(st, data: dict, source: str) -> None:
    from components import guided_setup
    setup = guided_setup.restore(data.get("setup"))
    if setup:
        st.session_state[guided_setup.STATE] = setup
    elif isinstance(data.get("full"), str):
        guided_setup.mark_done(st)           # saved before the walkthrough existed


# Order matters: inputs and their widgets first, then what hangs off them, then mode and setup.
_PARTS = (
    ("full", _apply_full),
    ("simple", _apply_simple),
    ("extras", _apply_extras),
    ("profile", _apply_profile),
    ("pins", _apply_pins),
    ("view", _apply_view),
    ("remember", _apply_remember),
    ("mode", _apply_mode),
    ("setup", _apply_setup),
)
# Parts whose loss means the visitor's inputs did not come back.
_CRITICAL = ("full", "simple", "mode", "setup")
# Parts that only make sense on top of restored inputs.
_NEEDS_FULL = ("extras", "profile")


def apply(st, data: dict, source: str) -> list:
    """Put a copy back into ``st.session_state``, each part in its own try. Returns the names
    of the parts that failed (empty when everything came back)."""
    failed: list = []
    for name, fn in _PARTS:
        if name in _NEEDS_FULL and "full" in failed:
            continue
        try:
            fn(st, data, source)
        except Exception:
            failed.append(name)
    return failed


def critical_failure(failed: Iterable[str]) -> bool:
    return any(name in _CRITICAL for name in failed)


def apply_prefs(st, prefs: Any, sim_options: Iterable[int]) -> None:
    """Display choices: theme, font, palette and simulation count. Each is checked against
    what the app offers; an unknown value is ignored."""
    if not isinstance(prefs, dict):
        return
    saved = dict(st.session_state.get("_appearance_saved") or {})
    valid: dict = {"theme_mode": ("☀ Light", "🌙 Dark")}
    try:
        from components.theme_toggle import FONT_OPTIONS
        valid["font_choice"] = tuple(FONT_OPTIONS)
    except Exception:
        pass
    try:
        from utils.plot_theme import PALETTES
        valid["palette_choice"] = tuple(PALETTES)
    except Exception:
        pass
    for key in _APPEARANCE_KEYS:
        value = prefs.get(key)
        if isinstance(value, str) and value in valid.get(key, ()):
            st.session_state[key] = value
            saved[key] = value
    if saved:
        st.session_state["_appearance_saved"] = saved
    sims = prefs.get("n_simulations")
    if isinstance(sims, int) and not isinstance(sims, bool) and sims in set(sim_options):
        st.session_state["n_simulations"] = sims
        st.session_state["_n_simulations_saved"] = sims
    if prefs.get(_HIDE_AMOUNTS) is True:
        st.session_state[_HIDE_AMOUNTS] = True


def tab_default(group: str, labels: list, state: Mapping | None = None) -> str | None:
    """The tab to open in a ``st.tabs`` group: the one the browser reported open before the
    refresh (``_view_tabs``), if it still exists. ``st.tabs`` cannot be read back, so only the
    browser knows which tab the visitor had open."""
    if state is None:
        import streamlit as st
        state = st.session_state
    tabs = state.get("_view_tabs")
    label = tabs.get(group) if isinstance(tabs, dict) else None
    return label if label in labels else None


# The app's save point (app._save_to_device), set by app.py. A fragment rerun skips main() and
# so skips its save, so ``fragment`` below calls this after the fragment draws.
SAVE_HOOK = None


def fragment(st, fn):
    """``st.fragment(fn)`` that keeps the tab copy current.

    A control inside a fragment (a chart's Today's/Future $ switch) reruns only that fragment.
    Without a save there, a refresh right after the change lost it. Also assigns restored values
    again first (``reapply_view``), as main() does for a full run."""
    make = getattr(st, "fragment", None)
    if make is None:
        return fn

    @functools.wraps(fn)
    def _saving(*args, **kwargs):
        try:
            from utils import device_store
            full_run = device_store.in_full_run(st)
        except Exception:
            full_run = True
        if not full_run:
            reapply_view(st.session_state)
        result = fn(*args, **kwargs)
        if not full_run and SAVE_HOOK is not None:
            SAVE_HOOK()
        return result

    try:
        return make(_saving)
    except Exception:
        return fn
