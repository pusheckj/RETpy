"""Phones and tablets: the layout follows the screen width (theme.css media
queries), and the Spending charts that can't reflow are drawn in a regular and
a compact version that CSS switches between.

Regressions these pin, all found on an iPhone (390x664):
  * the sticky top card filled ~70% of the screen and the page scrolled under it
  * its toolbar stacked into four rows: the <=1100px column-stacking rule
    out-ranked the top card's own rules (one extra type selector)
  * the spending donut was squeezed to ~80px by a right-hand legend, and the
    monthly chart's labels (one per month) collided
"""
import os
import re
import sys

import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from components import spending_dashboard as sd  # noqa: E402

CSS = open(os.path.join(_ROOT, "ui", "styles", "theme.css"), encoding="utf-8").read()


def _media(query: str) -> str:
    """Concatenated bodies of every @media block with exactly this query."""
    blocks = re.findall(r"@media\s*" + re.escape(query) + r"\s*\{(.*?)\n\}", CSS, re.S)
    assert blocks, f"no @media {query} block"
    return "\n".join(blocks)


def test_top_card_scrolls_away_on_phones_and_short_screens():
    body = _media("(max-width: 768px), (max-height: 600px)")
    assert re.search(r"st-key-mc-topbar\)\s*\{\s*position:\s*static", body)


def test_phone_frame_uses_narrow_gutters():
    body = _media("(max-width: 640px)")
    assert "padding: 56px 12px 48px" in body


def test_top_card_is_not_caught_by_the_tablet_column_stacking_rule():
    """The generic rule stacks every main-pane column row; the top card has none
    now (two keyed flex rows), so nothing in it needs an exception."""
    stack = _media("(max-width: 1100px)")
    assert 'section[data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]' in stack
    assert not re.search(r"st-key-mc-topbar[^{]*stColumn", CSS)        # no per-column rules left


def test_compact_charts_show_only_on_phones():
    assert re.search(r'stLayoutWrapper"\]:has\(> \[class\*="st-key-mc-narrow-"\]\)\s*\{\s*display:\s*none', CSS)
    phone = _media("(max-width: 640px)")
    assert re.search(r'st-key-mc-wide-"\]\)\s*\{\s*display:\s*none', phone)


def _avg():
    return pd.Series({"Housing": 4000.0, "Utilities": 300.0, "Food & groceries": 800.0})


def test_compact_donut_puts_the_legend_under_the_ring():
    wide, compact = sd.pie_figure(_avg(), dark=False), sd.pie_figure(_avg(), dark=False, compact=True)
    assert wide.layout.legend.orientation in (None, "v") and wide.layout.legend.x == 0.45
    assert compact.layout.legend.orientation == "h" and compact.layout.legend.y < 0.5
    assert list(compact.data[0].domain.x) == [0.12, 0.88]
    assert compact.layout.annotations[0].x == 0.5          # total sits in the ring's hole


def _table():
    months = pd.period_range("2025-01", "2025-12", freq="M")
    return pd.DataFrame({"Housing": [4000.0] * 12, "Net": [4000.0] * 12}, index=months)


def test_compact_monthly_chart_labels_every_third_month():
    assert sd.monthly_figure(_table(), [], False).layout.xaxis.dtick == "M1"
    assert sd.monthly_figure(_table(), [], False, compact=True).layout.xaxis.dtick == "M3"


class _Ctx:
    def __init__(self, calls, key):
        calls.append(("container", key))

    def __enter__(self): return self
    def __exit__(self, *a): return False


class _St:
    def __init__(self, narrow=None):
        self.calls = []
        self.session_state = {"_viewport_narrow": narrow}   # None = the page does not know the width yet

    def container(self, key=None): return _Ctx(self.calls, key)
    def plotly_chart(self, fig, **kw): self.calls.append(("chart", kw["key"]))


def test_chart_helper_draws_both_versions_with_stable_keys(monkeypatch):
    built = []
    st = _St(narrow=None)
    monkeypatch.setattr(sd, "style_fig", lambda fig, st, **kw: fig)   # theme styling needs a live session
    sd._chart(st, lambda compact: built.append(compact) or sd.pie_figure(_avg(), False, compact),
              "sp_avg_donut", {})
    assert built == [False, True]
    assert ("container", "mc-wide-sp_avg_donut") in st.calls and ("container", "mc-narrow-sp_avg_donut") in st.calls
    assert ("chart", "sp_avg_donut") in st.calls and ("chart", "sp_avg_donut_compact") in st.calls


def test_chart_helper_draws_one_version_once_the_width_is_known(monkeypatch):
    import utils.plot_theme as pt
    monkeypatch.setattr(pt, "style_fig", lambda fig, st, **kw: fig)
    for narrow in (True, False):
        built = []
        st = _St(narrow=narrow)
        sd._chart(st, lambda compact: built.append(compact) or sd.pie_figure(_avg(), False, compact),
                  "sp_avg_donut", {})
        assert built == [narrow]
        assert [c for c in st.calls if c[0] == "container"] == [("container", "mc-chart-sp_avg_donut")]
        assert [c for c in st.calls if c[0] == "chart"] == [("chart", "sp_avg_donut")]


