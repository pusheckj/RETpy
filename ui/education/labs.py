"""Financial experiment laboratories for Retirement Education Mode.

Three labs, pure calculations first, Streamlit renderers last:

* ``withdrawal-strategies`` — fixed real spending vs a fixed percentage
  of the balance vs guardrails, on the engine's expected-return path and
  on an early-crash return sequence.
* ``tax-efficient-withdrawal`` — which account to spend first (taxable,
  traditional, Roth, or traditional only up to the top of the 12%
  bracket), taxed with the engine's 2026 federal brackets, standard
  deduction, and long-term capital gains stacking.
* ``crash-and-recovery`` — a market crash early in retirement and three
  responses: hold course, cut spending 10%, or de-risk afterwards; plus
  real historical replays (1973, 2000, 2007 starts).

Calculations reuse RETpy engine pieces (``retirement_sim.config`` return
parameters / geometric return / federal brackets / standard deduction,
``account_simulation.calculate_ltcg_tax``, ``historical_returns``) rather
than competing formulas. Inputs are hypothetical, seeded by the caller
from entered values where available; nothing here reads or writes the
user's plan. Every result carries its ``assumptions`` in plain English
for display verbatim. All dollars are today's (real) dollars.
"""
from __future__ import annotations

from dataclasses import dataclass

from education.exercises import EARLY_CRASH_RETURNS, _expected_real_return
from education.md import esc
from retirement_sim import config as cfg
from retirement_sim.account_simulation import calculate_ltcg_tax
from retirement_sim.historical_returns import HISTORICAL_RETURNS


@dataclass(frozen=True)
class LabSpec:
    """One experiment laboratory the dashboard can embed by id."""

    id: str
    title: str
    module: str            # curriculum module it deepens
    prompt: str
    takeaway: str


LABS = {spec.id: spec for spec in (
    LabSpec(
        "withdrawal-strategies", "Withdrawal strategy comparison",
        "withdrawing-money",
        "Same savings, three spending rules. See what each does to your "
        "income and your balance, in calm markets and after an early crash.",
        "Fixed spending risks running out; percentage and guardrail "
        "rules trade income stability for longevity."),
    LabSpec(
        "tax-efficient-withdrawal", "Tax-efficient withdrawal explorer",
        "taxes",
        "Spend the same amount each year, but choose which account it "
        "comes from. See the lifetime tax bill for each order.",
        "The order you spend accounts changes lifetime tax, even at "
        "identical spending."),
    LabSpec(
        "crash-and-recovery", "Market crash and recovery simulator",
        "market-risk-simulations",
        "A crash in the first years of retirement, then three responses: "
        "hold course, cut spending, or de-risk. Compare the outcomes.",
        "Early crashes hurt most; small spending cuts and staying "
        "invested usually beat panic-selling."),
)}


def get_lab(lab_id: str) -> LabSpec:
    try:
        return LABS[lab_id]
    except KeyError:
        raise ValueError(
            f"unknown lab {lab_id!r}; expected one of {sorted(LABS)}") from None


# --------------------------------------------------------------------------
# Validation helpers (same contract as exercises.py)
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


def _alloc(value):
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"stock_alloc must be 0..1, got {value}")
    return value


# --------------------------------------------------------------------------
# Lab 1: withdrawal strategy comparison
# --------------------------------------------------------------------------

STRATEGIES = ("fixed", "percent", "guardrails")
STRATEGY_LABELS = {
    "fixed": "Fixed spending (inflation-adjusted)",
    "percent": "Fixed % of balance",
    "guardrails": "Guardrails (adjust ±10%)",
}


