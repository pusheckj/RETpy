"""Retirement Financial Overview + Retirement Income Planner (Learn).

Flagship analytical tools for topics 1, 2, 4, 5 and 6 of the Learn
rebuild (balance sheet, cash flow, account structure, income sources,
safe withdrawals, income over time). Pure calculations first, Streamlit
renderers last, following the labs.py pattern.

Engine reuse, no competing formulas: the deterministic path grows at
``exercises._expected_real_return`` (the engine's geometric real return
for the chosen stock mix), inflation defaults to
``retirement_sim.config.EXPECTED_INFLATION``, account grouping reuses
``exercises.categorize_accounts`` and the income gap reuses
``exercises.income_statement``. The optional Monte Carlo draws portfolio
returns from the engine's return parameters (arithmetic means,
volatilities, correlation) and reports the share of modelled paths that
last -- never a certainty.

Dollar labelling is explicit everywhere: "today's dollars" (real,
inflation-adjusted) versus "nominal dollars" (the amounts that would
appear on a future statement). The two are never mixed in one series.

Inputs are hypothetical and isolated: renderers seed from entered values
via ``profile_context.exercise_defaults`` (hide-amounts disables
seeding, so the generic example shows instead) and reseed unedited
widgets when a profile loads after Learn was opened
(``sync_seeded_widget``); visitor edits are preserved and nothing here
writes planner/profile state.
"""
from __future__ import annotations

import functools

import copy
import math
import random

from education.exercises import (
    _expected_real_return,
    categorize_accounts,
    income_statement,
)
from education.md import esc
from retirement_sim import config as cfg

SPENDING_MODES = ("inflation_adjusted", "fixed_nominal")
SPENDING_MODE_LABELS = {
    "inflation_adjusted": "Spending rises with inflation "
                          "(level in today's dollars)",
    "fixed_nominal": "Spending fixed in nominal dollars "
                     "(falls in today's dollars)",
}

# Generic illustrative household, used only when nothing was entered
# (or hide-amounts is on). Labelled as illustrative wherever shown.
GENERIC = {
    "taxable": 150_000.0, "traditional": 500_000.0, "roth": 150_000.0,
    "cash": 50_000.0, "hsa": 0.0, "home_value": 600_000.0,
    "other_assets": 0.0, "mortgage": 200_000.0, "other_debts": 0.0,
    "social_security": 36_000.0, "pension": 12_000.0,
    "other_income": 0.0, "essential_spending": 48_000.0,
    "discretionary_spending": 24_000.0,
    "portfolio": 850_000.0, "annual_spending": 72_000.0,
    "inflation": cfg.EXPECTED_INFLATION, "years": 30,
    "stock_alloc": 0.6, "pension_cola": 0.0,
}


def _non_negative(name, value):
    value = float(value)
    if value < 0:
        raise ValueError(f"{name} must be zero or more, got {value}")
    return value


def _positive(name, value):
    value = float(value)
    if value <= 0:
        raise ValueError(f"{name} must be more than zero, got {value}")
    return value


def _rate(name, value, lo=-0.5, hi=1.0):
    value = float(value)
    if not lo <= value <= hi:
        raise ValueError(f"{name} must be {lo}..{hi}, got {value}")
    return value


def _years(value, maximum=60):
    value = int(value)
    if not 1 <= value <= maximum:
        raise ValueError(f"years must be 1..{maximum}, got {value}")
    return value


# --------------------------------------------------------------------------
# Tool 1: Retirement Financial Overview
# --------------------------------------------------------------------------