def test_touch_swipes_on_charts_scroll_the_page():
    """Plotly's drag layer captured swipes that began on a chart (the chart
    panned instead of the page scrolling). On touch screens touches pass
    through; desktop (mouse) keeps drag-to-zoom."""
    touch = _media("(hover: none) and (pointer: coarse)")
    assert re.search(r"\.js-plotly-plot \.draglayer \*\s*\{\s*pointer-events:\s*none", touch)


def test_touch_page_scrolls_vertically_only():
    touch = _media("(hover: none) and (pointer: coarse)")
    main = re.search(r'section\[data-testid="stMain"\]\s*\{([^}]*)\}', touch)
    assert main, "no stMain rule for touch screens"
    assert "overflow-x: hidden" in main.group(1)
    assert "touch-action: pan-y pinch-zoom" in main.group(1)
    assert "overscroll-behavior-x: none" in main.group(1)


APP = open(os.path.join(_ROOT, "ui", "app.py"), encoding="utf-8").read()
ANIM = open(os.path.join(_ROOT, "ui", "components", "animations.py"), encoding="utf-8").read()


def test_phone_bar_only_on_phones_and_sticky_there():
    assert re.search(r'stLayoutWrapper"\]:has\(> \.st-key-mc-phonebar\),\s*\.mc-show-results\s*\{\s*display:\s*none', CSS)
    phone = _media("(max-width: 640px)")
    bar = re.search(r'stLayoutWrapper"\]:has\(> \.st-key-mc-phonebar\)\s*\{([^}]*)\}', phone)
    assert bar and "position: sticky" in bar.group(1) and "top: 0" in bar.group(1)


def test_every_jump_chip_targets_a_real_section():
    import ast
    sections = ast.literal_eval(re.search(r"_JUMP_SECTIONS = (\[.*?\])\n", APP, re.S).group(1))
    for key, _label in sections:
        assert f'key="mc-tile-{key}"' in APP, f"chip {key!r} has no section"
    assert "data-mc-jump" in ANIM and "function mcJump" in ANIM


def test_inputs_open_full_screen_with_show_results_on_phones():
    phone = _media("(max-width: 640px)")
    assert re.search(r'stSidebar"\]\[aria-expanded="true"\]\s*\{[^}]*width:\s*100vw', phone)
    assert "data-mc-show-results" in APP and "function mcShowResults" in ANIM
    # closes the panel, and starts the run only when the inputs changed
    body = ANIM[ANIM.index("function mcShowResults"):ANIM.index("function showResultsLabel")]
    assert "stSidebarCollapseButton" in body and "!run.disabled" in body


def test_touch_controls_are_finger_sized():
    touch = _media("(hover: none) and (pointer: coarse)")
    assert re.search(r'\[data-testid\^="stBaseButton"\],[\s\S]*?min-height:\s*44px', touch)
    assert re.search(r'stTooltipHoverTarget"\]::after\s*\{[^}]*inset:\s*-12px', touch)


def test_long_explanations_fold_on_phones():
    phone = _media("(max-width: 640px)")
    assert re.search(r"\[data-mc-clamp\]\s*\{[^}]*-webkit-line-clamp:\s*3", phone)
    assert "function foldText" in ANIM and "data-mc-clamp" in ANIM


def test_dark_mode_covers_segmented_controls_tooltips_and_tables():
    from components.theme_toggle import _DARK_CSS
    assert 'stBaseButton-segmented_control"]' in _DARK_CSS
    assert '[data-baseweb="tooltip"] > div' in _DARK_CSS
    assert "invert(" in _DARK_CSS and "stDataFrameResizable" in _DARK_CSS
    # hover looks must not stick after a tap on touch screens
    assert "@media (hover: hover)" in _DARK_CSS


def test_tooltip_animation_never_touches_the_popper_positioned_element():
    from components import animations
    src = open(animations.__file__).read()
    assert '[data-baseweb="tooltip"], [data-testid="stTooltipContent"]' not in src


def test_phone_mode_switch_sits_below_cloud_toolbar():
    """Streamlit Cloud's Share/star/edit/GitHub toolbar owns the top-right
    header band; the planner switch overlapped it and clipped "Learn".
    On phones it sits below that band, full width, with matching padding."""
    phone = _media("(max-width: 640px)")
    assert re.search(
        r'stLayoutWrapper"\]:has\(> \.st-key-mc-mode-switch-gutter\) \{\s*'
        r"top: 54px; left: 12px; right: 12px;", phone)
    assert re.search(
        r'stApp:has\(\.st-key-mc-mode-switch-gutter\) '
        r'\[data-testid="stMainBlockContainer"\] \{\s*padding-top: 104px !important;', phone)


def test_simulation_fan_fits_phone_width():
    """The paths-fan overlay was a fixed 520px card: wider than a phone, it
    rendered as a full-width white band. Its width follows the viewport."""
    assert "Math.min(520, paneW-56)" in ANIM  # paneW = viewport minus open sidebar
    assert "max-width:calc(100vw - 24px)" in ANIM


