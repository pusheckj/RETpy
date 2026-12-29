"""Real diagrams for lesson "See it" steps (diagram-first, few words).

Every lesson visualization spec (kind/title/description/alt_text in the
content files) has a matching entry here keyed by its exact title, carrying
the same illustrative numbers the description states. ``render_diagram``
draws it with Plotly (already a UI dependency); the lesson view keeps the
alt text as a caption so meaning never depends on seeing the chart.

Spec shapes:
  bar:     {"kind", "labels", "values", "unit": "$"|"%"|"", "note"?}
  stacked: {"kind", "categories", "segments": [(name, [values]), ...]}
  line:    {"kind", "x": [...], "x_title", "series": [(name, [y]), ...]}
  scale:   {"kind", "lo", "hi", "unit", "markers": [(value, label), ...],
            "band": (lo, hi, label)?}   # gauge / range / step tiers
  boxes:   {"kind", "boxes": [(heading, [lines]), ...]}
  table:   {"kind", "columns", "rows"}
Series values may be generated with the helpers below so compound-growth
lines match the stated assumptions exactly instead of hand-typed points.
"""
from __future__ import annotations

try:
    from education.md import esc
except Exception:  # standalone import (tests add ui/ to path differently)
    from md import esc  # type: ignore

COLORS = ["#0b6e63", "#b45309", "#1d4ed8", "#7c3aed", "#be185d", "#475569"]


def _compound(start, rate, years, step=5):
    return [round(start * (1 + rate) ** y) for y in range(0, years + 1, step)]


def _decline(start, rate, years, step=5):
    return [round(start / (1 + rate) ** y) for y in range(0, years + 1, step)]


def _years(years, step=5):
    return list(range(0, years + 1, step))


