"""Retirement Challenge: one fictional household, real decisions, real history.

Pure simulation first, Streamlit renderer last. Market years replay RETpy's
historical real (after-inflation) stock/bond returns; the long-run comparison
uses ``retirement_sim.config.geometric_portfolio_return``. Nothing here reads
or writes the user's profile or plan -- state lives under one session key.

Simplifications (shown to the learner): one household Social Security benefit,
flat pension, simplified federal tax on traditional withdrawals/conversions,
no state tax, no RMDs, spending in today's dollars.
"""
from __future__ import annotations

from education.md import esc
from retirement_sim import config as cfg
from retirement_sim.historical_returns import HISTORICAL_RETURNS

SESSION_KEY = "education_challenge"
_BASE_CACHE = None
START_YEAR = 2000          # replay 2000..2029 (wraps to available history)
YEARS = 30
HOUSEHOLD = {
    "names": "Maya and Daniel, both 65",
    "traditional": 620_000.0, "roth": 140_000.0, "taxable": 240_000.0,
    "cash": 40_000.0, "home": 450_000.0, "mortgage": 0.0,
    "pia": 42_000.0,        # household Social Security at 67
    "pension": 12_000.0,    # no COLA -> erodes 2%/yr in real terms
}
CLAIM_FACTOR = {62: 0.70, 65: 0.867, 67: 1.0, 70: 1.24}
EVENTS = {  # year index -> (title, one-off cost, explanation)
    2: ("Roof replacement", 18_000.0,
        "Homes produce lumpy costs. Cash reserves keep a repair from "
        "forcing a sale after a market fall."),
    5: ("Market fall", 0.0,
        "Early losses plus withdrawals do lasting damage: sequence risk. "
        "Spending flexibility is the main defense."),
    11: ("Part-time work ends", 0.0,
        "Guaranteed income falls, so the portfolio must fill a bigger gap."),
    16: ("Health costs rise", 25_000.0,
        "Healthcare is a real retirement expense, not a rounding error."),
    22: ("One spouse dies", 0.0,
        "Household Social Security drops to the larger benefit and the "
        "survivor files single: income falls, tax brackets narrow."),
}
DEFAULTS = {"claim_age": 67, "spending": 84_000.0, "stock_alloc": 0.6,
            "crash_response": "trim", "roth_convert": 30_000.0,
            "withdrawal_order": "taxable_first"}


def _tax(ordinary: float) -> float:
    """Simplified 2026 MFJ federal tax after standard deduction (teaching)."""
    taxable = max(0.0, ordinary - 32_200.0)
    brackets = [(23_850.0, 0.10), (96_950.0, 0.12), (206_700.0, 0.22),
                (float("inf"), 0.24)]
    tax, prev = 0.0, 0.0
    for cap, rate in brackets:
        tax += max(0.0, min(taxable, cap) - prev) * rate
        prev = cap
        if taxable <= cap:
            break
    return tax


def _returns(stock_alloc: float) -> list[float]:
    out = []
    for i in range(YEARS):
        y = START_YEAR + i
        if y not in HISTORICAL_RETURNS:
            params = cfg.get_return_parameters("historical")
            out.append(cfg.geometric_portfolio_return(
                stock_alloc, params["stock_return"], params["bond_return"],
                params["stock_volatility"], params["bond_volatility"],
                params.get("stock_bond_correlation",
                           cfg.STOCK_BOND_CORRELATION)))
            continue
        s, b = HISTORICAL_RETURNS[y]
        out.append(stock_alloc * s + (1 - stock_alloc) * b)
    return out