def financial_overview(taxable=0.0, traditional=0.0, roth=0.0, cash=0.0,
                       hsa=0.0, home_value=0.0, other_assets=0.0,
                       mortgage=0.0, other_debts=0.0,
                       social_security=0.0, pension=0.0, other_income=0.0,
                       essential_spending=0.0, discretionary_spending=0.0):
    """Balance sheet, account structure, and cash flow in one picture.

    All amounts are today's dollars, per year unless named monthly.
    Investable assets exclude the home and other non-investment assets;
    liquid reserves are cash plus taxable brokerage (spendable without
    retirement-account tax/age rules, though selling may realise gains).
    """
    balances = {name: _non_negative(name, value) for name, value in (
        ("taxable", taxable), ("traditional", traditional),
        ("roth", roth), ("cash", cash), ("hsa", hsa),
        ("home_value", home_value), ("other_assets", other_assets),
        ("mortgage", mortgage), ("other_debts", other_debts))}
    essential = _non_negative("essential_spending", essential_spending)
    discretionary = _non_negative("discretionary_spending",
                                  discretionary_spending)
    spending = essential + discretionary

    grouped = categorize_accounts([
        {"name": "Taxable brokerage", "kind": "brokerage",
         "balance": balances["taxable"]},
        {"name": "Traditional IRA / 401(k)", "kind": "traditional_ira",
         "balance": balances["traditional"]},
        {"name": "Roth IRA / 401(k)", "kind": "roth_ira",
         "balance": balances["roth"]},
        {"name": "Cash savings", "kind": "savings",
         "balance": balances["cash"]},
        {"name": "HSA", "kind": "hsa", "balance": balances["hsa"]},
        {"name": "Home", "kind": "home", "balance": balances["home_value"]},
    ])
    investable = grouped["investable_total"]
    home_equity = balances["home_value"] - balances["mortgage"]
    total_assets = investable + balances["home_value"] \
        + balances["other_assets"]
    liabilities = balances["mortgage"] + balances["other_debts"]
    net_worth = total_assets - liabilities
    liquid = balances["cash"] + balances["taxable"]

    flow = income_statement(spending, social_security, pension,
                            other_income)
    gap = flow["income_gap"]
    account_shares = {
        name: (balances[name] / investable if investable else 0.0)
        for name in ("taxable", "traditional", "roth", "cash", "hsa")}
    result = {
        "balances": balances,
        "investable_assets": investable,
        "liquid_reserves": liquid,
        "home_equity": home_equity,
        "non_investment_assets": balances["home_value"]
        + balances["other_assets"],
        "total_assets": total_assets,
        "liabilities": liabilities,
        "net_worth": net_worth,
        "account_shares": account_shares,
        "totals_by_treatment": grouped["totals_by_treatment"],
        "essential_spending": essential,
        "discretionary_spending": discretionary,
        "annual_spending": spending,
        "monthly_spending": spending / 12.0,
        "income_sources": flow["sources"],
        "guaranteed_income": flow["guaranteed_income"],
        "monthly_income": flow["guaranteed_income"] / 12.0,
        "income_gap": gap,
        "monthly_gap": flow["monthly_gap"],
        "surplus": flow["surplus"],
        "share_of_spending": flow["share_of_spending"],
        # How much of the lifestyle depends on the portfolio.
        "portfolio_dependence": gap / spending if spending else 0.0,
        "initial_withdrawal_rate": gap / investable if investable else None,
        "cash_months_of_spending": (
            balances["cash"] / (spending / 12.0) if spending else None),
        "cash_months_of_essential": (
            balances["cash"] / (essential / 12.0) if essential else None),
        "assumptions": (
            "Today's dollars, before tax. Social Security and pension "
            "are the annual amounts entered, assumed already in payment; "
            "claiming age, taxes, required minimum distributions and "
            "Medicare premiums are covered in their own topics and in "
            "the planner. Home equity is not counted as spendable "
            "without selling or borrowing. " + grouped["assumptions"]),
    }
    result["interpretation"] = _overview_interpretation(result)
    return result


def _overview_interpretation(r):
    lines = []
    if r["annual_spending"]:
        lines.append(
            f"Recurring income covers "
            f"{1 - r['portfolio_dependence']:.0%} of spending; the "
            f"portfolio must supply the other "
            f"{r['portfolio_dependence']:.0%} "
            f"(${r['income_gap']:,.0f} a year, today's dollars).")
    if r["initial_withdrawal_rate"] is not None and r["income_gap"]:
        lines.append(
            f"That is an initial withdrawal rate of "
            f"{r['initial_withdrawal_rate']:.1%} of investable assets. "
            "Whether that is sustainable depends on returns, inflation "
            "and how long it must last -- the Income Planner and "
            "Portfolio Stress Tester explore that; no single rate is "
            "safe in all futures.")
    if r["surplus"]:
        lines.append(
            f"Recurring income exceeds spending by "
            f"${r['surplus']:,.0f} a year before tax, so no portfolio "
            "withdrawal is required at this spending level.")
    if r["cash_months_of_essential"] is not None:
        lines.append(
            f"Cash alone covers about "
            f"{r['cash_months_of_essential']:.0f} months of essential "
            "spending without selling investments.")
    if r["home_equity"] and r["net_worth"]:
        lines.append(
            f"Home equity is {r['home_equity'] / r['net_worth']:.0%} of "
            "net worth; it supports housing security but does not fund "
            "monthly spending unless sold or borrowed against.")
    return lines


