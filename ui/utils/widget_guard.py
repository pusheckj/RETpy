"""A safety net under every bounded Streamlit widget.

Streamlit raises (``StreamlitValueAboveMaxError``, ``ValueError: x is not in
iterable``, ...) when a widget's session-state value no longer fits the widget:
a number outside ``min_value``..``max_value``, or a choice that is not one of the
options. That happens whenever the value came from somewhere with other bounds: a
saved profile from an older version, a hand-edited file, another widget with a
wider range, a default computed from your age. ``_safe_render`` then replaces the
whole section with "couldn't be displayed".

``install(st)`` wraps the bounded widgets once (the module's and every DeltaGenerator's). Before each call it checks the
widget's own key in ``st.session_state`` and, only when the value does not fit,
moves it to the nearest value that does (numbers) or to the widget's default
choice (options). A value that fits is never touched. Nothing else changes.

Second job: a widget whose key is in session state gets that value as its OWN
default (``value=`` / ``index=`` / ``default=``). Code writes widget keys
(``widget_sync``, ``coerce.ensure_default``) right before a widget first draws, and
Streamlit sends such a value to the browser as a one-shot ``set_value``. The browser
mounts the widget with the proto default (a slider's minimum, a radio's first option)
and applies ``set_value`` a render later, or never when the writing run was replaced.
A rerun request in that gap reports the default, and the server adopts it: a target
age of 60 became 25, the version switch flipped to the check-up. With the real value
as the default, the mounted widget already shows it, so a request in the gap is right.
The widget id does not depend on ``value=`` / ``index=`` / ``default=`` when a key is
given (Streamlit's ``key_as_main_identity``), so nothing remounts. The injection is
skipped when the value is None or does not fit (``_own_default``), and it never makes
the call fail. ``global.disableWidgetStateDuplicationWarning`` (``.streamlit/config.toml``)
silences the warning Streamlit shows for a default plus a written key.

Two behaviours follow from this, both on purpose:

- The guard reads the session value BEFORE the widget registers. When a widget's
  ``min_value`` / ``max_value`` / ``step`` / options change between runs, Streamlit used to
  reset it to the caller's default (a slider whose max fell from 100 to 90 went back to its
  start). Now it keeps the value it held, as long as that value still fits (a value that
  no longer fits is moved by the fitter, or skipped here and Streamlit resets it as before).
  A pills row whose categories change keeps the old pick while it is still on offer.
- Widgets inside ``st.form`` are left alone. A form sends its values only on submit, so the
  race does not reach them, and ``clear_on_submit`` clears a widget to ITS DEFAULT: with the
  held value as the default it would never clear (the "pin a scenario" name box relies on it).

A number box that had to move a saved value says so in a short caption under it
("Your saved value 400,000 is outside 0 to 250,000, so 250,000 is used."), as the
slider helper does (``utils/slider_input.py``), never silently. The caption stays
while the box still holds the value that was used. Values ``utils.widget_sync`` had
to clamp at load (it records them in ``_sync_notes``) get the same caption.
"""
from __future__ import annotations

import functools
import math
import numbers

_MARK = "_widget_guard_installed"
NOTES = "_guard_notes"          # widget key -> (value it held, value now, lo, hi)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _whole(*numbers) -> bool:
    return all(n is None or (isinstance(n, int) and not isinstance(n, bool)) for n in numbers)