def _strategy_path(balance, first_withdrawal, returns, strategy):
    """One spending rule over one return sequence.

    Withdrawal at the start of each year, remainder grows (same timing
    as ``exercises.withdrawal_path``). Guardrails: next year's spending
    is cut 10% when the current withdrawal rate exceeds 120% of the
    starting rate, raised 10% below 80% (Guyton-Klinger style, simplified
    to annual checks with no inflation skip). Percent never depletes by
    construction but income falls with the balance.
    """
    initial_rate = first_withdrawal / balance
    spending = first_withdrawal
    balances, withdrawals = [balance], []
    depleted_year = None
    for year, ret in enumerate(returns, start=1):
        if strategy == "percent":
            spending = balance * initial_rate
        take = min(spending, balance)
        if take < spending:
            depleted_year = year
        withdrawals.append(take)
        balance = max(0.0, (balance - take) * (1 + float(ret)))
        balances.append(balance)
        if depleted_year is not None:
            withdrawals.extend([0.0] * (len(returns) - year))
            balances.extend([0.0] * (len(returns) - year))
            break
        if strategy == "guardrails" and balance > 0:
            rate = spending / balance
            if rate > initial_rate * 1.2:
                spending *= 0.9
            elif rate < initial_rate * 0.8:
                spending *= 1.1
    return {
        "balances": balances,
        "withdrawals": withdrawals,
        "ending_balance": balances[-1],
        "total_withdrawn": sum(withdrawals),
        "lowest_annual": min(withdrawals) if withdrawals else 0.0,
        "highest_annual": max(withdrawals) if withdrawals else 0.0,
        "depleted_year": depleted_year,
    }


def withdrawal_strategy_lab(starting_balance=1_000_000.0,
                            first_withdrawal=40_000.0, years=30,
                            stock_alloc=0.6, scenario=None):
    """Three spending rules on an expected path and an early-crash path."""
    balance = _positive("starting_balance", starting_balance)
    first = _positive("first_withdrawal", first_withdrawal)
    years = _years(years)
    alloc = _alloc(stock_alloc)
    expected = _expected_real_return(alloc, scenario)
    paths = {
        "expected": [expected] * years,
        # Early-crash sequence, then the expected return thereafter.
        "early_crash": [EARLY_CRASH_RETURNS[i] if i < len(EARLY_CRASH_RETURNS)
                        else expected for i in range(years)],
    }
    return {
        "starting_balance": balance,
        "first_withdrawal": first,
        "initial_rate": first / balance,
        "years": years,
        "stock_alloc": alloc,
        "expected_real_return": expected,
        "by_path": {
            path: {s: _strategy_path(balance, first, returns, s)
                   for s in STRATEGIES}
            for path, returns in paths.items()},
        "assumptions": (
            "Today's dollars, before tax. The calm path grows at the "
            f"engine's expected real return for a {alloc:.0%} stock mix "
            f"({expected:.1%} a year); the crash path uses a bad first "
            "decade, then the same expected return. Guardrails adjust "
            "spending 10% when the withdrawal rate drifts 20% from its "
            "starting rate. Neither path is a forecast or a success "
            "probability — the planner's simulations cover the spread."),
    }


# --------------------------------------------------------------------------
# Lab 2: tax-efficient withdrawal explorer
# --------------------------------------------------------------------------

TAX_ORDERS = ("taxable-first", "traditional-first", "roth-first",
              "bracket-managed")
TAX_ORDER_LABELS = {
    "taxable-first": "Taxable, then traditional, then Roth",
    "traditional-first": "Traditional, then taxable, then Roth",
    "roth-first": "Roth, then taxable, then traditional",
    "bracket-managed": "Traditional up to the 12% bracket, then taxable, "
                       "then Roth",
}
# Priority lists; bracket-managed caps its first traditional pass (below).
_ORDER_PRIORITY = {
    "taxable-first": ("taxable", "traditional", "roth"),
    "traditional-first": ("traditional", "taxable", "roth"),
    "roth-first": ("roth", "taxable", "traditional"),
    "bracket-managed": ("traditional", "taxable", "roth", "traditional"),
}


def _year_tax(traditional_out, gains, other_income, status, ages):
    """Federal tax for one year, engine tables (2026).

    ``other_income`` is ordinary income before withdrawals (e.g. taxable
    Social Security/pension). The standard deduction (with age-65+
    add-ons and the temporary senior deduction) shelters ordinary
    income first; gains stack on top via the engine's LTCG worksheet.
    """
    deduction = cfg.standard_deduction_for_return(
        status, ages, magi=other_income + traditional_out + gains)
    taxable_ordinary = max(0.0, other_income + traditional_out - deduction)
    ordinary_tax = cfg.progressive_tax(
        cfg.get_federal_brackets(status), taxable_ordinary)
    gains_tax = calculate_ltcg_tax(gains, taxable_ordinary, status=status)
    return ordinary_tax + gains_tax