DIAGRAMS = {
    # --- Modules 1-5 ---
    "Assets, debts, and what is left": {
        "kind": "stacked", "categories": ["Assets", "Debts", "Net worth"],
        "segments": [("Investable", [750000, 0, 0]),
                     ("Home & other", [500000, 0, 0]),
                     ("Owed", [0, 210000, 0]),
                     ("Yours", [0, 0, 1040000])]},
    "Savings balance under a steady monthly gap": {
        "kind": "line", "x": _years(5, 1), "x_title": "Years",
        "series": [("Savings", [60000, 48000, 36000, 24000, 12000, 0])]},
    "After-tax value of a $10,000 withdrawal by account": {
        "kind": "bar", "unit": "$",
        "labels": ["Traditional", "Roth (qualified)", "Brokerage*"],
        "values": [8500, 10000, 9550],
        "note": "*Brokerage taxed only on its $3,000 gain (illustrative 15%)."},
    "Who funds $60,000 of spending?": {
        "kind": "stacked", "categories": ["Retiree A", "Retiree B"],
        "segments": [("Social Security", [36000, 24000]),
                     ("Pension", [12000, 0]),
                     ("Withdrawals", [12000, 36000])]},
    "Funding $75,000 of annual expenses": {
        "kind": "stacked", "categories": ["$75,000 spending"],
        "segments": [("Social Security", [30000]), ("Pension", [15000]),
                     ("Interest & dividends", [6000]),
                     ("Investment sales", [24000])]},
    "From gross income to spendable income": {
        "kind": "stacked", "categories": ["Gross", "Spendable"],
        "segments": [("Spendable", [61000, 61000]), ("Tax", [9000, 0])]},
    "Essential and discretionary spending versus guaranteed income": {
        "kind": "stacked", "categories": ["Spending", "Guaranteed income"],
        "segments": [("Essential", [48000, 45000]),
                     ("Discretionary", [24000, 0])],
        "note": "Total gap $27,000; essential gap only $3,000."},
    "RMDs as a share of the account over time": {
        "kind": "line", "x": [73, 75, 80, 85, 90], "x_title": "Age",
        "unit": "%",
        "series": [("Required % of balance", [3.8, 4.1, 5.0, 6.3, 8.2])],
        "note": "Illustrative, from IRS life-expectancy divisors."},
    "A hypothetical bad year by asset type": {
        "kind": "bar", "unit": "$", "labels": ["Stocks", "Bonds", "Cash"],
        "values": [80000, 97000, 100000],
        "note": "Hypothetical year, starting from $100,000 each."},
    "Growth with low versus high fund fees": {
        "kind": "line", "x": _years(25), "x_title": "Years",
        "series": [("0.05% fee", _compound(500000, 0.0595, 25)),
                   ("1% fee", _compound(500000, 0.05, 25))],
        "note": "Hypothetical 6% gross return."},
    "Allocation drift and rebalancing": {
        "kind": "stacked",
        "categories": ["Target 60/40", "Drifted ~65/35", "Rebalanced"],
        "segments": [("Stocks", [600000, 750000, 690000]),
                     ("Bonds", [400000, 400000, 460000])]},
    "Nominal growth versus purchasing power": {
        "kind": "line", "x": _years(20), "x_title": "Years",
        "series": [("Nominal (6%)", _compound(100000, 0.06, 20)),
                   ("Purchasing power", _compound(100000, 1.06 / 1.03 - 1, 20))],
        "note": "Purchasing power at 3% inflation, in today's dollars."},
    "Purchasing power of $1,000 over time at 3 percent inflation": {
        "kind": "bar", "unit": "$",
        "labels": ["Today", "In 10 years", "In 20 years"],
        "values": [1000, 744, 554]},
    "Future cost of today's $70,000 lifestyle": {
        "kind": "line", "x": _years(30, 10), "x_title": "Years",
        "series": [("2% inflation", _compound(70000, 0.02, 30, 10)),
                   ("3% inflation", _compound(70000, 0.03, 30, 10)),
                   ("5% inflation", _compound(70000, 0.05, 30, 10))]},
    "Real value of a fixed pension; healthcare cost paths": {
        "kind": "line", "x": _years(20), "x_title": "Years",
        "series": [("Pension buying power", _decline(2000, 0.03, 20)),
                   ("Healthcare at 3%", [round(v / 5) for v in
                                          _compound(10000, 0.03, 20)]),
                   ("Healthcare at 5%", [round(v / 5) for v in
                                          _compound(10000, 0.05, 20)])],
        "note": "Monthly dollars. Healthcare lines are a $10,000/yr budget "
                "shown per month."},
    "Real growth under two inflation assumptions": {
        "kind": "line", "x": _years(25), "x_title": "Years",
        "series": [("2% inflation", _compound(500000, 1.06 / 1.02 - 1, 25)),
                   ("5% inflation", _compound(500000, 1.06 / 1.05 - 1, 25))],
        "note": "Today's dollars, hypothetical 6% nominal return."},
    "First-year withdrawals at 3, 4, and 5 percent": {
        "kind": "bar", "unit": "$", "labels": ["3%", "4%", "5%"],
        "values": [30000, 40000, 50000],
        "note": "On a $1,000,000 portfolio."},
    "Year-two withdrawal by method after a decline": {
        "kind": "bar", "unit": "$",
        "labels": ["Fixed-dollar", "% of balance", "Inflation-adjusted"],
        "values": [40000, 32000, 41200],
        "note": "Balance after decline: $800,000."},
    "Current withdrawal rate against guardrails": {
        "kind": "scale", "lo": 2, "hi": 7, "unit": "%",
        "band": (3.2, 4.8, "Guardrail zone"),
        "markers": [(3.2, "Lower 3.2%"), (4.0, "Start 4%"),
                    (4.8, "Upper 4.8%"), (5.5, "Now ~5.5% → trim")]},
    "Bad-first versus good-first return sequences": {
        "kind": "line", "x": _years(3, 1), "x_title": "Years",
        "series": [("Bad years first", [1000000, 860000, 885000, 920000]),
                   ("Good years first", [1000000, 1040000, 1015000, 983000])],
        "note": "Same returns, different order; $60,000/yr withdrawn."},
    "Reserve plus invested portfolio": {
        "kind": "stacked", "categories": ["$1,000,000"],
        "segments": [("Cash reserve (2 yrs)", [80000]),
                     ("Invested", [920000])]},
    # --- Modules 6-10 ---
    "Where yearly returns tend to land": {
        "kind": "scale", "lo": -18, "hi": 30, "unit": "%",
        "band": (-6, 18, "About 2 years in 3"),
        "markers": [(-6, "−6%"), (6, "Expected 6%"), (18, "+18%")]},
    "Two paths, identical average return": {
        "kind": "line", "x": _years(10, 2), "x_title": "Years",
        "series": [("Losses last", [500000, 540000, 575000, 600000, 625000,
                                     650000]),
                   ("Losses first", [500000, 420000, 470000, 520000, 555000,
                                      590000])],
        "note": "Illustrative paths, same average return, $25,000/yr out."},
    "1,000 modeled retirements": {
        "kind": "stacked", "categories": ["1,000 runs"],
        "segments": [("Lasted to 95 (850)", [850]),
                     ("Ran out earlier (150)", [150])],
        "note": "85% success = share of modeled scenarios, not a guarantee."},
    "One plan, three historical starts": {
        "kind": "line", "x": _years(15, 3), "x_title": "Years after retiring",
        "series": [("1973 start", [100, 72, 58, 52, 55, 60]),
                   ("2000 start", [100, 78, 85, 92, 105, 118]),
                   ("2008 start", [100, 80, 95, 110, 128, 145])],
        "unit": "%", "note": "Illustrative balance, % of starting amount."},
    "What $10,000 withdrawn leaves you": {
        "kind": "bar", "unit": "$",
        "labels": ["Traditional IRA", "Brokerage", "Roth IRA"],
        "values": [7800, 9400, 10000],
        "note": "After tax at the lesson's illustrative rates."},
    "Tax on $20,000 by income type": {
        "kind": "bar", "unit": "$",
        "labels": ["Ordinary income", "Qualified dividends", "Long-term gain*"],
        "values": [4400, 3000, 1200],
        "note": "*Gain is $8,000 of a $20,000 sale. Illustrative rates."},
    "Income sliced into brackets": {
        "kind": "stacked", "categories": ["$100,000 income"],
        "segments": [("Deduction 0%", [30000]), ("10% slice", [20000]),
                     ("12% slice", [30000]), ("22% slice (marginal)", [20000])],
        "note": "Illustrative slices; total tax $12,000 = 12% effective."},
    "Premiums step up at IRMAA thresholds": {
        "kind": "scale", "lo": 0, "hi": 4, "unit": "",
        "band": (1, 2, "One tier: flat premium"),
        "markers": [(1, "Threshold"), (2, "Next threshold → jump"),
                    (2.05, "$1 over = full step")]},
    "Traditional balance with and without conversions": {
        "kind": "bar", "unit": "$",
        "labels": ["No conversions", "8 yrs of conversions"],
        "values": [1200000, 720000],
        "note": "Illustrative balance at 73; ~$480,000 moved to Roth."},
    "Earnings years that count": {
        "kind": "stacked", "categories": ["35-year worker", "25-year worker"],
        "segments": [("Years counted", [35, 25]), ("Zero years", [0, 10])],
        "note": "Benefits average the highest 35 years."},
    "Cumulative benefits by claiming age": {
        "kind": "line", "x": [62, 67, 70, 75, 79, 83, 90],
        "x_title": "Age",
        "series": [("Claim 62 ($1,400/mo)",
                    [0, 84000, 134400, 218400, 285600, 352800, 470400]),
                   ("Claim 67 ($2,000/mo)",
                    [0, 0, 72000, 192000, 288000, 384000, 552000]),
                   ("Claim 70 ($2,480/mo)",
                    [0, 0, 0, 148800, 267840, 386880, 595200])],
        "note": "Before taxes and COLAs; crossings near 79 and 82–83."},
    "Household benefits before and after a death": {
        "kind": "stacked", "categories": ["Both living", "Survivor"],
        "segments": [("Higher benefit", [3000, 3000]),
                     ("Smaller benefit", [1500, 0])],
        "note": "Monthly benefits."},
    "A pension with and without a COLA": {
        "kind": "line", "x": _years(30, 6), "x_title": "Years", "unit": "%",
        "series": [("With COLA", [100, 100, 100, 100, 100, 100]),
                   ("Fixed (3% inflation)",
                    [round(100 / 1.03 ** y) for y in _years(30, 6)])],
        "note": "Purchasing power, % of starting value."},
    "What each part covers": {
        "kind": "boxes",
        "boxes": [("Part A — hospital", ["Inpatient hospital care",
                                         "Skilled nursing after a qualifying stay",
                                         "Hospice", "Usually premium-free"]),
                  ("Part B — doctors", ["Doctors & outpatient care",
                                        "Monthly premium + deductible",
                                        "Typically 20% coinsurance",
                                        "No out-of-pocket cap (Original)"])]},
    "Advantage versus Original plus Medigap": {
        "kind": "table",
        "columns": ["", "Medicare Advantage", "Original + Medigap + Part D"],
        "rows": [["Premiums", "Often lower", "Higher"],
                 ["Providers", "Network", "Any Medicare provider"],
                 ["Out-of-pocket cap", "Yearly cap", "Little point-of-care cost"],
                 ["Drugs", "Usually included", "Separate Part D plan"],
                 ["Switching", "Restrictions apply", "Medigap rules apply"]]},
    "Layers of healthcare spending": {
        "kind": "stacked", "categories": ["Annual healthcare spending"],
        "segments": [("Premiums (predictable)", [6000]),
                     ("Deductibles", [1500]),
                     ("Copays & coinsurance", [2000]),
                     ("Dental/vision (uncovered)", [1000])],
        "note": "Illustrative layers; only premiums are predictable."},
    "Spread of lifetime healthcare costs": {
        "kind": "scale", "lo": 0, "hi": 500, "unit": "k",
        "band": (50, 200, "Typical range"),
        "markers": [(100, "Typical"), (450, "Long-term-care tail")]},
    "Spending is lumpy, not smooth": {
        "kind": "bar", "unit": "$",
        "labels": ["Year 1", "Year 2", "Year 3", "Year 4", "Year 5"],
        "values": [72000, 70000, 108000, 73000, 71000],
        "note": "Budget $72,000; spike year +$36,000 (roof, car, dental)."},
    "Portfolio through a downturn, two behaviors": {
        "kind": "line", "x": _years(6, 1), "x_title": "Years", "unit": "%",
        "series": [("Spend from cash", [100, 80, 88, 97, 103, 108, 112]),
                   ("Sell throughout", [100, 80, 84, 89, 92, 95, 97])],
        "note": "Illustrative balance, % of start, through a 20% fall."},
    "Income and tax before and after a death": {
        "kind": "bar", "unit": "$",
        "labels": ["Married income", "Survivor income"],
        "values": [110000, 80000],
        "note": "Tax barely falls: single brackets are about half as wide."},
    "How assets pass at death": {
        "kind": "boxes",
        "boxes": [("Beneficiary named", ["Retirement accounts & insurance",
                                         "Pass directly to named people",
                                         "Overrides the will"]),
                  ("Jointly owned", ["Pass to the co-owner"]),
                  ("Everything else", ["Through the will",
                                       "Possibly probate"])]},
}