# --------------------------------------------------------------------------
# Tool 2: Retirement Income Planner
# --------------------------------------------------------------------------

def _project(portfolio, spending0, social_security, pension, other_income,
             inflation, years, real_return, spending_mode,
             ss_cola, pension_cola, other_cola):
    """Deterministic year-by-year projection.

    Withdrawal at the start of each year, remainder grows at the real
    return (same timing as exercises.withdrawal_path). Income and
    spending are tracked in nominal dollars from their COLA/mode rules
    and converted to today's dollars with the inflation assumption, so
    the two views always reconcile: nominal = real x (1+inflation)^year.
    """
    balance = portfolio  # today's dollars
    rows = []
    depleted_year = None
    for year in range(1, years + 1):
        deflator = (1 + inflation) ** year
        if spending_mode == "inflation_adjusted":
            spending_nominal = spending0 * deflator
        else:  # fixed_nominal
            spending_nominal = spending0
        ss_nominal = social_security * (1 + ss_cola) ** year
        pension_nominal = pension * (1 + pension_cola) ** year
        other_nominal = other_income * (1 + other_cola) ** year
        guaranteed_nominal = ss_nominal + pension_nominal + other_nominal
        required_nominal = max(0.0, spending_nominal - guaranteed_nominal)
        # Work in today's dollars for the balance path.
        spending_real = spending_nominal / deflator
        guaranteed_real = guaranteed_nominal / deflator
        required_real = required_nominal / deflator
        balance_start = balance
        actual_real = min(required_real, balance_start)
        shortfall_real = required_real - actual_real
        if shortfall_real > 0 and depleted_year is None:
            depleted_year = year
        balance = max(0.0, (balance_start - actual_real)
                      * (1 + real_return))
        rows.append({
            "year": year,
            "spending_real": spending_real,
            "spending_nominal": spending_nominal,
            "social_security_real": ss_nominal / deflator,
            "pension_real": pension_nominal / deflator,
            "other_income_real": other_nominal / deflator,
            "guaranteed_real": guaranteed_real,
            "withdrawal_required_real": required_real,
            "withdrawal_actual_real": actual_real,
            "withdrawal_nominal": actual_real * deflator,
            "shortfall_real": shortfall_real,
            "balance_start_real": balance_start,
            "balance_end_real": balance,
            "balance_end_nominal": balance * deflator,
            "withdrawal_rate": (required_real / balance_start
                                if balance_start else None),
            "guaranteed_share": (guaranteed_real / spending_real
                                 if spending_real else 0.0),
            "funded_share": (
                min(spending_real, guaranteed_real + actual_real)
                / spending_real if spending_real else 1.0),
        })
    return rows, depleted_year


@functools.lru_cache(maxsize=64)
def _monte_carlo_cached(portfolio, required_real, stock_alloc, simulations,
                        seed, scenario):
    return _monte_carlo(portfolio, list(required_real), stock_alloc,
                        simulations, seed, scenario)


