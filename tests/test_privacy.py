"""Hide dollar amounts (utils/privacy.py): a display setting for screenshots and screen
sharing. Every dollar amount on the page reads "$•••"; ages, percents and chart shapes stay.

The masking runs on Streamlit's message queue, so the tests check the protos the browser
would receive: unit tests for each rewrite, a small script for the hook itself, and the
whole planner and check-up scanned for any amount that got through.
"""
import json
import os
import re
import sys
import textwrap

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "ui"))
APP_PATH = os.path.join(_ROOT, "ui", "app.py")

from utils import privacy  # noqa: E402

M = privacy.MASK
# A dollar amount that is not zero: what must never reach the page while the setting is on.
LEAK = re.compile(r"(?:\$|&#36;|&#x24;|&dollar;)[ \t]?(?:[1-9]|0[.,]\d*[1-9])")


# --------------------------------------------------------------------------
# Text and templates
# --------------------------------------------------------------------------

@pytest.mark.parametrize("text, want", [
    ("$1,234 a month", f"${M} a month"),
    ("You have **\\$1.2M** at 65", f"You have **\\${M}** at 65"),
    ("$200k/yr and $5 million", f"${M}/yr and ${M}"),
    ("($1,234) and -$1,000", f"(${M}) and -${M}"),
    ("Costs $0.50", f"Costs ${M}"),
    ("$12.5K.", f"${M}."),
    ("Trims of about $5 a month", f"Trims of about ${M} a month"),
    ("counts runs that run out as $0.", "counts runs that run out as $0."),   # $0 is no secret
    ("$ from median at retirement", "$ from median at retirement"),
    ("Success 85% at age 52", "Success 85% at age 52"),
    ('<script>s.replace(/a/, "$1")</script><b>$12K</b>', f'<script>s.replace(/a/, "$1")</script><b>${M}</b>'),
    ('<style>.a{}</style>$3', f"<style>.a{{}}</style>${M}"),
    ("<b>&#36;100K</b> invested, &#36;16K to go", f"<b>&#36;{M}</b> invested, &#36;{M} to go"),
    (None, None),
    (5, 5),
])
def test_mask_text(text, want):
    assert privacy.mask_text(text) == want


@pytest.mark.parametrize("tpl, kw, want", [
    ("Age %{x}<br>median $%{y:,.0f}<extra></extra>", {}, f"Age %{{x}}<br>median ${M}<extra></extra>"),
    ("<b>Total</b><br>%{x|%b %Y}: %{y:$,.0f}<extra></extra>", {}, f"<b>Total</b><br>%{{x|%b %Y}}: ${M}<extra></extra>"),
    ("90th $%{customdata[3]:,.0f}", {}, f"90th ${M}"),
    ("%{fullData.name}: %{y}", {"money_y": True}, f"%{{fullData.name}}: ${M}"),
    ("Net worth $%{x:,.0f}<br>success %{y:.0f}%", {}, f"Net worth ${M}<br>success %{{y:.0f}}%"),
    ("Withdrawal %{x:.1f}%<br>success %{y:.0f}%", {}, "Withdrawal %{x:.1f}%<br>success %{y:.0f}%"),
])
def test_mask_template(tpl, kw, want):
    assert privacy.mask_template(tpl, **kw) == want


def test_radio_options_are_masked_but_selectbox_options_are_not():
    """A radio sends back an index, so its option text is display only. A selectbox sends
    back the option text itself, so changing it would break the selection. (AppTest picks a
    radio's index by its text, so the script test below has no radio.)"""
    from streamlit.proto.Element_pb2 import Element
    el = Element()
    el.radio.label = "Pick"
    el.radio.options.extend(["Keep $500", "Spend $900"])
    privacy.mask_element(el)
    assert list(el.radio.options) == [f"Keep ${M}", f"Spend ${M}"]
    el = Element()
    el.selectbox.options.extend(["Under $50K"])
    el.selectbox.raw_value = "Under $50K"
    privacy.mask_element(el)
    assert list(el.selectbox.options) == ["Under $50K"] and el.selectbox.raw_value == "Under $50K"