def _draw(balances, basis, order, gross_target, bracket_room):
    """Withdraw ``gross_target`` following ``order``; mutate copies.

    Returns (withdrawn dict, gains realized). Taxable withdrawals carry
    gains in proportion to the account's unrealized share; basis leaves
    with the withdrawal. The bracket-managed first traditional pass is
    capped at ``bracket_room`` of ordinary income.
    """
    out = {"taxable": 0.0, "traditional": 0.0, "roth": 0.0}
    gains = 0.0
    remaining = gross_target
    for step, kind in enumerate(order):
        if remaining <= 0:
            break
        cap = balances[kind]
        if kind == "traditional" and bracket_room is not None and step == 0:
            cap = min(cap, bracket_room)
        take = min(cap, remaining)
        if take <= 0:
            continue
        if kind == "taxable" and balances["taxable"] > 0:
            gain_share = max(0.0, 1.0 - basis / balances["taxable"])
            gains += take * gain_share
            basis = max(0.0, basis - take * (1.0 - gain_share))
        balances[kind] -= take
        out[kind] += take
        remaining -= take
    return out, gains, basis


def _tax_order_path(balances0, basis0, spending, other_income, years,
                    growth, status, ages, order_name):
    balances = dict(balances0)
    basis = basis0
    order = _ORDER_PRIORITY[order_name]
    # Top of the 12% bracket, in taxable-income terms (engine table).
    top_12 = next(limit for limit, rate in cfg.get_federal_brackets(status)
                  if rate == 0.12)
    total_tax = total_spent = 0.0
    yearly_tax, yearly_balances = [], [sum(balances.values())]
    shortfall_year = None
    for year in range(1, years + 1):
        # Gross-up: withdraw enough that after-tax cash covers spending.
        # Iterate because the tax depends on the withdrawal mix.
        gross = spending
        for _ in range(25):
            trial, trial_basis = dict(balances), basis
            room = None
            if order_name == "bracket-managed":
                deduction = cfg.standard_deduction_for_return(
                    status, ages, magi=other_income + gross)
                room = max(0.0, top_12 + deduction - other_income)
            out, gains, trial_basis = _draw(
                trial, trial_basis, order, gross, room)
            tax = _year_tax(out["traditional"], gains, other_income,
                            status, ages)
            delivered = sum(out.values()) - tax
            if abs(delivered - spending) < 1.0 or sum(out.values()) < gross:
                break
            gross += spending - delivered
        balances, basis = trial, trial_basis
        total_tax += tax
        total_spent += max(0.0, delivered)
        yearly_tax.append(tax)
        if delivered < spending - 1.0 and shortfall_year is None:
            shortfall_year = year
        for kind in balances:
            balances[kind] *= 1 + growth
        yearly_balances.append(sum(balances.values()))
    # Rough deferred-tax estimate so orders that merely postpone tax
    # past the horizon do not look free: 15% on the remaining
    # traditional balance and on unrealized taxable gains.
    deferred = 0.15 * balances["traditional"] + 0.15 * max(
        0.0, balances["taxable"] - basis)
    return {
        "ending_balances": balances,
        "ending_total": sum(balances.values()),
        "deferred_tax_estimate": deferred,
        "ending_after_tax_estimate": sum(balances.values()) - deferred,
        "total_tax": total_tax,
        "total_spent": total_spent,
        "yearly_tax": yearly_tax,
        "balances": yearly_balances,
        "shortfall_year": shortfall_year,
    }