def _monte_carlo(portfolio, required_real, stock_alloc, simulations,
                 seed, scenario):
    """Share of modelled paths that fund every required withdrawal.

    Portfolio returns are drawn normal with the engine's arithmetic
    mean/variance for the mix (same variance blend as
    cfg.geometric_portfolio_return, so the median path matches the
    deterministic geometric return). Seeded, so results reproduce.
    """
    params = cfg.get_return_parameters(scenario)
    w = stock_alloc
    fee = cfg.INVESTMENT_FEE_RATE
    mean = w * (params["stock_return"] - fee) \
        + (1 - w) * (params["bond_return"] - fee)
    var = (w ** 2 * params["stock_volatility"] ** 2
           + (1 - w) ** 2 * params["bond_volatility"] ** 2
           + 2 * w * (1 - w)
           * params.get("stock_bond_correlation",
                        cfg.STOCK_BOND_CORRELATION)
           * params["stock_volatility"] * params["bond_volatility"])
    sd = math.sqrt(max(var, 0.0))
    rng = random.Random(seed)
    endings, lasted = [], 0
    for _ in range(simulations):
        balance, ok = portfolio, True
        for required in required_real:
            if balance < required:
                ok = False
                balance = 0.0
                break
            balance = (balance - required) \
                * (1 + max(-0.95, rng.gauss(mean, sd)))
        lasted += ok
        endings.append(balance)
    endings.sort()

    def pct(p):
        return endings[min(simulations - 1, int(p * simulations))]

    return {
        "simulations": simulations,
        "seed": seed,
        "share_lasted": lasted / simulations,
        "ending_real_p10": pct(0.10),
        "ending_real_median": pct(0.50),
        "ending_real_p90": pct(0.90),
        "assumptions": (
            f"{simulations:,} modelled paths, returns drawn from the "
            f"engine's historical parameters for a {stock_alloc:.0%} "
            "stock mix (normal distribution, independent years, real "
            "returns, before tax and fees beyond the engine fee rate). "
            "The share that lasted is a property of those assumptions, "
            "not a guarantee or a personal probability of success."),
    }


def income_planner(portfolio=850_000.0, annual_spending=72_000.0,
                   social_security=36_000.0, pension=12_000.0,
                   other_income=0.0, inflation=cfg.EXPECTED_INFLATION,
                   years=30, stock_alloc=0.6,
                   spending_mode="inflation_adjusted",
                   ss_cola=None, pension_cola=0.0, other_cola=0.0,
                   real_return_override=None, scenario=None,
                   simulations=0, seed=20261226):
    """Income by source, required withdrawals, and balance over time.

    ``annual_spending`` and income amounts are today's dollars in year
    zero terms; year-1 nominal amounts grow by one year of COLA/mode.
    Social Security COLA defaults to the inflation assumption (level in
    today's dollars); pension/other COLA default to 0 (fixed nominal,
    shrinking in today's dollars) unless entered.
    """
    portfolio = _positive("portfolio", portfolio)
    spending = _non_negative("annual_spending", annual_spending)
    ss = _non_negative("social_security", social_security)
    pension = _non_negative("pension", pension)
    other = _non_negative("other_income", other_income)
    inflation = _rate("inflation", inflation, lo=-0.1, hi=0.5)
    years = _years(years)
    alloc = _rate("stock_alloc", stock_alloc, lo=0.0, hi=1.0)
    if spending_mode not in SPENDING_MODES:
        raise ValueError(f"spending_mode must be one of {SPENDING_MODES}")
    ss_cola = inflation if ss_cola is None else _rate("ss_cola", ss_cola)
    pension_cola = _rate("pension_cola", pension_cola)
    other_cola = _rate("other_cola", other_cola)
    real_return = (_rate("real_return_override", real_return_override)
                   if real_return_override is not None
                   else _expected_real_return(alloc, scenario))

    def run(spending_=spending, return_=real_return, inflation_=inflation):
        return _project(portfolio, spending_, ss, pension, other,
                        inflation_, years, return_, spending_mode,
                        ss_cola, pension_cola, other_cola)

    rows, depleted = run()
    first = rows[0]
    sensitivity = {}
    for name, kwargs in (
            ("Spending 10% lower", {"spending_": spending * 0.9}),
            ("Spending 10% higher", {"spending_": spending * 1.1}),
            ("Real return 2 points lower",
             {"return_": max(-0.5, real_return - 0.02)}),
            ("Real return 2 points higher", {"return_": real_return + 0.02}),
            ("Inflation 2 points higher",
             {"inflation_": min(0.5, inflation + 0.02)})):
        s_rows, s_depleted = run(**kwargs)
        sensitivity[name] = {
            "ending_balance_real": s_rows[-1]["balance_end_real"],
            "depleted_year": s_depleted,
            "total_withdrawn_real": sum(
                r["withdrawal_actual_real"] for r in s_rows),
            "funded_share_final_year": s_rows[-1]["funded_share"],
        }

    result = {
        "portfolio": portfolio,
        "annual_spending": spending,
        "inflation": inflation,
        "years": years,
        "stock_alloc": alloc,
        "spending_mode": spending_mode,
        "expected_real_return": real_return,
        "rows": rows,
        "first_year_withdrawal_real": first["withdrawal_required_real"],
        "initial_withdrawal_rate": first["withdrawal_required_real"]
        / portfolio,
        "guaranteed_share_first_year": first["guaranteed_share"],
        "portfolio_dependence_first_year": (
            first["withdrawal_required_real"] / first["spending_real"]
            if first["spending_real"] else 0.0),
        "ending_balance_real": rows[-1]["balance_end_real"],
        "ending_balance_nominal": rows[-1]["balance_end_nominal"],
        "total_withdrawn_real": sum(r["withdrawal_actual_real"]
                                    for r in rows),
        "depleted_year": depleted,
        "sensitivity": sensitivity,
        "assumptions": (
            "Deterministic path in today's dollars unless a series says "
            f"nominal: balance grows at the engine's expected real "
            f"return for a {alloc:.0%} stock mix ({real_return:.1%} a "
            f"year) after each year's withdrawal; inflation "
            f"{inflation:.1%}; Social Security COLA {ss_cola:.1%}, "
            f"pension COLA {pension_cola:.1%}, other income COLA "
            f"{other_cola:.1%}. Before tax; no required minimum "
            "distributions, claiming-age changes, tax-bracket or "
            "Medicare-premium effects, and income is assumed already in "
            "payment from year 1 -- the planner models those. A smooth "
            "expected-return path is not a forecast: real returns vary "
            "and their order matters (Portfolio Stress Tester)."),
    }
    simulations = int(simulations)
    if simulations:
        if not 100 <= simulations <= 20_000:
            raise ValueError("simulations must be 100..20000")
        result["monte_carlo"] = dict(_monte_carlo_cached(
            portfolio,
            tuple(r["withdrawal_required_real"] for r in rows),
            alloc, simulations, seed, scenario))
    result["interpretation"] = _planner_interpretation(result)
    return result