def test_a_failure_blanks_a_display_element(monkeypatch):
    from streamlit.proto.Element_pb2 import Element
    el = Element()
    el.plotly_chart.spec = "{not json"
    privacy.mask_element(el)
    assert el.WhichOneof("type") == "empty"


def test_input_value_hides_numbers_that_may_be_money():
    assert privacy.input_value("YOUR_401K", 120_000) == M
    assert privacy.input_value("CHILDREN", [{"age": 3, "childcare_monthly": 1500}]) == M
    assert privacy.input_value("YOUR_COMPENSATION_BY_AGE", {40: 150_000}) == M
    assert privacy.input_value("TARGET_RETIREMENT_AGE", 55) == 55
    assert privacy.input_value("YOUR_401K_MATCH_PCT", 0.04) == 0.04
    assert privacy.input_value("STATE_TAX_RATE", 0.05) == 0.05
    assert privacy.input_value("ACTIVE_RETURN_SCENARIO", "historical") == "historical"
    assert privacy.input_value("INCLUDE_SOCIAL_SECURITY", True) is True


# --------------------------------------------------------------------------
# Plotly
# --------------------------------------------------------------------------

def _figure():
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[40, 50], y=[1e5, 2e6], name="Median",
                             hovertemplate="Age %{x}<br>median $%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Box(y=[1, 2, 3], name="Spread"))                # no template: default hover
    fig.add_trace(go.Scatter(x=[40, 50], y=[60, 70], yaxis="y2", name="Success",
                             hovertemplate="success %{y:.0f}%<extra></extra>"))
    fig.add_trace(go.Bar(x=[1, 2], y=[5e3, 6e3], text=[5000, 6000], name="Bars"))
    fig.update_layout(yaxis=dict(tickformat="$,.3~s", title="Portfolio"),
                      yaxis2=dict(ticksuffix="%", overlaying="y", side="right"),
                      hovermode="x unified",
                      annotations=[dict(text="Median $1.2M at 65", x=65, y=1.2e6)])
    return fig


def test_plotly_money_axis_loses_its_ticks_and_hovers():
    import plotly.io as pio
    fig = json.loads(privacy.mask_plotly_spec(pio.to_json(_figure(), validate=False)))
    lay, data = fig["layout"], fig["data"]
    assert lay["yaxis"]["showticklabels"] is False
    assert "showticklabels" not in lay["yaxis2"]                    # a percent axis keeps its ticks
    assert lay["hovermode"] == "x unified"                          # the x axis (age) is not money
    assert lay["annotations"][0]["text"] == f"Median ${M} at 65"
    assert data[0]["hovertemplate"] == f"Age %{{x}}<br>median ${M}<extra></extra>"
    assert data[1]["hovertemplate"] == f"%{{fullData.name}}: ${M}<extra></extra>"
    assert data[2]["hovertemplate"] == "success %{y:.0f}%<extra></extra>"
    assert data[3]["text"] == [f"${M}", f"${M}"]
    assert data[0]["y"] == fig["data"][0]["y"]                      # the shapes are untouched


def test_plotly_unified_hover_on_a_money_axis_becomes_closest():
    import plotly.graph_objects as go
    import plotly.io as pio
    fig = go.Figure(go.Bar(x=[5e3], y=["Brokerage"], orientation="h", hovertemplate="%{x:$,.0f}"))
    fig.update_layout(xaxis=dict(tickformat="$,.2~s"), hovermode="y unified")
    out = json.loads(privacy.mask_plotly_spec(pio.to_json(fig, validate=False)))
    assert out["layout"]["xaxis"]["showticklabels"] is False
    assert out["data"][0]["hovertemplate"] == f"${M}"
    fig.update_layout(hovermode="x unified")
    out = json.loads(privacy.mask_plotly_spec(pio.to_json(fig, validate=False)))
    assert out["layout"]["hovermode"] == "closest"