def tax_withdrawal_lab(taxable=300_000.0, taxable_basis_share=0.6,
                       traditional=700_000.0, roth=200_000.0,
                       annual_spending=60_000.0, other_income=30_000.0,
                       years=25, stock_alloc=0.6, status="MFJ",
                       ages=(67, 67)):
    """Same net spending, four account orders, lifetime federal tax."""
    balances0 = {
        "taxable": _non_negative("taxable", taxable),
        "traditional": _non_negative("traditional", traditional),
        "roth": _non_negative("roth", roth),
    }
    if sum(balances0.values()) <= 0:
        raise ValueError("at least one account balance must be positive")
    share = float(taxable_basis_share)
    if not 0.0 <= share <= 1.0:
        raise ValueError(f"taxable_basis_share must be 0..1, got {share}")
    spending = _positive("annual_spending", annual_spending)
    other = _non_negative("other_income", other_income)
    years = _years(years)
    alloc = _alloc(stock_alloc)
    status = cfg.normalize_filing_status(status)
    ages = tuple(ages)
    growth = _expected_real_return(alloc)
    results = {
        name: _tax_order_path(balances0, balances0["taxable"] * share,
                              spending, other, years, growth, status,
                              ages, name)
        for name in TAX_ORDERS}
    best = min(results, key=lambda n: results[n]["total_tax"])
    return {
        "starting_balances": balances0,
        "annual_spending": spending,
        "other_income": other,
        "years": years,
        "growth": growth,
        "status": status,
        "by_order": results,
        "lowest_tax_order": best,
        "tax_spread": (max(r["total_tax"] for r in results.values())
                       - results[best]["total_tax"]),
        "assumptions": (
            "2026 federal tax only (engine brackets, standard deduction "
            "for the ages entered, capital-gains stacking), today's "
            "dollars, balances growing at the engine's expected real "
            f"return ({growth:.1%}). No state tax, NIIT, IRMAA, required "
            "minimum distributions, Roth conversions, or Social Security "
            "taxation changes — the planner models those. Ending "
            "balances are shown after a rough 15% deferred-tax estimate "
            "on remaining traditional money and unrealized gains, so "
            "postponing tax past the horizon does not look free. "
            "Traditional "
            "withdrawals are fully taxable; Roth withdrawals tax-free; "
            "taxable gains are long-term."),
    }


# --------------------------------------------------------------------------
# Lab 3: market crash and recovery
# --------------------------------------------------------------------------

CRASH_RESPONSES = ("hold", "cut-spending", "de-risk")
CRASH_RESPONSE_LABELS = {
    "hold": "Hold course",
    "cut-spending": "Cut spending 10% after the crash",
    "de-risk": "Move to 20% stocks after the crash",
}
HISTORICAL_CRASH_STARTS = (1973, 2000, 2007)


def _crash_path(balance, withdrawal, returns, response):
    """Fixed real spending over ``returns`` with one crash response.

    The crash is the worst return year in the first five; spending cuts
    and de-risking (handled by the caller swapping later returns) apply
    from the year after it. Simplified teaching mechanics, labelled.
    """
    crash_year = min(range(min(5, len(returns))),
                     key=lambda i: returns[i]) + 1
    balances, withdrawals = [balance], []
    depleted_year = None
    for year, ret in enumerate(returns, start=1):
        spend = withdrawal
        if response == "cut-spending" and year > crash_year:
            spend = withdrawal * 0.9
        take = min(spend, balance)
        if take < spend:
            depleted_year = year
        withdrawals.append(take)
        balance = max(0.0, (balance - take) * (1 + float(ret)))
        balances.append(balance)
        if depleted_year is not None:
            withdrawals.extend([0.0] * (len(returns) - year))
            balances.extend([0.0] * (len(returns) - year))
            break
    return {"balances": balances, "withdrawals": withdrawals,
            "ending_balance": balances[-1],
            "total_withdrawn": sum(withdrawals),
            "depleted_year": depleted_year, "crash_year": crash_year}