def fit_number(value, lo, hi, step=None, fallback=None):
    """``value`` clamped into [lo, hi] (either may be None), as an int when the
    widget's numbers are all whole. Text that reads as a number is accepted. A value
    that is not a usable number becomes ``fallback`` (clamped), else ``lo``, else None."""
    def _clamp(v):
        if lo is not None and v < lo:
            v = lo
        if hi is not None and v > hi:
            v = hi
        return v

    if not _is_number(value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = None
    if value is None or isinstance(value, bool) or math.isnan(value) or math.isinf(value):
        value = fallback if _is_number(fallback) else lo
        if value is None:
            return None
    value = _clamp(value)
    return int(round(value)) if _whole(lo, hi, step) and lo is not None else value


def _arg(args, kwargs, pos, name, default=None):
    """A widget parameter given by position (``pos`` counts the label as 0) or by name."""
    if name in kwargs:
        return kwargs[name]
    return args[pos] if len(args) > pos else default


# What Streamlit accepts for a number_input with no min_value / max_value (the largest
# integer a browser holds exactly): anything past it raises like any other out-of-range value.
_JS_MAX = 2 ** 53 - 1


def _fit_numeric(st, args, kwargs, ranged=False) -> None:
    """Fit a number_input / slider state. ``ranged`` is a slider, which may hold a (low, high) pair."""
    key = kwargs.get("key")
    ss = st.session_state
    if key is None or key not in ss:
        return
    lo, hi = _arg(args, kwargs, 1, "min_value"), _arg(args, kwargs, 2, "max_value")
    start = _arg(args, kwargs, 3, "value", "min")
    step = _arg(args, kwargs, 4, "step")
    current = ss[key]
    if current is None and (start is None or kwargs.get("placeholder") is not None):
        return                                                   # an empty box (value=None, or a placeholder) is valid
    if ranged and isinstance(current, (tuple, list)) and len(current) == 2:
        fixed = type(current)(fit_number(v, lo, hi, step) for v in current)
    else:
        fixed = fit_number(current, lo, hi, step, fallback=start)
        if fixed is not None and not ranged:                     # no bound given: Streamlit's own
            fixed = max(-_JS_MAX, min(_JS_MAX, fixed))
    if fixed is not None and fixed != current:
        if not ranged and _is_number(current) and math.isfinite(current):
            notes = ss.get(NOTES)
            if not isinstance(notes, dict):
                notes = ss[NOTES] = {}
            notes[key] = (current, fixed, lo, hi)
        ss[key] = fixed
    elif fixed is None:
        del ss[key]


def _num(v) -> str:
    return f"{v:,.0f}" if float(v) == int(v) else f"{v:,.4g}"


def note_text(st, key, lo, hi):
    """The sentence for a number box whose saved value was moved into range, else None.
    Two sources: this guard (a value that did not fit the box) and ``widget_sync``
    (a value it clamped when a profile loaded). Only while the box still holds the value used."""
    ss = st.session_state
    if key is None or key not in ss or str(key).endswith("__box"):
        return None
    pair = None
    guard = (ss.get(NOTES) or {}).get(key)
    if guard and ss[key] == guard[1]:
        pair, lo, hi = (guard[0], guard[1]), guard[2], guard[3]
    else:
        sync = (ss.get("_sync_notes") or {}).get(key)
        if sync and ss[key] == sync[1]:
            pair = sync
    if pair is None or not _is_number(pair[0]) or not math.isfinite(pair[0]):
        return None
    where = f" is outside {_num(lo)} to {_num(hi)}," if lo is not None and hi is not None else " did not fit,"
    return f"Your saved value {_num(pair[0])}{where} so {_num(pair[1])} is used."


def _options(args, kwargs):
    raw = _arg(args, kwargs, 1, "options", None)
    try:
        return list(raw)
    except TypeError:
        return None


def _fit_choice(st, args, kwargs, index_pos=None, several=False) -> None:
    """Fit a choice widget's state to its options. ``several`` is a widget that holds a list."""
    key = kwargs.get("key")
    ss = st.session_state
    if key is None or key not in ss:
        return
    options = _options(args, kwargs)
    if options is None:
        return
    current = ss[key]
    if current is None:
        return                                                   # "nothing chosen" is a valid state
    if several and isinstance(current, (list, tuple, set)):      # multiselect / multi-pills
        kept = [v for v in current if v in options]
        if len(kept) != len(current):
            ss[key] = kept
        return
    try:
        if current in options:
            return
    except TypeError:                                            # e.g. a list: not a choice
        pass
    index = _arg(args, kwargs, index_pos, "index", 0) if index_pos else kwargs.get("index", 0)
    if _is_number(index) and 0 <= index < len(options):
        ss[key] = options[int(index)]
    elif options:
        ss[key] = options[0]
    else:
        del ss[key]


# --------------------------------------------------------------------------
# The widget's own default
# --------------------------------------------------------------------------

def _param(args, kwargs, pos, name):
    """``(given, value)`` for a widget parameter passed by position (label is 0) or by name."""
    if name in kwargs:
        return True, kwargs[name]
    if len(args) > pos:
        return True, args[pos]
    return False, None


def _put(args, kwargs, pos, name, value):
    """Copies of ``args`` / ``kwargs`` with the parameter set to ``value``: inside ``args``
    when the caller gave it by position, else by name. Never both."""
    args, kwargs = list(args), dict(kwargs)
    if name not in kwargs and pos is not None and len(args) > pos:
        args[pos] = value
    else:
        kwargs[name] = value
    return tuple(args), kwargs


def _is_int(v) -> bool:
    return isinstance(v, numbers.Integral) and not isinstance(v, bool)


def _is_float(v) -> bool:
    return isinstance(v, float)


def _cast(v, kind):
    """``v`` as the int or float type Streamlit infers, else None (not a finite number)."""
    if not _is_number(v) or not math.isfinite(v):
        return None
    return float(v) if kind == "float" else int(round(v))


def _inside(v, lo, hi) -> bool:
    return (lo is None or v >= lo) and (hi is None or v <= hi) and abs(v) <= _JS_MAX


def _own_number_input(args, kwargs, value):
    given, caller_value = _param(args, kwargs, 3, "value")
    if given and caller_value is None:
        return None                                              # an empty box is allowed
    lo, hi = _arg(args, kwargs, 1, "min_value"), _arg(args, kwargs, 2, "max_value")
    step = _arg(args, kwargs, 4, "step")
    refs = [lo, hi, step] + ([caller_value] if given and caller_value != "min" else [])
    all_int = all(r is None or _is_int(r) for r in refs)
    all_float = all(r is None or _is_float(r) for r in refs)
    if not all_int and not all_float:
        return None                                              # Streamlit would refuse this call
    kind = "float" if all_float else "int"                       # no bound at all: a float box
    v = _cast(value, kind)
    if v is None or v != value or not _inside(v, lo, hi):        # v != value: the cast would change it
        return None
    return _put(args, kwargs, 3, "value", v)


def _own_slider(args, kwargs, value):
    lo, hi = _arg(args, kwargs, 1, "min_value"), _arg(args, kwargs, 2, "max_value")
    start = _arg(args, kwargs, 3, "value")
    step = _arg(args, kwargs, 4, "step")
    pair = isinstance(value, (list, tuple))
    parts = list(value) if pair else [value]
    if pair and len(parts) != 2:
        return None
    refs = [r for r in (lo, hi, step) if r is not None]
    if isinstance(start, (list, tuple)):
        refs += [r for r in start if r is not None]
    elif start is not None:
        refs.append(start)
    if any(not _is_number(r) for r in refs):                     # dates and times: pass the value on, unchanged
        ref = next((r for r in (lo, hi) if r is not None), None)
        if ref is None or any(type(p) is not type(ref) for p in parts):
            return None
        out = parts
    else:
        if any(_is_float(r) for r in refs) and any(_is_int(r) for r in refs):
            return None                                          # mixed types: Streamlit would refuse
        kind = "float" if any(_is_float(r) for r in refs) else "int"
        out = [_cast(p, kind) for p in parts]
        if any(c is None or c != p or not _inside(c, lo, hi) for c, p in zip(out, parts)):
            return None
    if pair and out[0] > out[1]:
        return None
    new = (tuple(out) if isinstance(value, tuple) else out) if pair else out[0]
    return _put(args, kwargs, 3, "value", new)


def _own_toggle(args, kwargs, value):
    # bool or numpy bool_ (checked by name: importing numpy here would put it
    # on the app's first-render path for this one isinstance).
    if not (isinstance(value, bool)
            or (type(value).__module__ == "numpy"
                and type(value).__name__ in ("bool_", "bool"))):
        return None
    return _put(args, kwargs, 1, "value", bool(value))


def _own_text(args, kwargs, value):
    """text_input / text_area: ``value=`` is the held string (explicit ``value=None`` stays empty)."""
    given, caller_value = _param(args, kwargs, 1, "value")
    if not isinstance(value, str) or (given and caller_value is None):
        return None
    max_chars = _arg(args, kwargs, 2, "max_chars")
    if max_chars is not None and len(value) > max_chars:
        return None
    return _put(args, kwargs, 1, "value", value)


def _raw_options(args, kwargs):
    """The caller's options as a list, only for a type that is safe to read twice."""
    raw = _arg(args, kwargs, 1, "options", None)
    return list(raw) if isinstance(raw, (list, tuple, range, dict)) else None


def _index_of(options, value):
    for i, o in enumerate(options):
        try:
            if bool(o == value):
                return i
        except Exception:
            continue
    return None


def _own_single_choice(args, kwargs, value):
    """radio / selectbox: ``index=`` is the position of the held value in the raw options."""
    given, caller_index = _param(args, kwargs, 2, "index")
    options = _raw_options(args, kwargs)
    if (given and caller_index is None) or options is None or kwargs.get("accept_new_options"):
        return None
    index = _index_of(options, value)
    return None if index is None else _put(args, kwargs, 2, "index", index)


def _own_multiselect(args, kwargs, value):
    options = _raw_options(args, kwargs)
    if options is None or not isinstance(value, (list, tuple)):
        return None
    limit = kwargs.get("max_selections")
    if limit is not None and len(value) > limit:
        return None
    if any(_index_of(options, v) is None for v in value):
        return None
    return _put(args, kwargs, 2, "default", list(value))


def _own_pills(args, kwargs, value):
    """pills / segmented_control: ``default=`` is keyword only."""
    options = _raw_options(args, kwargs)
    if options is None:
        return None
    if kwargs.get("selection_mode", "single") == "multi":
        if not isinstance(value, (list, tuple)) or any(_index_of(options, v) is None for v in value):
            return None
        limit = kwargs.get("max_selections")
        if limit is not None and len(value) > limit:
            return None
        return _put(args, kwargs, None, "default", list(value))
    if isinstance(value, (list, tuple)) or _index_of(options, value) is None:
        return None
    return _put(args, kwargs, None, "default", value)


def _own_select_slider(args, kwargs, value):
    options = _raw_options(args, kwargs)
    if options is None:
        return None
    pair = isinstance(value, (list, tuple))
    held = list(value) if pair else [value]
    if pair and len(held) != 2:
        return None
    if any(_index_of(options, v) is None for v in held):
        return None
    return _put(args, kwargs, 2, "value", value)


_OWN_DEFAULT = {
    "number_input": _own_number_input,
    "slider": _own_slider,
    "toggle": _own_toggle,
    "checkbox": _own_toggle,
    "text_input": _own_text,
    "text_area": _own_text,
    "radio": _own_single_choice,
    "selectbox": _own_single_choice,
    "multiselect": _own_multiselect,
    "pills": _own_pills,
    "segmented_control": _own_pills,
    "select_slider": _own_select_slider,
}


def _own_default(name, args, kwargs, value):
    """``(args, kwargs)`` for widget ``name`` with its default set to the session-state
    ``value`` it already holds. Returns the caller's own arguments when there is nothing
    safe to set (value None, not one of the options, the wrong type, ...)."""
    if value is None or name not in _OWN_DEFAULT:
        return args, kwargs
    out = _OWN_DEFAULT[name](args, kwargs, value)
    return (args, kwargs) if out is None else out


# widget name -> how to fit its state (positions: label is 0)
_FITTERS = {
    "number_input": lambda st, a, k: _fit_numeric(st, a, k),
    "slider": lambda st, a, k: _fit_numeric(st, a, k, ranged=True),
    "selectbox": lambda st, a, k: _fit_choice(st, a, k, index_pos=2),
    "radio": lambda st, a, k: _fit_choice(st, a, k, index_pos=2),
    "select_slider": lambda st, a, k: _fit_choice(st, a, k),
    "segmented_control": lambda st, a, k: _fit_choice(st, a, k, several=True),
    "pills": lambda st, a, k: _fit_choice(st, a, k, several=True),
    "multiselect": lambda st, a, k: _fit_choice(st, a, k, several=True),
    "toggle": lambda st, a, k: None,                             # nothing to fit; only the own default
    "checkbox": lambda st, a, k: None,
    "text_input": lambda st, a, k: None,
    "text_area": lambda st, a, k: None,
}


def _say(st, say, args, kwargs, out):
    """Caption under a number box that moved a saved value (never raises)."""
    try:
        text = note_text(st, kwargs.get("key"), _arg(args, kwargs, 1, "min_value"),
                         _arg(args, kwargs, 2, "max_value"))
        if text:
            say.caption(text)
    except Exception:
        pass
    return out


def _in_form(dg) -> bool:
    from streamlit.elements.lib.form_utils import is_in_form
    return is_in_form(dg)


def _with_own_default(st, name, args, kwargs, dg):
    """``(args, kwargs)`` after the widget's own default was set from its session-state value.
    ``dg``: where the widget draws (None: the page itself).
    A widget inside a form is left as the caller wrote it."""
    try:
        key = kwargs.get("key")
        if key is not None and key in st.session_state and not _in_form(st._main if dg is None else dg):
            return _own_default(name, args, kwargs, st.session_state[key])
    except Exception:                                            # never the crash: use the caller's arguments
        pass
    return args, kwargs


def _wrap(st, original, fit, name, method=False, notes=False):
    """``original`` with ``fit`` run first, then the widget's own default set from its state.
    ``name``: the widget's name. ``method``: a DeltaGenerator method (it gets ``self``).
    ``notes``: caption a value the fit had to move (number boxes)."""
    if method:
        @functools.wraps(original)
        def guarded(self, *args, **kwargs):
            try:
                fit(st, args, kwargs)
            except Exception:                                    # a guard must never be the crash
                pass
            args, kwargs = _with_own_default(st, name, args, kwargs, self)
            out = original(self, *args, **kwargs)
            return _say(st, self, args, kwargs, out) if notes else out
    else:
        @functools.wraps(original)
        def guarded(*args, **kwargs):
            try:
                fit(st, args, kwargs)
            except Exception:
                pass
            args, kwargs = _with_own_default(st, name, args, kwargs, None)
            out = original(*args, **kwargs)
            return _say(st, st, args, kwargs, out) if notes else out
    setattr(guarded, _MARK, True)
    return guarded


def install(st) -> None:
    """Wrap the bounded widgets on the ``streamlit`` module AND on ``DeltaGenerator``
    (``col.number_input``, ``st.sidebar.slider``, ``container.radio``). Safe to call every run."""
    from streamlit.delta_generator import DeltaGenerator
    for name, fit in _FITTERS.items():
        original = getattr(st, name, None)
        if original is not None and not getattr(original, _MARK, False):
            setattr(st, name, _wrap(st, original, fit, name, notes=name == "number_input"))
        method = getattr(DeltaGenerator, name, None)
        if method is not None and not getattr(method, _MARK, False):
            setattr(DeltaGenerator, name, _wrap(st, method, fit, name, method=True, notes=name == "number_input"))