def test_plotly_pie_and_sankey():
    import plotly.graph_objects as go
    import plotly.io as pio
    pie = go.Figure(go.Pie(labels=["Housing  $2,400", "Food  $800"], values=[2400, 800], textinfo="label+value"))
    out = json.loads(privacy.mask_plotly_spec(pio.to_json(pie, validate=False)))["data"][0]
    assert out["labels"] == [f"Housing  ${M}", f"Food  ${M}"]
    assert out["textinfo"] == "label"
    assert out["hovertemplate"] == "%{label}<br>%{percent}<extra></extra>"
    sk = go.Figure(go.Sankey(valueformat="$,.0f",
                             node=dict(label=["Pay  $120K", "Taxes  $30K"]),
                             link=dict(source=[0], target=[1], value=[30_000])))
    out = json.loads(privacy.mask_plotly_spec(pio.to_json(sk, validate=False)))["data"][0]
    assert out["node"]["label"] == [f"Pay  ${M}", f"Taxes  ${M}"]
    assert out["node"]["hovertemplate"] == "%{label}<extra></extra>"
    assert out["link"]["hovertemplate"] == "<extra></extra>"


# --------------------------------------------------------------------------
# Number boxes
# --------------------------------------------------------------------------

def _box(label, icon="", has_max=False, max_value=0):
    from streamlit.proto.NumberInput_pb2 import NumberInput
    return NumberInput(label=label, icon=icon, has_max=has_max, max=max_value)


@pytest.mark.parametrize("box, money", [
    (_box("Purchase amount ($)"), True),
    (_box("Balance", icon=":material/attach_money:"), True),
    (_box("401(k)"), True),                                         # unknown: counted as money
    (_box("Your age"), False),
    (_box("Every N years"), False),
    (_box("Rate (%)"), False),
    (_box("APR", icon=":material/percent:"), False),
    (_box("Stop saving at", has_max=True, max_value=100), False),   # can't go above 150
    (_box("Investment fees (bps): type a value"), False),
    (_box("Number of children"), False),
])
def test_is_money_box(box, money):
    assert privacy.is_money_box(box) is money


# --------------------------------------------------------------------------
# The hook, on a small script
# --------------------------------------------------------------------------

SCRIPT = textwrap.dedent('''
    import sys
    sys.path.insert(0, {ui!r})
    import pandas as pd
    import plotly.graph_objects as go
    import streamlit as st
    from utils.privacy import install
    install()
    st.markdown("Balance **\\\\$1,234** today")
    st.metric("Net worth", "$1.2M", delta="+$12K")
    st.caption("Age 52, 85% success")
    with st.expander("Housing: $2,400/mo"):
        st.write("inside")
    st.selectbox("Group", ["Under $50K", "Over $50K"], key="grp")
    st.number_input("Balance ($)", value=5000, step=100, key="bal")
    st.number_input("Your age", value=40, key="age")
    fig = go.Figure(go.Scatter(x=[1, 2], y=[3e5, 4e5], hovertemplate="$%{{y:,.0f}}"))
    fig.update_layout(yaxis=dict(tickformat="$,.3~s"))
    st.plotly_chart(fig, key="chart")
    st.dataframe(pd.DataFrame({{"Name": ["A"], "Left": ["$12,345"], "Cost": [999], "Visits": [3]}}),
                 column_config={{"Cost": st.column_config.NumberColumn(format="dollar")}})
    st.html("<div title='$7,777'>$8,888</div><script>var a = '$1';</script>")
''').format(ui=os.path.join(_ROOT, "ui"))


@pytest.fixture
def script_app(tmp_path):
    from streamlit.testing.v1 import AppTest
    path = tmp_path / "app.py"
    path.write_text(SCRIPT)
    return AppTest.from_file(str(path), default_timeout=30)