def simulate(decisions: dict | None = None) -> dict:
    """Run the household 30 years. Returns yearly rows + summary + lessons."""
    d = {**DEFAULTS, **(decisions or {})}
    bal = {k: HOUSEHOLD[k] for k in ("traditional", "roth", "taxable", "cash")}
    claim = int(d["claim_age"])
    ss_full = HOUSEHOLD["pia"] * CLAIM_FACTOR[claim]
    rets = _returns(float(d["stock_alloc"]))
    rows, taxes_paid, depleted = [], 0.0, None
    for i in range(YEARS):
        age = 65 + i
        event, cost, _ = EVENTS.get(i, ("", 0.0, ""))
        ss = ss_full if age >= claim else 0.0
        if i >= 22:
            ss *= 0.68  # survivor: larger benefit only
        pension = HOUSEHOLD["pension"] * (0.98 ** i)
        part_time = 10_000.0 if i < 11 else 0.0
        spending = float(d["spending"])
        if i >= 5 and d["crash_response"] == "trim":
            spending *= 0.92
        if i >= 5 and d["crash_response"] == "spend_more":
            spending *= 1.05
        need = max(0.0, spending + cost - ss - pension - part_time)
        # Roth conversions in the low-income window before SS/RMD age.
        convert = min(float(d["roth_convert"]), bal["traditional"]) \
            if claim > age >= 65 and i < 5 else 0.0
        bal["traditional"] -= convert
        bal["roth"] += convert
        order = ("taxable", "traditional", "roth", "cash") \
            if d["withdrawal_order"] == "taxable_first" else \
            ("traditional", "taxable", "roth", "cash")
        ordinary = convert + 0.85 * ss + pension
        remaining = need
        for acct in order:
            take = min(bal[acct], remaining)
            bal[acct] -= take
            remaining -= take
            if acct == "traditional":
                ordinary += take
        tax = _tax(ordinary)
        taxes_paid += tax
        # Pay tax from taxable, then cash, then traditional.
        for acct in ("taxable", "cash", "traditional", "roth"):
            take = min(bal[acct], tax)
            bal[acct] -= take
            tax -= take
        total = sum(bal.values())
        if total <= 0 and depleted is None:
            depleted = age
        rows.append({"age": age, "balance": round(total), "spending": round(spending),
                     "social_security": round(ss), "event": event,
                     "return_pct": round(rets[i] * 100, 1)})
        growth = 1 + rets[i]
        for acct in ("traditional", "roth", "taxable"):
            bal[acct] *= growth
    params = cfg.get_return_parameters("historical")
    expected = cfg.geometric_portfolio_return(
        float(d["stock_alloc"]), params["stock_return"], params["bond_return"],
        params["stock_volatility"], params["bond_volatility"],
        params.get("stock_bond_correlation", cfg.STOCK_BOND_CORRELATION))
    ending = rows[-1]["balance"]
    lessons = [
        f"Claiming at {claim} pays ${ss_full:,.0f}/yr for life; delaying "
        "trades early portfolio withdrawals for a larger survivor benefit.",
        "The order of returns mattered more than the average: the 2000s "
        "replay starts with two bear markets.",
        f"Taxes paid over 30 years: ${taxes_paid:,.0f}. Withdrawal order "
        "and Roth conversions move income between brackets.",
    ]
    return {"rows": rows, "ending_balance": ending, "depleted_age": depleted,
            "taxes_paid": round(taxes_paid), "ss_annual": round(ss_full),
            "expected_real_return": round(expected, 4), "lessons": lessons,
            "decisions": d,
            "assumptions": "Fictional household. Market years replay 2000 onward "
                           "real returns from RETpy history; simplified federal "
                           "tax; today's dollars; not a prediction."}


def render_challenge() -> None:
    import streamlit as st

    st.subheader("Retirement Challenge")
    st.markdown(esc(
        f"{HOUSEHOLD['names']}. $1,040,000 saved ($620k traditional, $140k "
        "Roth, $240k taxable, $40k cash), home paid off, $12k pension. "
        "Make their decisions, then live through 30 years. Fictional — "
        "your plan is untouched."))
    guess = st.radio("Predict first: at $84k spending, does the money last to 95?",
                     ["Yes, comfortably", "Yes, barely", "No"],
                     key="challenge-prediction")
    claim = st.select_slider("Claim Social Security at", [62, 65, 67, 70],
                             value=67, key="challenge-claim")
    spending = st.slider("Annual spending ($)", 54_000, 120_000, 84_000,
                         step=2_000, key="challenge-spending")
    alloc = st.slider("Stocks (%)", 20, 90, 60, step=5, key="challenge-alloc")
    crash = st.radio("After the year-6 market fall",
                     ["trim", "hold", "spend_more"],
                     format_func=lambda x: {"trim": "Trim spending 8%",
                                            "hold": "Hold spending",
                                            "spend_more": "Spend 5% more"}[x],
                     key="challenge-crash")
    convert = st.slider("Roth conversion per year before claiming ($)",
                        0, 80_000, 30_000, step=5_000, key="challenge-convert")
    order = st.radio("Withdraw first from", ["taxable_first", "traditional_first"],
                     format_func=lambda x: x.replace("_", " ").title(),
                     key="challenge-order")
    result = simulate({"claim_age": claim, "spending": float(spending),
                       "stock_alloc": alloc / 100, "crash_response": crash,
                       "roth_convert": float(convert), "withdrawal_order": order})
    st.session_state[SESSION_KEY] = result["decisions"]
    # Default run never changes; compute once per process, not per rerun.
    global _BASE_CACHE
    if _BASE_CACHE is None:
        _BASE_CACHE = simulate()
    base = _BASE_CACHE
    cols = st.columns(3)
    cols[0].metric("Balance at 95", f"${result['ending_balance']:,}",
                   f"${result['ending_balance'] - base['ending_balance']:+,} vs default")
    cols[1].metric("Social Security / yr", f"${result['ss_annual']:,}")
    cols[2].metric("Taxes over 30 yrs", f"${result['taxes_paid']:,}")
    if result["depleted_age"]:
        st.warning(f"Money runs out at age {result['depleted_age']}. "
                   "Lower spending, later claiming, or both change this.")
    lasted = result["depleted_age"] is None
    st.markdown(esc(f"Your prediction: “{guess}”. Outcome: money "
                    f"{'lasted' if lasted else 'did not last'} to 95."))
    st.line_chart({r["age"]: r["balance"] for r in result["rows"]},
                  x_label="Age", y_label="Balance ($)")
    for i, (title, cost, why) in EVENTS.items():
        st.markdown(esc(f"**Age {65 + i} — {title}**"
                        + (f" (${cost:,.0f})" if cost else "") + f". {why}"))
    for lesson in result["lessons"]:
        st.markdown(esc(f"- {lesson}"))
    st.caption(esc(result["assumptions"]))
