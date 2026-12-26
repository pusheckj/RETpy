"""Interactive exercises for Retirement Education Mode.

Pure calculation functions first, Streamlit renderers last. Calculations
reuse the existing RETpy engines (``retirement_sim.config`` return
parameters / geometric return, ``retirement_sim.historical_returns`` real
return history) instead of duplicating financial math. Every exercise works
on hypothetical inputs supplied by the caller; nothing here reads or writes
the user's profile or planner state (see ``sandbox.py`` for isolation).

All dollar figures are in today's (real) dollars unless a function says
otherwise. Simplified teaching calculations are labelled as such in the
returned ``assumptions`` text so lessons can show them verbatim.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from retirement_sim import config as cfg
from retirement_sim.historical_returns import HISTORICAL_RETURNS

from education.md import esc


# --------------------------------------------------------------------------
# Exercise registry (framework)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class ExerciseSpec:
    """One interactive exercise a lesson can embed by id."""

    id: str
    title: str
    module: str            # curriculum module id, e.g. "withdrawing-money"
    prompt: str            # plain-English task for the learner
    inputs: tuple          # input field names the renderer/sandbox seeds
    takeaway: str          # what the learner should be able to evaluate after


EXERCISES = {spec.id: spec for spec in (
    ExerciseSpec(
        "categorize-accounts", "Where is your money held?",
        "understanding-your-money",
        "Sort each account by how it is taxed and how easily you can spend it.",
        ("accounts",),
        "Tell taxable, tax-deferred, and tax-free money apart."),
    ExerciseSpec(
        "income-statement", "Build your retirement income statement",
        "retirement-income",
        "Enter annual spending and each income source; see the gap your "
        "savings must fill.",
        ("annual_expenses", "social_security", "pension", "other_income"),
        "Work out how much must come from savings each year."),
    ExerciseSpec(
        "allocation", "Build a portfolio, then live through history",
        "understanding-investments",
        "Choose a stock/bond mix and replay real market history year by year.",
        ("stock_alloc", "start_year", "years", "starting_balance",
         "annual_withdrawal"),
        "See how allocation changes both growth and bad-year losses."),
    ExerciseSpec(
        "inflation", "What will your spending cost later?",
        "inflation",
        "Compare today's spending with its cost in 10, 20, and 30 years at "
        "different inflation rates.",
        ("annual_spending", "inflation_rates"),
        "Explain why a fixed income loses purchasing power."),
    ExerciseSpec(
        "withdrawal-rate", "How much can you take out each year?",
        "withdrawing-money",
        "Compare 3%, 4%, and 5% starting withdrawal rates over 30 years.",
        ("starting_balance", "rates", "years", "stock_alloc"),
        "Judge whether a spending level is conservative or aggressive."),
    ExerciseSpec(
        "sequence-risk", "Why the order of returns matters",
        "withdrawing-money",
        "Same average return, different order: a crash early versus late.",
        ("starting_balance", "annual_withdrawal", "returns"),
        "Explain why early losses hurt more than late ones."),
)}


def get_exercise(exercise_id: str) -> ExerciseSpec:
    try:
        return EXERCISES[exercise_id]
    except KeyError:
        raise ValueError(
            f"unknown exercise {exercise_id!r}; "
            f"expected one of {sorted(EXERCISES)}") from None


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------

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


def _years(value, maximum=60):
    value = int(value)
    if not 1 <= value <= maximum:
        raise ValueError(f"years must be 1..{maximum}, got {value}")
    return value


# --------------------------------------------------------------------------
# Module 1: account categorization
# --------------------------------------------------------------------------

# Tax treatment and spendability of common account kinds. Educational
# simplification: penalties/age rules are summarized, not exhaustive.
ACCOUNT_KINDS = {
    "checking": ("taxable", "spendable now"),
    "savings": ("taxable", "spendable now"),
    "brokerage": ("taxable", "spendable now"),
    "traditional_ira": ("tax-deferred", "taxed when withdrawn"),
    "401k": ("tax-deferred", "taxed when withdrawn"),
    "roth_ira": ("tax-free", "qualified withdrawals tax-free"),
    "roth_401k": ("tax-free", "qualified withdrawals tax-free"),
    "hsa": ("tax-free for medical", "tax-free for medical costs"),
    "home": ("illiquid", "not spendable without selling/borrowing"),
    "pension": ("guaranteed income", "monthly income, not a balance"),
    "social_security": ("guaranteed income", "monthly income, not a balance"),
}


def categorize_accounts(accounts):
    """Group hypothetical accounts by tax treatment.

    ``accounts``: iterable of {"name", "kind", "balance"} dicts. Returns
    totals per tax treatment, the investable total (everything except home
    equity and income streams), and per-account labels for display.
    """
    rows, totals = [], {}
    investable = 0.0
    for account in accounts:
        kind = str(account["kind"]).lower().replace(" ", "_").replace("-", "_")
        if kind not in ACCOUNT_KINDS:
            raise ValueError(
                f"unknown account kind {account['kind']!r}; "
                f"expected one of {sorted(ACCOUNT_KINDS)}")
        balance = _non_negative("balance", account["balance"])
        treatment, spendability = ACCOUNT_KINDS[kind]
        rows.append({"name": account.get("name", kind), "kind": kind,
                     "balance": balance, "tax_treatment": treatment,
                     "spendability": spendability})
        totals[treatment] = totals.get(treatment, 0.0) + balance
        if treatment not in ("illiquid", "guaranteed income"):
            investable += balance
    return {"rows": rows, "totals_by_treatment": totals,
            "investable_total": investable,
            "assumptions": "Simplified labels; age/penalty rules and state "
                           "taxes are covered in the taxes module."}


# --------------------------------------------------------------------------
# Module 2: retirement income statement / income gap
# --------------------------------------------------------------------------

def income_statement(annual_expenses, social_security=0.0, pension=0.0,
                     other_income=0.0):
    """Where retirement income comes from, and the gap savings must fill."""
    expenses = _non_negative("annual_expenses", annual_expenses)
    sources = {
        "social_security": _non_negative("social_security", social_security),
        "pension": _non_negative("pension", pension),
        "other_income": _non_negative("other_income", other_income),
    }
    guaranteed = sum(sources.values())
    gap = max(0.0, expenses - guaranteed)
    surplus = max(0.0, guaranteed - expenses)
    shares = {k: (v / expenses if expenses else 0.0)
              for k, v in sources.items()}
    shares["savings_withdrawals"] = gap / expenses if expenses else 0.0
    return {"annual_expenses": expenses, "sources": sources,
            "guaranteed_income": guaranteed, "income_gap": gap,
            "monthly_gap": gap / 12.0, "surplus": surplus,
            "share_of_spending": shares,
            "assumptions": "Gross amounts before tax; taxes and required "
                           "minimum distributions are covered later."}


# --------------------------------------------------------------------------
# Module 4: inflation and purchasing power
# --------------------------------------------------------------------------

def inflation_purchasing_power(annual_spending, horizons=(10, 20, 30),
                               inflation_rates=(0.02, 0.03, 0.05)):
    """Nominal cost of today's spending later, per inflation rate.

    Also reports what a fixed $1 of income buys then (real value), which is
    the mirror image learners usually find clearer.
    """
    spending = _non_negative("annual_spending", annual_spending)
    table = {}
    for rate in inflation_rates:
        rate = float(rate)
        if rate <= -1:
            raise ValueError(f"inflation rate must exceed -100%, got {rate}")
        table[rate] = {
            int(h): {
                "nominal_cost": spending * (1 + rate) ** int(h),
                "real_value_of_fixed_dollar": 1.0 / (1 + rate) ** int(h),
            } for h in horizons}
    return {"annual_spending": spending, "by_rate": table,
            "assumptions": "Constant inflation each year; real spending "
                           "held level. Healthcare often inflates faster."}


# --------------------------------------------------------------------------
# Module 5: withdrawal rate
# --------------------------------------------------------------------------

def withdrawal_rate(starting_balance, annual_withdrawal):
    """Initial withdrawal rate: first-year withdrawal / starting balance."""
    balance = _positive("starting_balance", starting_balance)
    withdrawal = _non_negative("annual_withdrawal", annual_withdrawal)
    return withdrawal / balance


def _expected_real_return(stock_alloc, scenario=None):
    params = cfg.get_return_parameters(scenario)
    return cfg.geometric_portfolio_return(
        stock_alloc, params["stock_return"], params["bond_return"],
        params["stock_volatility"], params["bond_volatility"],
        params.get("stock_bond_correlation", cfg.STOCK_BOND_CORRELATION),
        fee=cfg.INVESTMENT_FEE_RATE)


def withdrawal_path(starting_balance, annual_withdrawal, years=30,
                    stock_alloc=0.6, scenario=None, returns=None):
    """Year-by-year real balance with a level (inflation-adjusted) withdrawal.

    Uses the engine's expected geometric real return unless an explicit
    ``returns`` sequence is supplied (sequence-risk exercise). Withdrawal
    happens at the start of each year, then the remainder grows. A balance
    that cannot cover a full withdrawal is recorded as depleted that year.
    """
    balance = _positive("starting_balance", starting_balance)
    withdrawal = _non_negative("annual_withdrawal", annual_withdrawal)
    years = _years(years)
    if returns is None:
        returns = [_expected_real_return(stock_alloc, scenario)] * years
    returns = list(returns)
    if len(returns) < years:
        raise ValueError("returns sequence shorter than years")
    path, depleted_year = [balance], None
    for year in range(1, years + 1):
        if balance < withdrawal:
            depleted_year = year
            path.extend([0.0] * (years - year + 1))
            break
        balance = (balance - withdrawal) * (1 + float(returns[year - 1]))
        path.append(max(0.0, balance))
    return {"balances": path, "depleted_year": depleted_year,
            "ending_balance": path[-1],
            "total_withdrawn": withdrawal * (
                years if depleted_year is None else depleted_year - 1)}


def compare_withdrawal_rates(starting_balance, rates=(0.03, 0.04, 0.05),
                             years=30, stock_alloc=0.6, scenario=None):
    """Same portfolio, several starting rates, deterministic expected path.

    Teaching point included in ``assumptions``: this is one smooth path,
    not a success probability; the simulations module covers the spread.
    """
    balance = _positive("starting_balance", starting_balance)
    results = {}
    for rate in rates:
        rate = _non_negative("rate", rate)
        results[rate] = {
            "annual_withdrawal": balance * rate,
            **withdrawal_path(balance, balance * rate, years=years,
                              stock_alloc=stock_alloc, scenario=scenario)}
    return {"starting_balance": balance, "years": _years(years),
            "expected_real_return": _expected_real_return(stock_alloc,
                                                          scenario),
            "by_rate": results,
            "assumptions": "One smooth expected-return path in today's "
                           "dollars, before tax. Real markets vary year "
                           "to year, which the simulations module covers."}


# --------------------------------------------------------------------------
# Module 5/6: sequence-of-returns risk
# --------------------------------------------------------------------------

# Illustrative 10-year real-return sequences with the same set of returns
# (hence identical average) in opposite orders.
EARLY_CRASH_RETURNS = (-0.30, -0.10, 0.05, 0.10, 0.12,
                       0.12, 0.10, 0.08, 0.08, 0.07)
LATE_CRASH_RETURNS = tuple(reversed(EARLY_CRASH_RETURNS))


def sequence_risk(starting_balance=1_000_000.0, annual_withdrawal=40_000.0,
                  returns=EARLY_CRASH_RETURNS):
    """Early-crash vs late-crash ordering of the identical return set."""
    returns = [float(r) for r in returns]
    if len(returns) < 2:
        raise ValueError("returns needs at least two years")
    early = withdrawal_path(starting_balance, annual_withdrawal,
                            years=len(returns), returns=returns)
    late = withdrawal_path(starting_balance, annual_withdrawal,
                           years=len(returns),
                           returns=list(reversed(returns)))
    return {"average_return": sum(returns) / len(returns),
            "early_crash": early, "late_crash": late,
            "ending_difference": late["ending_balance"]
            - early["ending_balance"],
            "assumptions": "Identical returns in reverse order, level "
                           "real withdrawals, before tax."}


# --------------------------------------------------------------------------
# Module 3: allocation through real history
# --------------------------------------------------------------------------

def historical_allocation_path(start_year, years=20, stock_alloc=0.6,
                               starting_balance=1_000_000.0,
                               annual_withdrawal=0.0):
    """Replay actual real stock/bond history at a fixed rebalanced mix.

    Uses ``HISTORICAL_RETURNS`` (real, after inflation). Years beyond the
    data raise instead of silently wrapping or inventing returns.
    """
    alloc = float(stock_alloc)
    if not 0.0 <= alloc <= 1.0:
        raise ValueError(f"stock_alloc must be 0..1, got {alloc}")
    years = _years(years, maximum=len(HISTORICAL_RETURNS))
    missing = [y for y in range(int(start_year), int(start_year) + years)
               if y not in HISTORICAL_RETURNS]
    if missing:
        raise ValueError(
            f"no historical data for {missing}; available "
            f"{min(HISTORICAL_RETURNS)}-{max(HISTORICAL_RETURNS)}")
    blended = [alloc * HISTORICAL_RETURNS[y][0]
               + (1 - alloc) * HISTORICAL_RETURNS[y][1]
               for y in range(int(start_year), int(start_year) + years)]
    result = withdrawal_path(starting_balance, annual_withdrawal,
                             years=years, returns=blended)
    return {"start_year": int(start_year), "years": years,
            "stock_alloc": alloc, "blended_returns": blended,
            "worst_year_return": min(blended),
            "best_year_return": max(blended), **result,
            "assumptions": "Real (after-inflation) historical returns, "
                           "rebalanced yearly, before tax and fees. "
                           "Past performance does not guarantee future "
                           "results."}


def compare_allocations(start_year, allocations=(0.3, 0.6, 0.9), **kwargs):
    return {alloc: historical_allocation_path(start_year,
                                              stock_alloc=alloc, **kwargs)
            for alloc in allocations}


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


def _seeded(st, exercise_id, name, default):
    """(key, value) for an exercise widget, reseeded when the profile
    arrives after the widget was first created on generic defaults
    (visitor edits are preserved; see profile_context.sync_seeded_widget)."""
    key = f"exercise-{exercise_id}-{name}"
    try:
        from education.profile_context import sync_seeded_widget
        return key, sync_seeded_widget(st.session_state, key, default)
    except Exception:
        return key, default


def render_exercise(exercise_id, defaults=None):
    """Render one exercise with large controls and a plain takeaway.

    ``defaults`` seeds hypothetical inputs (e.g. from the sandbox copy of
    the user's profile). Rendering never writes planner/profile state.
    """
    import streamlit as st

    spec = get_exercise(exercise_id)
    defaults = dict(defaults or {})
    st.subheader(spec.title)
    st.write(esc(spec.prompt))
    st.caption("Hypothetical exercise — changing these numbers does not "
               "change your plan.")

    if exercise_id == "income-statement":
        _k, _v = _seeded(st, exercise_id, "annual_expenses",
                         _clamp(defaults.get("annual_expenses", 75_000), 0, 1_000_000, 75_000))
        expenses = st.number_input("Annual spending", 0.0, 1_000_000.0, _v,
                                   step=1_000.0, key=_k)
        _k, _v = _seeded(st, exercise_id, "social_security",
                         _clamp(defaults.get("social_security", 30_000), 0, 500_000, 30_000))
        ss = st.number_input("Social Security per year", 0.0, 500_000.0, _v,
                             step=1_000.0, key=_k)
        _k, _v = _seeded(st, exercise_id, "pension",
                         _clamp(defaults.get("pension", 15_000), 0, 500_000, 15_000))
        pension = st.number_input("Pension per year", 0.0, 500_000.0, _v,
                                  step=1_000.0, key=_k)
        result = income_statement(expenses, ss, pension,
                                  _clamp(defaults.get('other_income', 0), 0, 500_000, 0))
        st.metric("Must come from savings each year",
                  _money(result["income_gap"]))
        st.write(esc(f"That is about {_money(result['monthly_gap'])} a month. "
                 f"{result['assumptions']}"))
    elif exercise_id == "inflation":
        _k, _v = _seeded(st, exercise_id, "annual_spending",
                         _clamp(defaults.get("annual_spending", 70_000), 0, 1_000_000, 70_000))
        spending = st.number_input("Annual spending today", 0.0, 1_000_000.0, _v,
                                   step=1_000.0, key=_k)
        result = inflation_purchasing_power(spending)
        for rate, horizons in result["by_rate"].items():
            costs = ", ".join(
                f"{h} years: {_money(v['nominal_cost'])}"
                for h, v in horizons.items())
            st.write(esc(f"At {rate:.0%} inflation — {costs}."))
        st.write(esc(result["assumptions"]))
    elif exercise_id == "withdrawal-rate":
        _k, _v = _seeded(st, exercise_id, "starting_balance",
                         _clamp(defaults.get("starting_balance", 1_000_000),
                                1_000, 50_000_000, 1_000_000))
        balance = st.number_input("Starting savings", 1_000.0, 50_000_000.0, _v,
                                  step=10_000.0, key=_k)
        result = compare_withdrawal_rates(
            balance, stock_alloc=_clamp(defaults.get("stock_alloc", 0.6), 0, 1, 0.6))
        st.line_chart({f"{rate:.0%} ({_money(r['annual_withdrawal'])}/yr)":
                       r["balances"]
                       for rate, r in result["by_rate"].items()})
        st.write(esc("Balance over 30 years in today's dollars. "
                 + result["assumptions"]))
    elif exercise_id == "sequence-risk":
        _k, _v = _seeded(st, exercise_id, "starting_balance",
                         _clamp(defaults.get("starting_balance", 1_000_000),
                                1_000, 50_000_000, 1_000_000))
        balance = st.number_input("Starting savings", 1_000.0, 50_000_000.0, _v,
                                  step=10_000.0, key=_k)
        _k, _v = _seeded(st, exercise_id, "annual_withdrawal",
                         _clamp(defaults.get("annual_withdrawal", 40_000), 0, 1_000_000, 40_000))
        withdrawal = st.number_input("Withdrawal each year", 0.0, 1_000_000.0, _v,
                                     step=1_000.0, key=_k)
        result = sequence_risk(balance, withdrawal)
        st.line_chart({
            "Crash early": result["early_crash"]["balances"],
            "Crash late": result["late_crash"]["balances"]})
        st.write(esc(f"Same average return ({result['average_return']:.1%}), "
                 f"but the early crash ends "
                 f"{_money(result['ending_difference'])} behind. "
                 f"{result['assumptions']}"))
    elif exercise_id == "allocation":
        _k, _v = _seeded(st, exercise_id, "stock_alloc",
                         int(_clamp(defaults.get("stock_alloc", 0.6), 0, 1, 0.6) * 100))
        alloc = st.slider("Share in stocks", 0, 100, int(_v), step=5,
                          key=_k) / 100.0
        _k, _v = _seeded(st, exercise_id, "start_year",
                         int(defaults.get("start_year", 2000)))
        start_year = st.slider(
            "Start year", min(HISTORICAL_RETURNS),
            max(HISTORICAL_RETURNS) - 19, int(_v), key=_k)
        result = historical_allocation_path(
            start_year, stock_alloc=alloc,
            starting_balance=_clamp(defaults.get("starting_balance", 1_000_000),
                                    1_000, 50_000_000, 1_000_000),
            annual_withdrawal=_clamp(defaults.get("annual_withdrawal", 0),
                                     0, 1_000_000, 0))
        st.line_chart({"Balance": result["balances"]})
        st.write(esc(f"Worst year {result['worst_year_return']:.0%}, best "
                 f"year {result['best_year_return']:.0%}, ending "
                 f"{_money(result['ending_balance'])}. "
                 f"{result['assumptions']}"))
    elif exercise_id == "categorize-accounts":
        accounts = defaults.get("accounts") or [
            {"name": "Checking", "kind": "checking", "balance": 20_000},
            {"name": "Traditional IRA", "kind": "traditional_ira",
             "balance": 500_000},
            {"name": "Roth IRA", "kind": "roth_ira", "balance": 150_000},
            {"name": "Brokerage", "kind": "brokerage", "balance": 100_000},
        ]
        result = categorize_accounts(accounts)
        for row in result["rows"]:
            st.write(esc(f"**{row['name']}** — {_money(row['balance'])}, "
                     f"{row['tax_treatment']}, {row['spendability']}."))
        st.metric("Investable total", _money(result["investable_total"]))
        st.write(esc(result["assumptions"]))
    st.info(esc(f"What you can now evaluate: {spec.takeaway}"))
