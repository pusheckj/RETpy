"""Hide dollar amounts: a display setting for screenshots and screen sharing.

When it is on, every dollar amount on the page reads "$•••". Ages, percents, success
rates and the shapes of the charts stay, so a visitor can share what they are trying
without showing how much they have.

How it works: one hook on Streamlit's message queue (``ScriptRunContext.enqueue``)
rewrites each element just before it goes to this visitor's browser. The real numbers
never reach the page, so nothing flashes during a redraw and nothing can be un-blurred.
No component needs changes, as long as money is written with a "$"
(``utils.formatting.money`` and the chart axes all do). The hook rewrites:

- text: markdown, captions, headings, metrics, alerts, HTML tiles, labels, help,
  button text, expander/tab/popover labels and radio options;
- number boxes that hold money: the box shows "•••" (its printf ``format`` prints no
  number, so the box is empty and shows its "•••" placeholder). The value itself is
  unchanged, so typing a new amount still works;
- Plotly charts: money axes lose their tick labels, hover values become "$•••", and
  "$" amounts in names, labels and annotations are masked. A masked chart gets its own
  element id, because the browser keeps a chart's figure by id;
- tables: "$" amounts in text cells, and number columns shown as dollars.

Left alone: selectbox options (their text is the widget's value, so changing it would
break the selection; none lists the visitor's own amounts), custom components and
iframes (scripts and stored data, not display text), and ``$0``.

The setting is a plain session key (``KEY``). It is saved with the display prefs (theme,
font), so a refresh or a new tab in this browser keeps it.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

KEY = "hide_amounts"                 # the setting itself
TOGGLE_KEY = "hide_amounts_toggle"   # its switch (a widget key can be dropped; KEY can't)
MASK = "•••"
HIDDEN_ID_SUFFIX = "-amounts-hidden"
LABEL = "Hide dollar amounts"

_LOG = logging.getLogger("retirement_ui")

# A dollar amount: "$1,234", "$1.2M", "$200k", "\$5" (escaped for markdown), "&#36;5" (escaped
# for HTML tiles, also to keep markdown from reading it as math), "$5 million".
_DOLLAR_SIGNS = ("$", "&#36;", "&#x24;", "&dollar;")
_MONEY = re.compile(
    r"(\\?\$|&#36;|&#x24;|&dollar;)\s?(\d[\d,]*(?:\.\d+)?)"
    r"(?:\s?(?:[KMBTkmbt]|thousand|million|billion|trillion)(?![A-Za-z]))?")
_SCRIPT_OR_STYLE = re.compile(r"(<script\b.*?</script\s*>|<style\b.*?</style\s*>)", re.S | re.I)

# Plotly template placeholders that print money: "$%{y:,.0f}" and "%{y:$,.0f}".
_TPL_MONEY = re.compile(r"\$%\{[^}]*\}|%\{[^}:]*:[^}]*\$[^}]*\}")
_TPL_AXIS = {axis: re.compile(r"%\{" + axis + r"(?:[:|][^}]*)?\}") for axis in ("x", "y")}
_AXIS_KEY = re.compile(r"^([xy])axis(\d*)$")
_BARE_NUMBER = re.compile(r"^\s*[-+]?\d[\d,]*(?:\.\d+)?\s*[KMBkmb]?\s*$")
_VALUE_TRACES = {"pie", "sunburst", "treemap", "icicle", "funnelarea"}

# Number boxes: words that mark a box as not money (ages, years, rates, counts).
_NOT_MONEY = re.compile(
    r"\b(ages?|years?|yrs?|rate|percent|bps|apr|number of|how many|children|kids|"
    r"months?|adjust\w*|count|share|multiplier|factor|every)\b", re.I)
_DOLLAR_ICON = "attach_money"
# Plan input names (config keys) whose numbers are not money.
_NOT_MONEY_KEY = re.compile(
    r"(^|_)(AGES?|YEARS?|PCT|PERCENT|RATE|RETURNS?|INFLATION|COUNT|NUM|BPS|PROB|PROBABILITY|"
    r"SHARE|MULTIPLIER|FACTOR|ENABLED|INCLUDE)(_|$)")

# Proto string fields that are display text. Others (ids, values, specs, URLs) stay.
_DISPLAY = frozenset({"body", "label", "help", "placeholder", "delta", "text", "caption",
                      "captions", "title", "content", "selected_content"})
# Element types never touched: code, stored data, scripts, other chart libraries.
_SKIP = frozenset({"iframe", "component_instance", "bidi_component", "code", "exception",
                   "doc_string", "deck_gl_json_chart", "graphviz_chart", "vega_lite_chart",
                   "arrow_vega_lite_chart", "bokeh_chart", "audio", "video", "favicon",
                   "empty", "imgs"})
# Option text is shown only, never sent back (the value is an index).
_INDEX_OPTIONS = frozenset({"radio", "slider"})
# A failure here would show real numbers, so the element is blanked instead.
_DISPLAY_ONLY = frozenset({"markdown", "heading", "metric", "alert", "text", "html", "json",
                           "toast", "plotly_chart", "arrow_data_frame", "arrow_table",
                           "progress", "spinner"})


# --------------------------------------------------------------------------
# The setting
# --------------------------------------------------------------------------

def is_on(state: Any) -> bool:
    """Whether amounts are hidden for this session (``state``: st.session_state or a dict)."""
    try:
        return bool(state.get(KEY))
    except Exception:
        return False


def _on_toggle(st) -> None:
    st.session_state[KEY] = bool(st.session_state.get(TOGGLE_KEY))


def render_toggle(st) -> bool:
    """The switch in Settings (and in the check-up's Your data tile). It mirrors ``KEY``
    in its own widget key: Streamlit drops a widget's value after a run that doesn't
    draw it, which must never switch the setting off in the middle of a screen share."""
    ss = st.session_state
    if ss.get(TOGGLE_KEY) != is_on(ss):
        ss[TOGGLE_KEY] = is_on(ss)
    st.toggle(LABEL, key=TOGGLE_KEY, on_change=_on_toggle, args=(st,),
              help="For screenshots and screen sharing. Every dollar amount shows as "
                   f"${MASK}. Ages, percents and chart shapes stay. Your numbers are "
                   "unchanged and still used.")
    if is_on(ss):
        st.caption(f"Dollar amounts show as ${MASK}. Turn this off to see them.")
    return is_on(ss)


# --------------------------------------------------------------------------
# Masking text
# --------------------------------------------------------------------------

def _money_sub(m: re.Match) -> str:
    if not m.group(2).strip("0,."):       # "$0" says nothing about what anyone has
        return m.group(0)
    return m.group(1) + MASK


def _mask_plain(text: str) -> str:
    return _MONEY.sub(_money_sub, text)


def mask_text(text: Any) -> Any:
    """``text`` with every dollar amount replaced by "$•••". Script and style blocks in
    HTML are kept as they are (a "$1" there is code, not money)."""
    if not isinstance(text, str) or not any(d in text for d in _DOLLAR_SIGNS):
        return text
    if "<s" not in text.lower():
        return _mask_plain(text)
    parts = _SCRIPT_OR_STYLE.split(text)
    return "".join(p if i % 2 else _mask_plain(p) for i, p in enumerate(parts))


def mask_template(template: str, money_x: bool = False, money_y: bool = False) -> str:
    """A Plotly hover/text template with its money placeholders replaced by "$•••". On a
    money axis, the axis value itself (``%{y}``) is money too, with or without a "$"."""
    out = _TPL_MONEY.sub("$" + MASK, template)
    for axis, on in (("x", money_x), ("y", money_y)):
        if on:
            out = _TPL_AXIS[axis].sub("$" + MASK, out)
    return mask_text(out)


def input_value(key: str, value: Any) -> Any:
    """A plan input shown raw (the scenario comparison lists config values, no "$"):
    "•••" for a number or list that may be money, the value itself for text, yes/no,
    and numbers whose name says they are not money (ages, rates, percents)."""
    if isinstance(value, (str, bool)) or value is None:
        return value
    if isinstance(value, (int, float)) and _NOT_MONEY_KEY.search(str(key).upper()):
        return value
    return MASK


# --------------------------------------------------------------------------
# Plotly
# --------------------------------------------------------------------------

def _axis_is_money(ax: Any) -> bool:
    if not isinstance(ax, dict):
        return False
    title = ax.get("title")
    title = title.get("text") if isinstance(title, dict) else title
    return any("$" in str(ax.get(k) or "") for k in ("tickformat", "tickprefix", "ticksuffix")) \
        or "$" in str(title or "")


def _walk(value: Any, key: str = "", money_x: bool = False, money_y: bool = False) -> Any:
    if isinstance(value, dict):
        if any("$" in str(value.get(k) or "") for k in ("tickformat", "tickprefix")):
            value["showticklabels"] = False          # a colorbar or axis in dollars
        for k in list(value):
            value[k] = _walk(value[k], k, money_x, money_y)
        return value
    if isinstance(value, list):
        return [_walk(v, key, money_x, money_y) for v in value]
    bare = key in ("text", "hovertext") and (money_x or money_y)   # printed on a money chart
    if isinstance(value, str):
        if key.endswith("template") and key != "template":
            return mask_template(value, money_x, money_y)
        if bare and _BARE_NUMBER.match(value):
            return "$" + MASK
        return mask_text(value)
    if bare and isinstance(value, (int, float)) and not isinstance(value, bool):
        return "$" + MASK
    return value


def _mask_trace(trace: dict, money_axes: set) -> None:
    money_x = (trace.get("xaxis") or "x") in money_axes
    money_y = (trace.get("yaxis") or "y") in money_axes
    kind = trace.get("type") or "scatter"
    for k in list(trace):
        trace[k] = _walk(trace[k], k, money_x, money_y)
    hides_hover = str(trace.get("hoverinfo", "")) in ("skip", "none")
    if kind in _VALUE_TRACES:
        info = trace.get("textinfo")
        if isinstance(info, str) and "value" in info:
            trace["textinfo"] = "+".join(p for p in info.split("+") if p != "value") or "none"
        if not trace.get("hovertemplate") and not hides_hover:
            trace["hovertemplate"] = "%{label}<br>%{percent}<extra></extra>"
    elif kind == "sankey":
        for part in ("node", "link"):
            sub = trace.get(part)
            if isinstance(sub, dict) and not sub.get("hovertemplate"):
                sub["hovertemplate"] = "%{label}<extra></extra>" if part == "node" else "<extra></extra>"
    elif (money_x or money_y) and not trace.get("hovertemplate") and not hides_hover:
        trace["hovertemplate"] = ("%{fullData.name}: " if trace.get("name") else "") \
            + "$" + MASK + "<extra></extra>"


def mask_plotly_spec(spec: str) -> str:
    """A Plotly figure (JSON) with its dollar amounts hidden; the shapes are unchanged."""
    if not spec:
        return spec
    fig = json.loads(spec)
    layout = fig.get("layout")
    layout = layout if isinstance(layout, dict) else {}
    money_axes = set()
    for k, ax in layout.items():
        m = _AXIS_KEY.match(k)
        if m and _axis_is_money(ax):
            ax["showticklabels"] = False
            money_axes.add(m.group(1) + m.group(2))
    for axis in ("x", "y"):                  # a unified hover would print the axis value
        if layout.get("hovermode") == f"{axis} unified" and any(a.startswith(axis) for a in money_axes):
            layout["hovermode"] = "closest"
    for k in list(layout):
        if k != "template":
            layout[k] = _walk(layout[k], k)
    for trace in fig.get("data") or []:
        if isinstance(trace, dict):
            _mask_trace(trace, money_axes)
    return json.dumps(fig, separators=(",", ":"))


# --------------------------------------------------------------------------
# Tables (Arrow)
# --------------------------------------------------------------------------

def _mask_arrow_bytes(data: bytes) -> bytes:
    """An Arrow IPC stream with "$" amounts in its text columns hidden."""
    import pyarrow as pa

    table = pa.ipc.open_stream(pa.py_buffer(data)).read_all()
    changed = False
    for i, field in enumerate(table.schema):
        t = field.type
        text_type = pa.types.is_string(t) or pa.types.is_large_string(t) or (
            pa.types.is_dictionary(t) and (pa.types.is_string(t.value_type)
                                           or pa.types.is_large_string(t.value_type)))
        if not text_type:
            continue
        values = table.column(i).to_pylist()
        masked = [mask_text(v) for v in values]
        if masked == values:
            continue
        out_type = t.value_type if pa.types.is_dictionary(t) else t
        table = table.set_column(i, pa.field(field.name, out_type, field.nullable, field.metadata),
                                 pa.array(masked, type=out_type))
        changed = True
    if not changed:
        return data
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, table.schema) as writer:
        writer.write_table(table)
    return sink.getvalue().to_pybytes()


def _mask_columns(columns: str) -> str:
    """The column config (JSON): number columns shown as dollars print "$•••"."""
    if not columns or ("dollar" not in columns and "accounting" not in columns and "$" not in columns):
        return columns
    config = json.loads(columns)
    for col in config.values() if isinstance(config, dict) else ():
        if not isinstance(col, dict):
            continue
        for k in ("label", "help"):
            if isinstance(col.get(k), str):
                col[k] = mask_text(col[k])
        tc = col.get("type_config")
        fmt = tc.get("format") if isinstance(tc, dict) else None
        if isinstance(fmt, str) and (fmt in ("dollar", "accounting") or "$" in fmt):
            tc["format"] = "$" + MASK
    return json.dumps(config, separators=(",", ":"))


def _mask_arrow(proto) -> None:
    if proto.data:
        proto.data = _mask_arrow_bytes(proto.data)
    if proto.HasField("styler") and proto.styler.display_values:
        proto.styler.display_values = _mask_arrow_bytes(proto.styler.display_values)
    if proto.columns:
        proto.columns = _mask_columns(proto.columns)


# --------------------------------------------------------------------------
# Protos
# --------------------------------------------------------------------------

def is_money_box(box) -> bool:
    """Whether a number box (NumberInput proto) holds dollars. A "$" in the label or the
    dollar icon says yes; a "%" or a word like age, years or rate says no; a box that
    can't go above 150 isn't money. Anything else counts as money: a box hidden by
    mistake costs a little readability, a box shown by mistake shows an amount."""
    label = box.label or ""
    icon = box.icon or ""
    if "$" in label or _DOLLAR_ICON in icon:
        return True
    if "%" in label or "percent" in icon:
        return False
    if box.has_max and box.max <= 150:
        return False
    return not _NOT_MONEY.search(label)


def _is_repeated(field) -> bool:
    flag = getattr(field, "is_repeated", None)     # protobuf 5.29+; .label is deprecated there
    if isinstance(flag, bool):
        return flag
    return field.label == field.LABEL_REPEATED


def _mask_fields(msg, options: bool = False) -> None:
    """Mask the display-text fields of a proto message and of the messages inside it."""
    from google.protobuf.descriptor import FieldDescriptor as F

    for field, value in msg.ListFields():
        repeated = _is_repeated(field)
        if field.type == F.TYPE_STRING:
            if field.name in _DISPLAY or (options and field.name == "options"):
                if repeated:
                    masked = [mask_text(v) for v in value]
                    if masked != list(value):
                        del value[:]
                        value.extend(masked)
                else:
                    masked = mask_text(value)
                    if masked != value:
                        setattr(msg, field.name, masked)
        elif field.type == F.TYPE_MESSAGE:
            for sub in (value if repeated else (value,)):
                if hasattr(sub, "ListFields"):
                    _mask_fields(sub, options)


def mask_element(el) -> None:
    """Hide the dollar amounts of one Element proto, in place."""
    kind = el.WhichOneof("type")
    if kind is None or kind in _SKIP:
        return
    body = getattr(el, kind)
    try:
        if kind == "plotly_chart":
            body.spec = mask_plotly_spec(body.spec)
            if body.HasField("figure") and body.figure.spec:
                body.figure.spec = mask_plotly_spec(body.figure.spec)
            if body.id and not body.selection_mode:
                # The browser keeps a chart's figure by its id and ignores a new spec under the
                # same id (the id is computed from the real spec). A masked chart gets its own.
                body.id += HIDDEN_ID_SUFFIX
        elif kind in ("arrow_data_frame", "arrow_table"):
            _mask_arrow(body)
        elif kind == "number_input" and is_money_box(body):
            # "•••" is not a number, so the box shows as empty; its placeholder says why.
            body.format = MASK
            body.placeholder = MASK
        elif kind == "slider" and ("$" in body.label or "$" in body.format):
            body.format = "$" + MASK
        _mask_fields(body, options=kind in _INDEX_OPTIONS)
    except Exception:
        _LOG.exception("Couldn't hide the amounts in a %s", kind)
        if kind in _DISPLAY_ONLY:
            el.empty.SetInParent()           # blank it rather than show real numbers


def mask_delta(delta) -> None:
    kind = delta.WhichOneof("type")
    if kind == "new_element":
        mask_element(delta.new_element)
    elif kind == "add_block":
        _mask_fields(delta.add_block)
    elif kind == "arrow_add_rows":
        _mask_arrow(delta.arrow_add_rows.data)


# --------------------------------------------------------------------------
# The hook
# --------------------------------------------------------------------------

def _session_on(ctx) -> bool:
    """The setting for the session ``ctx`` runs. Read under the state's own lock and
    without its yield callback, which may stop the script (not allowed mid-send)."""
    ss = ctx.session_state
    try:
        lock, state = ss._lock, ss._state
    except AttributeError:                 # a newer Streamlit: the public (slower) copy
        return bool(ss.filtered_state.get(KEY))
    with lock:
        try:
            return bool(state[KEY])
        except KeyError:
            return False


def install() -> None:
    """Wrap ``ScriptRunContext.enqueue``. Each session's own setting decides, so visitors
    sharing the server never affect each other. Called on every run: it always wraps the
    saved original with this module's code, so a reloaded module (Streamlit's run-on-save)
    takes over instead of an old copy, and the wrapper is never stacked."""
    from streamlit.runtime.scriptrunner_utils.script_run_context import ScriptRunContext

    original = ScriptRunContext.__dict__.get(_ORIGINAL)
    if original is None:
        original = ScriptRunContext.enqueue
        setattr(ScriptRunContext, _ORIGINAL, original)
    if getattr(ScriptRunContext.enqueue, "_hides_amounts", None) == id(mask_delta):
        return                                  # this module's wrapper is already in place

    def enqueue(self, msg):
        if msg.WhichOneof("type") == "delta":
            try:
                on = _session_on(self)
            except Exception:
                _LOG.exception("Couldn't read the Hide dollar amounts setting")
                on = False
            if on:
                mask_delta(msg.delta)
        return original(self, msg)

    enqueue._hides_amounts = id(mask_delta)
    enqueue.__wrapped__ = original
    ScriptRunContext.enqueue = enqueue


_ORIGINAL = "_enqueue_before_hide_amounts"