def _element_protos(at):
    """(kind, proto) for every element and block the browser got."""
    def walk(node):
        for child in getattr(node, "children", {}).values():
            proto = getattr(child, "proto", None)
            if proto is not None:
                yield type(child).__name__, proto
            yield from walk(child)
    return list(walk(at._tree))


def _arrow_cells(proto):
    import pyarrow as pa
    table = pa.ipc.open_stream(pa.py_buffer(proto.data)).read_all()
    return table.to_pydict()


def test_hook_masks_everything_when_on(script_app):
    at = script_app
    at.session_state[privacy.KEY] = True
    at.run()
    assert not at.exception, at.exception
    assert at.markdown[0].value == f"Balance **\\${M}** today"
    assert at.metric[0].value == f"${M}" and at.metric[0].proto.delta == f"+${M}"
    assert at.caption[0].value == "Age 52, 85% success"
    assert at.expander[0].label == f"Housing: ${M}/mo"
    assert list(at.selectbox[0].options) == ["Under $50K", "Over $50K"]   # its text is its value
    bal, age = at.number_input(key="bal"), at.number_input(key="age")
    assert bal.proto.format == M and bal.value == 5000                     # shown masked, value kept
    assert age.proto.format == "%d" and age.value == 40
    spec = json.loads(next(p for k, p in _element_protos(at) if hasattr(p, "spec") and p.spec).spec)
    assert spec["layout"]["yaxis"]["showticklabels"] is False
    assert spec["data"][0]["hovertemplate"] == f"${M}"
    arrow = next(p for k, p in _element_protos(at) if k == "Dataframe")
    cells = _arrow_cells(arrow)
    assert cells["Left"] == [f"${M}"] and cells["Cost"] == [999] and cells["Visits"] == [3]
    assert json.loads(arrow.columns)["Cost"]["type_config"]["format"] == f"${M}"
    html = next(p for k, p in _element_protos(at) if type(p).__name__ == "Html").body
    assert html == f"<div title='${M}'>${M}</div><script>var a = '$1';</script>"
    # Typing a new amount still works, and the box stays masked.
    at.number_input(key="bal").set_value(6000).run()
    assert at.number_input(key="bal").value == 6000 and at.number_input(key="bal").proto.format == M


def test_hook_changes_nothing_when_off(script_app):
    at = script_app.run()
    assert not at.exception, at.exception
    assert at.markdown[0].value == "Balance **\\$1,234** today"
    assert at.metric[0].value == "$1.2M"
    assert at.expander[0].label == "Housing: $2,400/mo"
    assert at.number_input(key="bal").proto.format == "%d"
    spec = json.loads(next(p for k, p in _element_protos(at) if hasattr(p, "spec") and p.spec).spec)
    assert "showticklabels" not in spec["layout"]["yaxis"]


def test_install_is_idempotent_and_keeps_the_original():
    from streamlit.runtime.scriptrunner_utils.script_run_context import ScriptRunContext
    privacy.install()
    first = ScriptRunContext.enqueue
    privacy.install()
    assert ScriptRunContext.enqueue is first and first._hides_amounts
    original = first.__wrapped__
    assert not hasattr(original, "_hides_amounts")
    # A reloaded module (run-on-save) replaces the wrapper instead of stacking on it.
    import importlib
    import utils.privacy as module
    reloaded = importlib.reload(module)
    try:
        reloaded.install()
        assert ScriptRunContext.enqueue is not first
        assert ScriptRunContext.enqueue.__wrapped__ is original
    finally:
        globals()["privacy"] = reloaded


def test_session_flag_is_read_without_the_yield_callback():
    """The hook runs while a message is sent; the public session_state accessors call a
    callback that can stop the script there. It reads the private state under its lock."""
    from streamlit.runtime.state import SafeSessionState, SessionState

    def boom():
        raise AssertionError("yield callback called")
    ss = SafeSessionState(SessionState(), boom)
    ctx = type("Ctx", (), {"session_state": ss})()
    assert privacy._session_on(ctx) is False
    ss._state[privacy.KEY] = True
    assert privacy._session_on(ctx) is True