def _planner_interpretation(r):
    lines = [
        f"Year 1 needs ${r['first_year_withdrawal_real']:,.0f} from the "
        f"portfolio (today's dollars), an initial withdrawal rate of "
        f"{r['initial_withdrawal_rate']:.1%}; recurring income covers "
        f"{r['guaranteed_share_first_year']:.0%} of spending.",
    ]
    if r["depleted_year"]:
        lines.append(
            f"On this smooth path the portfolio cannot cover the full "
            f"withdrawal from year {r['depleted_year']} of "
            f"{r['years']}; spending, income or the horizon would have "
            "to change. The sensitivity table shows how much each "
            "lever matters here.")
    else:
        lines.append(
            f"On this smooth path the portfolio lasts the full "
            f"{r['years']} years and ends at "
            f"${r['ending_balance_real']:,.0f} in today's dollars "
            f"(${r['ending_balance_nominal']:,.0f} nominal). That is "
            "one assumed path, not a promise -- check the sensitivity "
            "rows and the modelled-path share before drawing comfort.")
    mc = r.get("monte_carlo")
    if mc:
        lines.append(
            f"Across {mc['simulations']:,} modelled return paths, "
            f"{mc['share_lasted']:.0%} funded every withdrawal for "
            f"{r['years']} years; the median ending balance was "
            f"${mc['ending_real_median']:,.0f} in today's dollars. "
            "Change the spending or allocation and watch both numbers "
            "move -- that trade-off is the decision.")
    return lines


# --------------------------------------------------------------------------
# Seeding from entered values
# --------------------------------------------------------------------------