def _fmt(value, unit):
    if unit == "$":
        return f"${value:,.0f}"
    if unit == "%":
        return f"{value:g}%"
    if unit == "k":
        return f"${value:g}k"
    return f"{value:g}"


def build_figure(spec):
    """Plotly figure for a bar/stacked/line/scale spec, phone-sized."""
    import plotly.graph_objects as go

    kind = spec["kind"]
    unit = spec.get("unit", "$" if kind in ("bar", "stacked", "line") else "")
    fig = go.Figure()
    if kind == "bar":
        fig.add_trace(go.Bar(
            x=spec["labels"], y=spec["values"], marker_color=COLORS[0],
            text=[_fmt(v, unit) for v in spec["values"]],
            textposition="outside",
            hovertemplate="%{x}: %{text}<extra></extra>"))
    elif kind == "stacked":
        for i, (name, values) in enumerate(spec["segments"]):
            fig.add_trace(go.Bar(
                x=spec["categories"], y=values, name=name,
                marker_color=COLORS[i % len(COLORS)],
                text=[_fmt(v, unit) if v else "" for v in values],
                textposition="inside", textangle=0,
                textfont=dict(size=12),
                hovertemplate=f"{name}: %{{text}}<extra></extra>"))
        fig.update_layout(barmode="stack")
    elif kind == "line":
        for i, (name, values) in enumerate(spec["series"]):
            fig.add_trace(go.Scatter(
                x=spec["x"], y=values, name=name, mode="lines+markers",
                line=dict(color=COLORS[i % len(COLORS)], width=3),
                marker=dict(size=6),
                hovertemplate=f"{name}: %{{y:,.0f}}<extra></extra>"))
        fig.update_xaxes(title_text=spec.get("x_title", ""))
    elif kind == "scale":
        lo, hi = spec["lo"], spec["hi"]
        fig.add_trace(go.Bar(
            x=[hi - lo], y=[""], base=[lo], orientation="h",
            marker_color="#e2e8f0", hoverinfo="skip", showlegend=False))
        if spec.get("band"):
            blo, bhi, blabel = spec["band"]
            fig.add_trace(go.Bar(
                x=[bhi - blo], y=[""], base=[blo], orientation="h",
                marker_color=COLORS[0], name=blabel,
                hovertemplate=f"{blabel}<extra></extra>"))
        for i, (value, label) in enumerate(spec["markers"]):
            # Stagger labels above/below so close markers don't collide;
            # the band keeps the legend, markers are labeled in place.
            fig.add_trace(go.Scatter(
                x=[value], y=[""], mode="markers+text", text=[label],
                textposition="top center" if i % 2 == 0
                else "bottom center",
                textfont=dict(size=12), name=label, showlegend=False,
                marker=dict(size=12, color=COLORS[1],
                            symbol="diamond"),
                hovertemplate=f"{label}<extra></extra>"))
        fig.update_layout(barmode="overlay")
        fig.update_xaxes(range=[lo, hi],
                         ticksuffix="%" if unit == "%" else "")
        fig.update_yaxes(visible=False)
    else:
        return None
    # Headroom so outside value labels / line peaks are never clipped,
    # and top margin sized for a wrapping horizontal legend (phone:
    # ~2 entries per row) so it never overlaps the plot.
    if kind == "bar" and spec["values"]:
        fig.update_yaxes(range=[0, max(spec["values"]) * 1.18])
    elif kind == "stacked":
        totals = [sum(vals[i] for _, vals in spec["segments"])
                  for i in range(len(spec["categories"]))]
        if totals:
            fig.update_yaxes(range=[0, max(totals) * 1.12])
    elif kind == "line":
        vals = [v for _, vs in spec["series"] for v in vs]
        if vals and min(vals) >= 0:
            fig.update_yaxes(range=[0, max(vals) * 1.12])
    legend_entries = sum(1 for tr in fig.data
                         if tr.showlegend is not False and tr.name)
    top = 36 if legend_entries <= 2 else 64
    fig.update_layout(
        height=300, margin=dict(l=8, r=8, t=top, b=8),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                    font=dict(size=12)),
        font=dict(size=13), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", bargap=0.35,
    )
    fig.update_yaxes(gridcolor="rgba(100,116,139,0.25)", zeroline=False,
                     tickprefix="$" if unit == "$" else "",
                     ticksuffix="%" if unit == "%" else "")
    return fig