# --------------------------------------------------------------------------
# Saved with the display prefs; kept across a profile switch
# --------------------------------------------------------------------------

def test_saved_with_the_display_prefs():
    from utils import persist
    assert "hide_amounts" not in persist.build_prefs({})
    assert persist.build_prefs({"hide_amounts": True})["hide_amounts"] is True

    class St:
        session_state = {}
    persist.apply_prefs(St, {"hide_amounts": True}, [500])
    assert St.session_state["hide_amounts"] is True


def test_a_profile_switch_keeps_the_setting():
    src = open(os.path.join(_ROOT, "ui", "components", "profile_picker.py"), encoding="utf-8").read()
    assert '"hide_amounts", "hide_amounts_toggle"' in src


# --------------------------------------------------------------------------
# The whole app: nothing gets through
# --------------------------------------------------------------------------

LAZY = ("ret_more", "income", "spending", "savings", "debts", "tax", "whatif", "lifespan", "deepdives")
FORMAT_KEYS = ("tickformat", "hoverformat", "valueformat", "xhoverformat", "yhoverformat")


def _json_strings(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            if k != "template":
                yield from _json_strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _json_strings(v, key)
    elif isinstance(value, str) and key not in FORMAT_KEYS:
        yield key, value


def _proto_strings(msg):
    for field, value in msg.ListFields():
        if field.type == field.TYPE_STRING:
            for v in (value if privacy._is_repeated(field) else [value]):
                yield field.name, v
        elif field.type == field.TYPE_MESSAGE:
            for sub in (value if privacy._is_repeated(field) else [value]):
                if hasattr(sub, "ListFields"):
                    yield from _proto_strings(sub)


SKIP_FIELDS = {"id", "form_id", "spec", "columns", "srcdoc", "json_args", "url", "icon", "options",
               "raw_value", "default", "value"}


def leaks(at):
    """Every place a non-zero dollar amount would reach the page."""
    out = []
    for kind, proto in _element_protos(at):
        name = type(proto).__name__
        if name in ("IFrame", "ComponentInstance"):
            continue
        for field, text in _proto_strings(proto):
            if field not in SKIP_FIELDS and LEAK.search(text):
                out.append((name, field, text[:120]))
        if name == "PlotlyChart" and proto.spec:
            fig = json.loads(proto.spec)
            for k, ax in (fig.get("layout") or {}).items():
                if re.fullmatch(r"[xy]axis\d*", k) and "$" in str(ax.get("tickformat", "")) + str(ax.get("tickprefix", "")):
                    if ax.get("showticklabels") is not False:
                        out.append((name, k, "money axis shows its ticks"))
            for key, text in _json_strings(fig):
                if LEAK.search(text) or ("template" in key and ("$%{" in text or re.search(r"%\{[^}]*:\$", text))):
                    out.append((name, key, text[:120]))
        if name == "Arrow" and proto.data:
            for col, values in _arrow_cells(proto).items():
                for v in values:
                    if isinstance(v, str) and LEAK.search(v):
                        out.append((name, col, v[:120]))
            for col, cfg in (json.loads(proto.columns) if proto.columns else {}).items():
                fmt = (cfg.get("type_config") or {}).get("format") if isinstance(cfg, dict) else None
                if fmt in ("dollar", "accounting"):
                    out.append((name, col, "dollar column"))
        if name == "NumberInput" and privacy.is_money_box(proto) and proto.format != M:
            out.append((name, proto.label, "money box shows its value"))
    return out


def _planner_can_rerun(mp):
    """AppTest reads a segmented control's single choice as a list; teach it that."""
    from streamlit.testing.v1 import element_tree as et

    def indices(self):
        values = [self.value] if isinstance(self.value, str) else self.value
        return [self.options.index(self.format_func(v)) for v in values]
    mp.setattr(et.ButtonGroup, "indices", property(indices))


def _skip_extras(mp):
    """Stub the follow-up analyses (goal levers, what-if, FI, SWR, mortgage) as
    already done with no result. With the background pool off, AppTest drains
    them inline inside the one run -- the FI sweep alone measured 177s
    (2026-12-24), so the gs_skip run blows the 300s AppTest timeout. The main
    analysis still runs for real, so the page the leak scan sees carries real
    amounts; the extras' own sections render their not-computed state, which
    is also what a visitor sees while they compute in the background."""
    from utils import goal_levers
    from utils import sim_runner as sr
    empty = lambda *a, **k: sr.Plan("extra", (), {}, result={})  # noqa: E731
    for name in ("plan_networth_analysis", "plan_swr_analysis", "plan_mortgage_paydown",
                 "plan_age_scan"):
        mp.setattr(sr, name, empty)
    mp.setattr(goal_levers, "plan_goal_levers", empty)
    mp.setattr(sr, "active_lifecycle_toggles", lambda overrides: [])


@pytest.fixture(scope="module")
def planner():
    """The hosted planner with every lazy section loaded."""
    from streamlit.testing.v1 import AppTest
    mp = pytest.MonkeyPatch()
    mp.setenv("RETIREMENT_SIM_HOSTED", "1")
    _planner_can_rerun(mp)
    _skip_extras(mp)
    try:
        # 300s like the other full-planner fixtures: the main analysis alone
        # is minutes on a slow runner (180s was measured exceeded in CI,
        # 2026-12-21); the follow-up sweeps are stubbed out above.
        at = AppTest.from_file(APP_PATH, default_timeout=300).run()
        at.button(key="device_skip").click().run()
        next(b for b in at.button if b.label == "Open the retirement planner").click().run()
        at.button(key="gs_skip").click().run()
        for key in LAZY:
            at.session_state[f"_lz_{key}"] = True
        at.run()
        assert not at.exception, at.exception
        assert at.session_state["results"] is not None
        yield at
    finally:
        mp.undo()


def test_planner_shows_amounts_until_the_setting_is_on(planner):
    at = planner
    assert len(leaks(at)) > 20                      # the scan finds the amounts when they are shown
    assert at.toggle(key=privacy.TOGGLE_KEY).value is False
    at.toggle(key=privacy.TOGGLE_KEY).set_value(True).run()
    at.run()
    assert not at.exception, at.exception
    assert at.session_state[privacy.KEY] is True
    found = leaks(at)
    assert not found, "\n".join(map(str, found[:40]))
    # What the visitor is trying stays readable.
    md = " ".join(m.value for m in at.markdown)
    assert "Amounts hidden" in md
    assert at.number_input(key="ay_your_age").proto.format != M
    assert any(re.search(r"\d+(\.\d)?%", m.value) for m in at.markdown)
    # Off again: the amounts come back.
    at.toggle(key=privacy.TOGGLE_KEY).set_value(False).run()
    assert at.session_state[privacy.KEY] is False
    assert len(leaks(at)) > 20


def test_checkup_hides_amounts_too():
    from streamlit.testing.v1 import AppTest
    mp = pytest.MonkeyPatch()
    mp.setenv("RETIREMENT_SIM_HOSTED", "1")
    _planner_can_rerun(mp)
    try:
        at = AppTest.from_file(APP_PATH, default_timeout=120).run()
        at.button(key="device_skip").click().run()
        start = next(b for b in at.button if "check" in b.label.lower())
        start.click().run()
        assert not at.exception, at.exception
        at.toggle(key=privacy.TOGGLE_KEY).set_value(True).run()
        assert not at.exception, at.exception
        found = leaks(at)
        assert not found, "\n".join(map(str, found[:40]))
    finally:
        mp.undo()