def tool_defaults(defaults):
    """Input defaults for both tools from exercise_defaults output.

    Returns (values, entered_keys): values fall back to the generic
    illustrative household; entered_keys names which values came from
    the visitor's entered data, for the source caption. Never mutates
    ``defaults``.
    """
    defaults = copy.deepcopy(defaults or {})
    facts = defaults.get("_facts") or {}
    values = dict(GENERIC)
    entered = set()

    def take(key, *sources):
        for source in sources:
            if source is not None:
                values[key] = float(source)
                entered.add(key)
                return

    take("taxable", facts.get("brokerage"))
    take("traditional", facts.get("traditional"))
    take("roth", facts.get("roth"))
    take("cash", facts.get("cash"))
    take("hsa", facts.get("hsa"))
    take("home_value", facts.get("home_value"))
    take("mortgage", facts.get("mortgage"))
    take("social_security", facts.get("social_security_annual"))
    take("pension", facts.get("pension_annual"))
    take("other_income", facts.get("other_income_annual"))
    take("portfolio", facts.get("investable"),
         defaults.get("starting_balance"))
    take("annual_spending", facts.get("annual_spending"))
    take("inflation", facts.get("inflation"))
    take("stock_alloc", facts.get("stock_allocation"))
    take("pension_cola", facts.get("pension_cola_pct"))
    if facts.get("planning_horizon_years"):
        values["years"] = int(facts["planning_horizon_years"])
        entered.add("years")
    discretionary = facts.get("discretionary_annual")
    if discretionary is not None and "annual_spending" in entered:
        values["discretionary_spending"] = min(
            float(discretionary), values["annual_spending"])
        values["essential_spending"] = max(
            0.0, values["annual_spending"]
            - values["discretionary_spending"])
        entered.update(("essential_spending", "discretionary_spending"))
    elif "annual_spending" in entered:
        # No entered split: keep the generic 2:1 shape, labelled derived.
        values["essential_spending"] = values["annual_spending"] * 2 / 3
        values["discretionary_spending"] = values["annual_spending"] / 3
    if "portfolio" not in entered and any(
            k in entered for k in
            ("taxable", "traditional", "roth", "cash", "hsa")):
        values["portfolio"] = sum(values[k] for k in
                                  ("taxable", "traditional", "roth",
                                   "cash", "hsa"))
        entered.add("portfolio")
    return values, entered


# --------------------------------------------------------------------------
# Streamlit renderers (lazy import; pure functions above stay testable)
# --------------------------------------------------------------------------

def _money(value):
    return f"${value:,.0f}"


def _clamp(value, lo, hi, fallback):
    try:
        return min(hi, max(lo, float(value)))
    except (TypeError, ValueError):
        return float(fallback)


def _seeded(st, tool, name, default):
    """Keyed widget reseeded when the profile arrives later; visitor
    edits preserved (profile_context.sync_seeded_widget)."""
    key = f"income-{tool}-{name}"
    try:
        from education.profile_context import sync_seeded_widget
        return key, sync_seeded_widget(st.session_state, key, default)
    except Exception:
        return key, default


def _number(st, tool, name, label, default, lo, hi, step=1_000.0):
    key, _value = _seeded(st, tool, name, _clamp(default, lo, hi, default))
    # sync_seeded_widget already set session_state[key]; passing
    # value= too makes Streamlit show a warning box in the tool.
    return st.number_input(label, float(lo), float(hi),
                           step=float(step), key=key)


def _source_caption(st, entered):
    if entered:
        st.caption("Starting values are your entered values where "
                   "available (illustrative defaults fill gaps). "
                   "Changing them here does not change your plan.")
    else:
        st.caption("Illustrative example values -- enter or load your "
                   "plan and this tool starts from your numbers. "
                   "Changing them here does not change your plan.")