def personalized_spec(title, seed):
    """Diagram spec rebuilt from the user's entered values, or None.

    Only diagrams whose numbers map directly onto entered accounts /
    income are personalized; the rest keep their illustrative figures.
    ``seed`` is profile_context.exercise_defaults() (None = generic,
    including when hide-amounts is on).
    """
    if not seed:
        return None
    f = seed.get("_facts") or {}
    inv, home = f.get("investable"), f.get("home_value") or 0
    owed = f.get("mortgage") or 0
    spend = f.get("annual_spending")
    ss, pen = f.get("social_security_annual") or 0, f.get("pension_annual") or 0
    if title == "Assets, debts, and what is left" and inv:
        return {"kind": "stacked", "categories": ["Assets", "Debts", "Net worth"],
                "segments": [("Investable", [inv, 0, 0]),
                             ("Home & other", [home, 0, 0]),
                             ("Owed", [0, owed, 0]),
                             ("Yours", [0, 0, inv + home - owed])],
                "note": "Your entered values."}
    if title in ("Funding $75,000 of annual expenses",
                 "Essential and discretionary spending versus guaranteed income") and spend:
        gap = max(0.0, spend - ss - pen)
        return {"kind": "stacked", "categories": ["Your spending"],
                "segments": [("Social Security", [ss]), ("Pension", [pen]),
                             ("From savings", [gap])],
                "note": "Your entered values, per year."}
    if title == "First-year withdrawals at 3, 4, and 5 percent" and inv:
        return {"kind": "bar", "unit": "$", "labels": ["3%", "4%", "5%"],
                "values": [inv * r for r in (0.03, 0.04, 0.05)],
                "note": "On your entered investable total."}
    if title == "Reserve plus invested portfolio" and inv:
        cash = min(f.get("cash") or 0, inv)
        return {"kind": "stacked", "categories": ["Your investable total"],
                "segments": [("Cash", [cash]), ("Invested", [inv - cash])],
                "note": "Your entered values."}
    if title == "Allocation drift and rebalancing" and inv:
        alloc = min(1.0, max(0.0, f.get("stock_allocation", 0.6)))
        return {"kind": "stacked", "categories": ["Your mix"],
                "segments": [("Stocks", [inv * alloc]),
                             ("Bonds & cash", [inv * (1 - alloc)])],
                "note": "Your entered allocation and total."}
    if title == "Traditional balance with and without conversions" and f.get("traditional"):
        trad = f["traditional"]
        return {"kind": "bar", "unit": "$",
                "labels": ["Traditional now", "After converting 40%"],
                "values": [trad, trad * 0.6],
                "note": "Your entered traditional balance; 40% is illustrative."}
    if title == "Future cost of today's $70,000 lifestyle" and spend:
        return {"kind": "line", "x": _years(30, 10), "x_title": "Years",
                "series": [("2% inflation", _compound(spend, 0.02, 30, 10)),
                           ("3% inflation", _compound(spend, 0.03, 30, 10)),
                           ("5% inflation", _compound(spend, 0.05, 30, 10))],
                "note": "Your entered annual spending."}
    return None


def render_diagram(st, viz, seed=None) -> bool:
    """Draw the diagram for a visualization spec. True if drawn."""
    title = (viz or {}).get("title", "")
    spec = personalized_spec(title, seed) or DIAGRAMS.get(title)
    if spec is None:
        return False
    if spec["kind"] == "boxes":
        cols = st.columns(len(spec["boxes"]))
        for col, (heading, lines) in zip(cols, spec["boxes"]):
            with col:
                st.markdown(f"**{esc(heading)}**")
                for line in lines:
                    st.markdown(f"- {esc(line)}")
    elif spec["kind"] == "table":
        st.table([dict(zip(spec["columns"], row)) for row in spec["rows"]])
    else:
        fig = build_figure(spec)
        if fig is None:
            return False
        try:
            from utils.plot_theme import trim_figure
        except ImportError:  # pragma: no cover
            from ui.utils.plot_theme import trim_figure  # type: ignore
        st.plotly_chart(trim_figure(fig), width="stretch",
                        config={"displayModeBar": False, "responsive": True})
    if spec.get("note"):
        st.caption(esc(spec["note"]))
    return True