def crash_recovery_lab(starting_balance=1_000_000.0,
                       annual_withdrawal=40_000.0, years=30,
                       stock_alloc=0.6, crash_stock_return=-0.40,
                       crash_bond_return=0.02):
    """Hypothetical year-1 crash + expected recovery, three responses.

    Also replays real history from 1973/2000/2007 starts (hold course
    only) so learners see actual sequences, not just a smooth recovery.
    """
    balance = _positive("starting_balance", starting_balance)
    withdrawal = _non_negative("annual_withdrawal", annual_withdrawal)
    years = _years(years)
    alloc = _alloc(stock_alloc)
    crash = alloc * float(crash_stock_return) \
        + (1 - alloc) * float(crash_bond_return)
    if crash <= -1:
        raise ValueError("crash return must exceed -100%")
    expected = _expected_real_return(alloc)
    expected_derisked = _expected_real_return(0.2)
    returns = {
        "hold": [crash] + [expected] * (years - 1),
        "cut-spending": [crash] + [expected] * (years - 1),
        "de-risk": [crash] + [expected_derisked] * (years - 1),
    }
    historical = {}
    for start in HISTORICAL_CRASH_STARTS:
        span = min(years, max(HISTORICAL_RETURNS) - start + 1)
        blended = [alloc * HISTORICAL_RETURNS[y][0]
                   + (1 - alloc) * HISTORICAL_RETURNS[y][1]
                   for y in range(start, start + span)]
        historical[start] = {
            "years": span,
            "worst_year_return": min(blended),
            **_crash_path(balance, withdrawal, blended, "hold"),
        }
    return {
        "starting_balance": balance,
        "annual_withdrawal": withdrawal,
        "years": years,
        "stock_alloc": alloc,
        "crash_return": crash,
        "expected_real_return": expected,
        "by_response": {name: _crash_path(balance, withdrawal, rets, name)
                        for name, rets in returns.items()},
        "historical": historical,
        "assumptions": (
            "Today's dollars, before tax. The hypothetical crash hits in "
            f"year 1 ({crash:.0%} for a {alloc:.0%} stock mix), then "
            f"markets earn the engine's expected real return "
            f"({expected:.1%}; {expected_derisked:.1%} after de-risking "
            "to 20% stocks) every year — real recoveries are bumpier. "
            "Historical replays use actual real stock/bond returns, "
            "rebalanced yearly, fixed spending, and stop when the data "
            "ends. Past performance does not guarantee future results."),
    }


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


def _seeded(st, lab_id, name, default):
    """Keyed widget value reseeded when the profile arrives later
    (visitor edits preserved; see profile_context.sync_seeded_widget)."""
    key = f"lab-{lab_id}-{name}"
    try:
        from education.profile_context import sync_seeded_widget
        return key, sync_seeded_widget(st.session_state, key, default)
    except Exception:
        return key, default


def _number(st, lab_id, name, label, default, lo, hi, step):
    key, value = _seeded(st, lab_id, name, _clamp(default, lo, hi, default))
    return st.number_input(label, float(lo), float(hi), float(value),
                           step=float(step), key=key)


def _summary_table(st, rows):
    st.table(rows)