def render_financial_overview(defaults=None):
    """Balance sheet + account structure + cash flow (topics 1-3)."""
    import streamlit as st

    values, entered = tool_defaults(defaults)
    st.subheader("Retirement Financial Overview")
    st.write(esc("How your household currently funds its lifestyle: "
                 "what you own, how it is taxed, and how much of "
                 "spending recurring income already covers."))
    _source_caption(st, entered)
    controls, results = st.columns([1, 2])
    with controls:
        st.markdown("**Accounts (today's dollars)**")
        taxable = _number(st, "overview", "taxable", "Taxable brokerage",
                          values["taxable"], 0, 50_000_000, 10_000)
        traditional = _number(st, "overview", "traditional",
                              "Traditional IRA / 401(k)",
                              values["traditional"], 0, 50_000_000, 10_000)
        roth = _number(st, "overview", "roth", "Roth IRA / 401(k)",
                       values["roth"], 0, 50_000_000, 10_000)
        cash = _number(st, "overview", "cash", "Cash savings",
                       values["cash"], 0, 50_000_000, 5_000)
        hsa = _number(st, "overview", "hsa", "HSA", values["hsa"],
                      0, 50_000_000, 5_000)
        home = _number(st, "overview", "home_value", "Home value",
                       values["home_value"], 0, 50_000_000, 10_000)
        other_assets = _number(st, "overview", "other_assets",
                               "Other non-investment assets",
                               values["other_assets"], 0, 50_000_000,
                               10_000)
        mortgage = _number(st, "overview", "mortgage", "Mortgage balance",
                           values["mortgage"], 0, 50_000_000, 10_000)
        other_debts = _number(st, "overview", "other_debts",
                              "Other debts", values["other_debts"],
                              0, 50_000_000, 5_000)
        st.markdown("**Annual income and spending (today's dollars)**")
        ss = _number(st, "overview", "social_security",
                     "Social Security per year", values["social_security"],
                     0, 500_000)
        pension = _number(st, "overview", "pension", "Pension per year",
                          values["pension"], 0, 500_000)
        other_income = _number(st, "overview", "other_income",
                               "Annuity / rental / other income per year",
                               values["other_income"], 0, 500_000)
        essential = _number(st, "overview", "essential_spending",
                            "Essential spending per year",
                            values["essential_spending"], 0, 1_000_000)
        discretionary = _number(
            st, "overview", "discretionary_spending",
            "Discretionary spending per year",
            values["discretionary_spending"], 0, 1_000_000)
    r = financial_overview(
        taxable, traditional, roth, cash, hsa, home, other_assets,
        mortgage, other_debts, ss, pension, other_income,
        essential, discretionary)
    with results:
        cols = st.columns(3)
        cols[0].metric("Investable assets", _money(r["investable_assets"]))
        cols[1].metric("Net worth", _money(r["net_worth"]))
        cols[2].metric("From portfolio / year",
                       _money(r["income_gap"]))
        cols = st.columns(3)
        cols[0].metric("Recurring income/yr",
                       _money(r["guaranteed_income"]))
        cols[1].metric("Spending / year", _money(r["annual_spending"]))
        cols[2].metric(
            "Withdrawal rate",
            f"{r['initial_withdrawal_rate']:.1%}"
            if r["initial_withdrawal_rate"] is not None else "—")
        st.markdown("**Account structure (today's dollars)**")
        st.bar_chart({"Balance": {
            "Taxable": taxable, "Traditional": traditional,
            "Roth": roth, "Cash": cash, "HSA": hsa}})
        st.table([
            {"Item": "Home equity", "Amount": _money(r["home_equity"])},
            {"Item": "Liquid reserves (cash + taxable)",
             "Amount": _money(r["liquid_reserves"])},
            {"Item": "Liabilities", "Amount": _money(r["liabilities"])},
            {"Item": "Monthly income", "Amount": _money(r["monthly_income"])},
            {"Item": "Monthly spending",
             "Amount": _money(r["monthly_spending"])},
            {"Item": "Monthly portfolio withdrawal",
             "Amount": _money(r["monthly_gap"])},
            {"Item": "Cash months of essential spending",
             "Amount": (f"{r['cash_months_of_essential']:.0f}"
                        if r["cash_months_of_essential"] is not None
                        else "—")},
        ])
        st.markdown("**What this means**")
        for line in r["interpretation"]:
            st.write(esc(line))
        st.caption(esc(r["assumptions"]))