def test_sidebar_mode_switch_labels_do_not_overlap():
    """Three mode labels in a 260-328px sidebar overlapped on iPad
    (820x1180, 1024x768): segments share the width, labels ellipsize."""
    assert re.search(
        r"\.st-key-mc-mode-switch-sidebar \[role=\"radiogroup\"\] label \{\s*"
        r"flex: 1 1 0; min-width: 0;", CSS)
    assert re.search(
        r"\.st-key-mc-mode-switch-sidebar \[role=\"radiogroup\"\] p \{[^}]*"
        r"text-overflow: ellipsis;", CSS)


def test_tablet_main_gutters_narrower():
    tablet = _media("(min-width: 641px) and (max-width: 1100px)")
    assert "padding-left: 24px; padding-right: 24px" in tablet


def test_simulation_fan_centres_on_main_pane():
    """With the sidebar open the viewport-centred fan sat half over it."""
    assert "stSidebar\"][aria-expanded=\"true\"]" in ANIM
    assert "sbW+paneW/2" in ANIM
    assert "Math.min(520, paneW-56)" in ANIM


def test_phone_mode_switch_labels_fit_one_row():
    """390/360px renders: "Retirement planner" spilled over its pill and
    overlapped both neighbours at 360px. Segments share the width equally
    and labels shrink/wrap instead of overflowing."""
    phone = _media("(max-width: 640px)")
    assert re.search(
        r'st-key-mc-mode-switch"\] \[role="radiogroup"\] label \{\s*'
        r"flex: 1 1 0; min-width: 0;", phone)
    assert re.search(
        r'st-key-mc-mode-switch"\] \[role="radiogroup"\] label p \{\s*'
        r"font-size: 13px !important;", phone)
    narrow = _media("(max-width: 380px)")
    assert re.search(
        r'st-key-mc-mode-switch"\] \[role="radiogroup"\] label p \{\s*'
        r"font-size: 12px !important;", narrow)


def test_learn_does_not_start_under_a_blank_band_on_phones():
    """Learn's switch rendered ~136px down (frame padding + hidden persist
    gap) while check-up starts at the top."""
    phone = _media("(max-width: 640px)")
    assert re.search(
        r"stApp:has\(\.st-key-mc-education-root\) "
        r'\[data-testid="stMainBlockContainer"\] \{\s*padding-top: 64px;', phone)
    assert ".st-key-mc-education-root { margin-top: -72px; }" in phone


def test_welcome_offers_learn():
    """New visitors could not reach Learn: the welcome screen had only the
    check-up and planner cards."""
    from components import welcome
    assert [p[0] for p in welcome.PATHS] == ["simple", "full", "education"]


def test_learn_page_has_readable_desktop_width():
    """Desktop UI test (1440/1920): Learn was full-bleed — 1800px text lines
    at 1920 — while the check-up sits in a centered column. Learn now caps
    at 980px; the welcome screen widens for its three path cards."""
    assert ".st-key-mc-education-root { width: 100%; max-width: 980px; margin: 0 auto; }" in CSS
    assert ".st-key-mc-welcome { width: 100%; max-width: 1120px; margin: 0 auto; }" in CSS


def test_learn_tool_rows_stack_and_metrics_go_two_up_on_phones():
    """2026-12-26 owner screenshot: flagship-tool metrics overlapped/clipped
    on iPhone. The global two-up metric rule matches any row containing a
    metric, so a tool's outer controls/results row halved and the metric
    row inside halved again (~80px columns, "$1,645,410" over its
    neighbour). Learn rows stack full-width; only a row whose columns hold
    a metric directly (exact child chain) goes two-up, and the stacking
    selector must outrank the global rule's (0,5,1) specificity."""
    tablet = _media("(max-width: 1100px)")
    assert re.search(
        r"html:root section\[data-testid=\"stMain\"\]\s*"
        r"\.st-key-mc-education-root\.st-key-mc-education-root\s*"
        r"\[data-testid=\"stHorizontalBlock\"\] > \[data-testid=\"stColumn\"\] \{\s*"
        r"flex: 1 1 100% !important;", tablet)
    assert re.search(
        r"st-key-mc-education-root\s*"
        r"\[data-testid=\"stHorizontalBlock\"\]:has\(\s*"
        r"> \[data-testid=\"stColumn\"\] > \[data-testid=\"stVerticalBlock\"\]\s*"
        r"> \[data-testid=\"stElementContainer\"\] > \[data-testid=\"stMetric\"\]\)\s*"
        r"> \[data-testid=\"stColumn\"\] \{\s*"
        r"flex: 1 1 calc\(50% - 8px\) !important;", tablet)
    phone = _media("(max-width: 640px)")
    assert re.search(
        r"st-key-mc-education-root \[data-testid=\"stMetricValue\"\] \{\s*"
        r"font-size: clamp\(18px, 6vw, 24px\);", phone)