def render_lab(lab_id, defaults=None):
    """Render one lab. ``defaults`` seeds inputs from entered values;
    rendering never writes planner/profile state."""
    import streamlit as st

    spec = get_lab(lab_id)
    defaults = dict(defaults or {})
    facts = defaults.get("_facts") or {}
    st.subheader(spec.title)
    st.write(esc(spec.prompt))
    st.caption("Hypothetical experiment — changing these numbers does "
               "not change your plan.")

    if lab_id == "withdrawal-strategies":
        balance = _number(st, lab_id, "balance", "Starting savings",
                          defaults.get("starting_balance", 1_000_000),
                          1_000, 50_000_000, 10_000)
        first = _number(st, lab_id, "first", "First-year spending",
                        defaults.get("annual_withdrawal", 40_000),
                        1_000, 1_000_000, 1_000)
        years = int(_number(st, lab_id, "years", "Years", 30, 5, 50, 1))
        alloc = _number(st, lab_id, "alloc", "Share in stocks (%)",
                        (facts.get("stock_allocation") or 0.6) * 100,
                        0, 100, 5) / 100.0
        result = withdrawal_strategy_lab(balance, first, years, alloc)
        for path, label in (("expected", "Calm markets"),
                            ("early_crash", "Early crash")):
            st.markdown(esc(f"**{label}**"))
            st.line_chart({STRATEGY_LABELS[s]: r["balances"]
                           for s, r in result["by_path"][path].items()})
            _summary_table(st, [{
                "Rule": STRATEGY_LABELS[s],
                "Ending balance": _money(r["ending_balance"]),
                "Total spent": _money(r["total_withdrawn"]),
                "Lowest year": _money(r["lowest_annual"]),
                "Runs out": (f"year {r['depleted_year']}"
                             if r["depleted_year"] else "no"),
            } for s, r in result["by_path"][path].items()])
        st.write(esc(result["assumptions"]))

    elif lab_id == "tax-efficient-withdrawal":
        taxable = _number(st, lab_id, "taxable", "Taxable brokerage",
                          defaults.get("brokerage_balance", 300_000),
                          0, 50_000_000, 10_000)
        traditional = _number(st, lab_id, "traditional",
                              "Traditional IRA / 401(k)",
                              defaults.get("traditional_balance", 700_000),
                              0, 50_000_000, 10_000)
        roth = _number(st, lab_id, "roth", "Roth IRA / 401(k)",
                       defaults.get("roth_balance", 200_000),
                       0, 50_000_000, 10_000)
        spending = _number(st, lab_id, "spending",
                           "Spending to fund each year (after tax)",
                           defaults.get("annual_spending", 60_000),
                           1_000, 1_000_000, 1_000)
        other = _number(st, lab_id, "other",
                        "Other taxable income (pension, taxable Social "
                        "Security)", defaults.get("guaranteed_income",
                                                    30_000),
                        0, 500_000, 1_000)
        years = int(_number(st, lab_id, "years", "Years", 25, 5, 50, 1))
        result = tax_withdrawal_lab(taxable, 0.6, traditional, roth,
                                    spending, other, years)
        st.line_chart({TAX_ORDER_LABELS[o]: r["balances"]
                       for o, r in result["by_order"].items()})
        _summary_table(st, [{
            "Order": TAX_ORDER_LABELS[o],
            "Lifetime federal tax": _money(r["total_tax"]),
            "Ending, after est. deferred tax": _money(
                r["ending_after_tax_estimate"]),
            "Falls short": (f"year {r['shortfall_year']}"
                            if r["shortfall_year"] else "no"),
        } for o, r in result["by_order"].items()])
        st.write(esc(
            f"Lowest tax here: {TAX_ORDER_LABELS[result['lowest_tax_order']]}"
            f" — {_money(result['tax_spread'])} less than the highest. "
            + result["assumptions"]))

    elif lab_id == "crash-and-recovery":
        balance = _number(st, lab_id, "balance", "Starting savings",
                          defaults.get("starting_balance", 1_000_000),
                          1_000, 50_000_000, 10_000)
        withdrawal = _number(st, lab_id, "withdrawal",
                             "Spending each year",
                             defaults.get("annual_withdrawal", 40_000),
                             0, 1_000_000, 1_000)
        years = int(_number(st, lab_id, "years", "Years", 30, 5, 50, 1))
        alloc = _number(st, lab_id, "alloc", "Share in stocks (%)",
                        (facts.get("stock_allocation") or 0.6) * 100,
                        0, 100, 5) / 100.0
        crash_pct = _number(st, lab_id, "crash", "Stock crash in year 1 (%)",
                            -40, -80, 0, 5)
        result = crash_recovery_lab(balance, withdrawal, years, alloc,
                                    crash_stock_return=crash_pct / 100.0)
        st.line_chart({CRASH_RESPONSE_LABELS[r]: v["balances"]
                       for r, v in result["by_response"].items()})
        _summary_table(st, [{
            "Response": CRASH_RESPONSE_LABELS[r],
            "Ending balance": _money(v["ending_balance"]),
            "Total spent": _money(v["total_withdrawn"]),
            "Runs out": (f"year {v['depleted_year']}"
                         if v["depleted_year"] else "no"),
        } for r, v in result["by_response"].items()])
        st.markdown("**Real history, same spending (hold course)**")
        _summary_table(st, [{
            "Retired in": str(start),
            "Years of data": v["years"],
            "Worst year": f"{v['worst_year_return']:.0%}",
            "Ending balance": _money(v["ending_balance"]),
            "Runs out": (f"year {v['depleted_year']}"
                         if v["depleted_year"] else "no"),
        } for start, v in result["historical"].items()])
        st.write(esc(result["assumptions"]))

    st.info(esc(f"What you can now evaluate: {spec.takeaway}"))


def render_labs(defaults=None):
    """All three labs behind one picker (dashboard section)."""
    import streamlit as st

    labels = [LABS[lab_id].title for lab_id in LABS]
    chosen = st.radio("Experiment laboratory", labels, key="education-lab")
    render_lab(list(LABS)[labels.index(chosen)], defaults=defaults)