def render_income_planner(defaults=None):
    """Income sources, withdrawals, balance path (topics 4-6)."""
    import streamlit as st

    values, entered = tool_defaults(defaults)
    st.subheader("Retirement Income Planner")
    st.write(esc("How much of your lifestyle depends on the portfolio, "
                 "and what happens to the balance over time under "
                 "different assumptions."))
    _source_caption(st, entered)
    controls, results = st.columns([1, 2])
    with controls:
        portfolio = _number(st, "planner", "portfolio", "Portfolio value",
                            values["portfolio"], 1_000, 50_000_000, 10_000)
        spending = _number(st, "planner", "annual_spending",
                           "Annual spending (today's dollars)",
                           values["annual_spending"], 0, 1_000_000)
        ss = _number(st, "planner", "social_security",
                     "Social Security per year", values["social_security"],
                     0, 500_000)
        pension = _number(st, "planner", "pension", "Pension per year",
                          values["pension"], 0, 500_000)
        other_income = _number(st, "planner", "other_income",
                               "Other recurring income per year",
                               values["other_income"], 0, 500_000)
        inflation = _number(st, "planner", "inflation",
                            "Expected inflation (%)",
                            values["inflation"] * 100, 0, 15, 0.25) / 100
        years = int(_number(st, "planner", "years",
                            "Retirement duration (years)", values["years"],
                            1, 50, 1))
        alloc = _number(st, "planner", "stock_alloc", "Share in stocks (%)",
                        values["stock_alloc"] * 100, 0, 100, 5) / 100
        pension_cola = _number(st, "planner", "pension_cola",
                               "Pension COLA (%)",
                               values["pension_cola"] * 100, 0, 10,
                               0.25) / 100
        mode_label = st.radio(
            "Spending pattern",
            [SPENDING_MODE_LABELS[m] for m in SPENDING_MODES],
            key="income-planner-spending-mode")
        mode = SPENDING_MODES[
            [SPENDING_MODE_LABELS[m] for m in SPENDING_MODES].index(mode_label)]
        simulations = int(_number(
            st, "planner", "simulations", "Modelled return paths",
            1000, 100, 5000, 100))
    r = income_planner(
        portfolio, spending, ss, pension, other_income,
        inflation=inflation, years=years, stock_alloc=alloc,
        spending_mode=mode, pension_cola=pension_cola,
        simulations=simulations)
    with results:
        cols = st.columns(3)
        cols[0].metric("Year-1 withdrawal",
                       _money(r["first_year_withdrawal_real"]))
        cols[1].metric("Withdrawal rate",
                       f"{r['initial_withdrawal_rate']:.1%}")
        cols[2].metric(
            "Paths that lasted",
            f"{r['monte_carlo']['share_lasted']:.0%} of "
            f"{r['monte_carlo']['simulations']:,}")
        st.markdown("**Portfolio balance by year**")
        st.line_chart({
            "Balance (today's dollars)":
                [row["balance_end_real"] for row in r["rows"]],
            "Balance (nominal dollars)":
                [row["balance_end_nominal"] for row in r["rows"]],
        })
        st.markdown("**Income by source (today's dollars per year)**")
        st.bar_chart({
            "Social Security": [row["social_security_real"]
                                for row in r["rows"]],
            "Pension": [row["pension_real"] for row in r["rows"]],
            "Other income": [row["other_income_real"] for row in r["rows"]],
            "Portfolio withdrawal": [row["withdrawal_actual_real"]
                                     for row in r["rows"]],
        })
        st.markdown("**What this means**")
        for line in r["interpretation"]:
            st.write(esc(line))
        st.markdown("**Coverage under different assumptions "
                    "(today's dollars)**")
        st.table([{
            "Assumption": name,
            "Ending balance": _money(v["ending_balance_real"]),
            "Total withdrawn": _money(v["total_withdrawn_real"]),
            "Runs short": (f"year {v['depleted_year']}"
                           if v["depleted_year"] else "no"),
        } for name, v in r["sensitivity"].items()])
        st.markdown("**Year by year (every 5 years)**")
        shown = [row for row in r["rows"]
                 if row["year"] == 1 or row["year"] % 5 == 0
                 or row["year"] == r["years"]]
        st.table([{
            "Year": row["year"],
            "Spending (today's $)": _money(row["spending_real"]),
            "Spending (nominal $)": _money(row["spending_nominal"]),
            "Recurring income (today's $)":
                _money(row["guaranteed_real"]),
            "Withdrawal (today's $)":
                _money(row["withdrawal_actual_real"]),
            "Balance (today's $)": _money(row["balance_end_real"]),
            "Balance (nominal $)": _money(row["balance_end_nominal"]),
        } for row in shown])
        st.caption(esc(r["assumptions"] + " "
                       + r["monte_carlo"]["assumptions"]))


def render_income_tools(defaults=None):
    """Both tools behind one picker (dashboard section)."""
    import streamlit as st

    chosen = st.radio(
        "Income tool",
        ["Retirement Financial Overview", "Retirement Income Planner"],
        key="education-income-tool")
    if chosen.startswith("Retirement Financial"):
        render_financial_overview(defaults=defaults)
    else:
        render_income_planner(defaults=defaults)
