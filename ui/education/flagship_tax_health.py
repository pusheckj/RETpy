"""Flagship Learn tools: Tax & Withdrawal Laboratory, Healthcare &
Longevity Planner, Financial Resilience Analyzer (incl. survivor).

Pure calculations first, Streamlit renderers last. Reuses RETpy engine
pieces (``retirement_sim.config`` brackets / standard deduction / taxable
Social Security / NIIT / IRMAA / RMD / state rules / ACA & Medicare
pricing, ``account_simulation.calculate_ltcg_tax``, expected real return)
rather than competing formulas. Hypothetical inputs only; nothing reads
or writes the user's plan. All dollars are today's (real) dollars unless
a result says otherwise; tax tables are the engine's 2026 tables held
constant in real terms, except frozen nominal thresholds (Social
Security taxation, NIIT) which the engine decays in real terms.
"""
from __future__ import annotations

from education.exercises import _expected_real_return
from education.md import esc
from retirement_sim import config as cfg
from retirement_sim.account_simulation import calculate_ltcg_tax

TAX_YEAR = 2026
STRATEGIES = ("taxable-first", "traditional-first", "roth-first",
              "proportional", "bracket-managed", "roth-conversion")
STRATEGY_LABELS = {
    "taxable-first": "Taxable first",
    "traditional-first": "Traditional first",
    "roth-first": "Roth first",
    "proportional": "Proportional to balances",
    "bracket-managed": "Traditional to top of 12% bracket",
    "roth-conversion": "Convert to top of 12%, spend taxable first",
}
_PRIORITY = {
    "taxable-first": ("taxable", "traditional", "roth"),
    "traditional-first": ("traditional", "taxable", "roth"),
    "roth-first": ("roth", "taxable", "traditional"),
    "bracket-managed": ("traditional", "taxable", "roth", "traditional"),
    "roth-conversion": ("taxable", "traditional", "roth"),
}
KINDS = ("taxable", "traditional", "roth")


def _padded_series(series):
    """Equal-length series for st.line_chart.

    Unequal-length lists make Streamlit transpose the dict (horizons
    became the x-axis, years became 24 legend entries). Pad shorter
    series with None so each horizon stays one line.
    """
    longest = max((len(v) for v in series.values()), default=0)
    return [{k: (v[i] if i < len(v) else None) for k, v in series.items()}
            for i in range(longest)]


def _nn(name, v):
    v = float(v)
    if v < 0:
        raise ValueError(f"{name} must be zero or more, got {v}")
    return v


def _pos(name, v):
    v = float(v)
    if v <= 0:
        raise ValueError(f"{name} must be more than zero, got {v}")
    return v


def _years(v, maximum=60):
    v = int(v)
    if not 1 <= v <= maximum:
        raise ValueError(f"years must be 1..{maximum}, got {v}")
    return v


def _alloc(v):
    v = float(v)
    if not 0.0 <= v <= 1.0:
        raise ValueError(f"stock_alloc must be 0..1, got {v}")
    return v


# --------------------------------------------------------------------------
# Tax & Withdrawal Laboratory
# --------------------------------------------------------------------------

def _federal_tax(ordinary, gains, status, ages, magi, years_from_start=0.0):
    """Engine 2026 federal tax: deduction, brackets, LTCG stacking, NIIT."""
    deduction = cfg.standard_deduction_for_return(
        status, ages, magi=magi, years_from_start=years_from_start)
    taxable_ordinary = max(0.0, ordinary - deduction)
    tax = cfg.progressive_tax(cfg.get_federal_brackets(status),
                              taxable_ordinary)
    tax += calculate_ltcg_tax(gains, taxable_ordinary, status=status)
    tax += cfg.calculate_niit(magi, gains,
                              years_from_start=years_from_start,
                              status=status)
    return tax, deduction, taxable_ordinary


def _state_tax(ordinary, gains, status, ages, state, ss_taxable=0.0):
    """Simplified state tax via engine rules; 0 when no state chosen.

    Approximation, labelled in assumptions: state taxable income is
    ordinary + gains less the state deduction and any retirement-income
    exclusion for the oldest filer; Social Security follows the state's
    exemption rule where the engine models one.
    """
    if not state:
        return 0.0
    rules = cfg.state_tax_rules(state, status=status)
    income = ordinary + gains
    if ss_taxable and cfg.state_exempts_social_security(rules, income):
        income -= ss_taxable
    exclusion = cfg.state_retirement_exclusion(rules, max(ages)) or 0.0
    taxable = max(0.0, income - float(rules.get("deduction") or 0.0)
                  - exclusion)
    seniors = sum(1 for a in ages if a >= 65)
    return cfg.state_income_tax(rules, taxable, seniors=seniors, agi=income)


def _draw(balances, basis, strategy, gross, bracket_room):
    """Withdraw ``gross`` per strategy from copies; return out/gains/basis."""
    out = {k: 0.0 for k in KINDS}
    gains = 0.0
    if strategy == "proportional":
        total = sum(balances.values())
        plan = [(k, gross * balances[k] / total if total else 0.0)
                for k in KINDS]
        # Second pass redistributes any shortfall from empty accounts.
        plan += [(k, gross) for k in KINDS]
    else:
        plan = [(k, gross) for k in _PRIORITY[strategy]]
    remaining = gross
    for step, (kind, want) in enumerate(plan):
        if remaining <= 0:
            break
        cap = balances[kind]
        if (strategy == "bracket-managed" and kind == "traditional"
                and step == 0 and bracket_room is not None):
            cap = min(cap, bracket_room)
        take = min(cap, remaining, want) if strategy == "proportional" \
            and step < len(KINDS) else min(cap, remaining)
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


def _tax_path(balances0, basis0, *, spending, ss_income, other_income,
              years, growth, status, ages0, strategy, state,
              conversion_cap, prior_magi, birth_year):
    balances, basis = dict(balances0), basis0
    top_12 = next(limit for limit, rate in cfg.get_federal_brackets(status)
                  if rate == 0.12)
    rmd_start = cfg.get_rmd_start_age(birth_year)
    magi_history = [prior_magi, prior_magi]  # two years before year 1, -1
    rows, yearly_balances = [], [sum(balances.values())]
    total_tax = total_irmaa = total_converted = 0.0
    shortfall_year = None
    for year in range(1, years + 1):
        ages = tuple(a + year - 1 for a in ages0)
        age = ages[0]
        # RMD on prior Dec-31 traditional balance (start-of-year here).
        rmd = cfg.calculate_rmd(balances["traditional"], age,
                                start_age=rmd_start)
        # IRMAA premiums this year price off MAGI two years earlier.
        enrollees = sum(1 for a in ages if a >= 65)
        irmaa = (cfg.calculate_medicare_irmaa(
            magi_history[-2], enrollees=enrollees, status=status)
            if enrollees else 0.0)
        need = spending + irmaa  # cash the household must net this year
        gross = max(0.0, need - ss_income - other_income)
        result = None
        for _ in range(30):
            trial, trial_basis = dict(balances), basis
            # Roth conversion first (taxable cash pays its tax via gross-up).
            conversion = 0.0
            if strategy == "roth-conversion" and age < rmd_start:
                room = max(0.0, top_12 + cfg.standard_deduction_for_return(
                    status, ages) - other_income)
                conversion = min(trial["traditional"], conversion_cap, room)
                trial["traditional"] -= conversion
                trial["roth"] += conversion
            room = None
            if strategy == "bracket-managed":
                room = max(0.0, top_12 + cfg.standard_deduction_for_return(
                    status, ages) - other_income)
            # RMD is forced traditional outflow; it counts toward gross.
            forced = min(rmd, trial["traditional"])
            trial["traditional"] -= forced
            out, gains, trial_basis = _draw(
                trial, trial_basis, strategy, max(0.0, gross - forced),
                None if room is None else max(0.0, room - forced))
            out["traditional"] += forced
            ordinary_no_ss = other_income + out["traditional"] + conversion
            ss_taxable = cfg.calculate_taxable_social_security(
                ss_income, ordinary_no_ss + gains,
                years_from_start=year - 1, status=status)
            ordinary = ordinary_no_ss + ss_taxable
            magi = ordinary + gains
            fed, deduction, taxable_ordinary = _federal_tax(
                ordinary, gains, status, ages, magi, year - 1)
            st_tax = _state_tax(ordinary, gains, status, ages, state,
                                ss_taxable)
            tax = fed + st_tax
            delivered = ss_income + other_income + sum(out.values()) - tax
            result = (trial, trial_basis, out, gains, conversion, forced,
                      ss_taxable, ordinary, magi, fed, st_tax, tax,
                      deduction, taxable_ordinary, delivered)
            if delivered >= need - 1.0 or sum(out.values()) < gross - 1.0:
                break
            gross += need - delivered
        (balances, basis, out, gains, conversion, forced, ss_taxable,
         ordinary, magi, fed, st_tax, tax, deduction, taxable_ordinary,
         delivered) = result
        surplus = max(0.0, delivered - need)
        if surplus:  # e.g. RMD above spending: reinvest in taxable.
            balances["taxable"] += surplus
            basis += surplus
        if delivered < need - 1.0 and shortfall_year is None:
            shortfall_year = year
        # Marginal rate on the next $1,000 of ordinary income.
        fed_up, _, _ = _federal_tax(ordinary + 1000, gains, status, ages,
                                    magi + 1000, year - 1)
        marginal = (fed_up - fed) / 1000.0
        rows.append({
            "year": year, "age": age, "rmd": forced,
            "conversion": conversion, "withdrawals": dict(out),
            "gains": gains, "ss_taxable": ss_taxable,
            "taxable_income": taxable_ordinary + gains,
            "federal_tax": fed, "state_tax": st_tax, "tax": tax,
            "irmaa_premiums": irmaa, "magi": magi,
            "effective_rate": tax / magi if magi > 0 else 0.0,
            "marginal_rate": marginal,
            "balances": dict(balances), "surplus_reinvested": surplus,
        })
        magi_history.append(magi)
        total_tax += tax
        total_irmaa += irmaa
        total_converted += conversion
        for kind in balances:
            balances[kind] *= 1 + growth
        basis = min(basis * (1 + growth), balances["taxable"]) \
            if balances["taxable"] > 0 else 0.0
        yearly_balances.append(sum(balances.values()))
    deferred = 0.15 * balances["traditional"] + 0.15 * max(
        0.0, balances["taxable"] - basis)
    return {
        "rows": rows, "balances": yearly_balances,
        "ending_balances": balances, "ending_total": sum(balances.values()),
        "deferred_tax_estimate": deferred,
        "ending_after_tax_estimate": sum(balances.values()) - deferred,
        "total_tax": total_tax, "total_irmaa_premiums": total_irmaa,
        "total_converted": total_converted,
        "total_rmd": sum(r["rmd"] for r in rows),
        "shortfall_year": shortfall_year, "rmd_start_age": rmd_start,
    }


def tax_withdrawal_lab(taxable=300_000.0, taxable_basis_share=0.6,
                       traditional=700_000.0, roth=200_000.0,
                       annual_spending=60_000.0, ss_income=42_000.0,
                       other_income=12_000.0, years=25, stock_alloc=0.6,
                       status="MFJ", ages=(67, 67), state=None,
                       conversion_cap=100_000.0, prior_magi=80_000.0,
                       strategies=STRATEGIES):
    """Same net spending, six account strategies, lifetime tax + IRMAA.

    Models RMDs (SECURE 2.0 start age from the primary's birth year,
    Uniform Lifetime Table), taxable Social Security, NIIT, Roth
    conversions to the top of the 12% bracket before RMD age, optional
    simplified state tax, and Medicare IRMAA premiums on the two-year
    MAGI lookback. Explicit omissions in ``assumptions``.
    """
    balances0 = {"taxable": _nn("taxable", taxable),
                 "traditional": _nn("traditional", traditional),
                 "roth": _nn("roth", roth)}
    if sum(balances0.values()) <= 0:
        raise ValueError("at least one account balance must be positive")
    share = float(taxable_basis_share)
    if not 0.0 <= share <= 1.0:
        raise ValueError("taxable_basis_share must be 0..1")
    status = cfg.normalize_filing_status(status)
    ages = tuple(int(a) for a in ages) or (67,)
    if status == "MFJ" and len(ages) == 1:
        ages = (ages[0], ages[0])
    growth = _expected_real_return(_alloc(stock_alloc))
    birth_year = cfg.CURRENT_YEAR - ages[0]
    results = {}
    for name in strategies:
        if name not in STRATEGIES:
            raise ValueError(f"unknown strategy {name!r}")
        results[name] = _tax_path(
            balances0, balances0["taxable"] * share,
            spending=_pos("annual_spending", annual_spending),
            ss_income=_nn("ss_income", ss_income),
            other_income=_nn("other_income", other_income),
            years=_years(years), growth=growth, status=status, ages0=ages,
            strategy=name, state=state,
            conversion_cap=_nn("conversion_cap", conversion_cap),
            prior_magi=_nn("prior_magi", prior_magi),
            birth_year=birth_year)
    best = min(results, key=lambda n: results[n]["total_tax"]
               + results[n]["total_irmaa_premiums"])
    return {
        "starting_balances": balances0, "tax_year": TAX_YEAR,
        "status": status, "ages": ages, "state": state,
        "years": _years(years), "growth": growth, "by_strategy": results,
        "lowest_cost_strategy": best,
        "assumptions": (
            f"{TAX_YEAR} federal tables (engine brackets, standard "
            "deduction incl. age-65+/senior amounts, capital-gains "
            "stacking, NIIT) held constant in today's dollars; Social "
            "Security and NIIT thresholds are frozen in nominal law, so "
            "they bite harder over time, as the engine models. Includes "
            "taxable Social Security, RMDs from the SECURE 2.0 start age "
            "(Uniform Lifetime Table, whole traditional balance treated "
            "as one owner's), Roth conversions only before RMD age and "
            "only to the top of the 12% bracket, and Medicare IRMAA "
            "premiums priced on MAGI from two years earlier. "
            + (f"State tax: simplified {state} estimate (engine rules; "
               "one retirement exclusion, no credits beyond the "
               "engine's). " if state else
               "No state tax selected. ")
            + "Omitted: ACA subsidies, tax-exempt interest, qualified "
            "dividends split, short-term gains, loss carryforwards, "
            "traditional basis, inherited accounts, estate tax, and "
            "future law changes. This is an estimate for comparing "
            "strategies, not a tax return. Ending balances subtract a "
            "rough 15% deferred-tax estimate on remaining traditional "
            "money and unrealized gains."),
    }


# --------------------------------------------------------------------------
# Healthcare & Longevity Planner
# --------------------------------------------------------------------------

def _health_year(age, partner_age, magi, oop_base, health_growth_real,
                 year_index, status):
    """Premium + other care for one year, engine pricing where supported."""
    ages = [a for a in (age, partner_age) if a is not None]
    medicare = [a for a in ages if a >= 65]
    premium = 0.0
    if medicare:
        premium += cfg.calculate_medicare_irmaa(
            magi, enrollees=len(medicare), status=status)
    if len(medicare) < len(ages):
        premium += cfg.pre_medicare_health_quote(magi, ages)
    band = sum(cfg.healthcare_cost_per_adult(a) for a in ages)
    grown_oop = oop_base * (1 + health_growth_real) ** year_index
    # Engine band is an all-in floor (premium + care); user OOP can exceed.
    other_care = max(grown_oop, max(0.0, band - premium))
    return premium, other_care


def healthcare_longevity_planner(portfolio=1_000_000.0, age=67,
                                 partner_age=67, annual_spending=70_000.0,
                                 guaranteed_income=54_000.0, magi=80_000.0,
                                 oop_base=6_000.0, health_growth_real=0.02,
                                 ltc_annual_cost=120_000.0, ltc_start_age=85,
                                 ltc_years=3, stock_alloc=0.6,
                                 end_ages=(85, 90, 95, 100), status="MFJ"):
    """Healthcare trajectories + portfolio outcome by planning horizon.

    Premiums: Medicare/IRMAA (engine, current MAGI held constant) at 65+,
    ACA quote before 65. Other care: the larger of the user's grown
    out-of-pocket base and the engine's age-band floor net of premiums.
    LTC is a stated scenario (cost x years from a start age), not a
    probability. Deterministic expected return; before tax.
    """
    portfolio = _pos("portfolio", portfolio)
    age = int(age)
    partner_age = None if partner_age is None else int(partner_age)
    status = cfg.normalize_filing_status(status)
    growth = _expected_real_return(_alloc(stock_alloc))
    horizons = {}
    for end_age in end_ages:
        end_age = int(end_age)
        if end_age <= age:
            raise ValueError("end_ages must exceed age")
        balance, rows = portfolio, []
        total_premium = total_care = total_ltc = 0.0
        depleted_age = None
        for i, a in enumerate(range(age, end_age + 1)):
            pa = None if partner_age is None else partner_age + i
            premium, care = _health_year(a, pa, magi, oop_base,
                                         health_growth_real, i, status)
            ltc = (float(ltc_annual_cost)
                   if ltc_start_age <= a < ltc_start_age + int(ltc_years)
                   else 0.0)
            expenses = annual_spending + premium + care + ltc
            withdrawal = max(0.0, expenses - guaranteed_income)
            take = min(withdrawal, balance)
            if take < withdrawal and depleted_age is None:
                depleted_age = a
            balance = max(0.0, (balance - take) * (1 + growth))
            total_premium += premium
            total_care += care
            total_ltc += ltc
            rows.append({"age": a, "premium": premium, "other_care": care,
                         "ltc": ltc, "expenses": expenses,
                         "withdrawal": take, "balance": balance})
        horizons[end_age] = {
            "rows": rows, "ending_balance": balance,
            "total_premium": total_premium, "total_other_care": total_care,
            "total_ltc": total_ltc,
            "total_healthcare": total_premium + total_care + total_ltc,
            "depleted_age": depleted_age,
        }
    return {
        "horizons": horizons, "growth": growth, "age": age,
        "assumptions": (
            "Today's dollars, before tax, deterministic expected real "
            f"return ({growth:.1%}) — not a success probability. Medicare "
            "premiums use the engine's 2026 Part B/D + supplement + IRMAA "
            "pricing at the MAGI entered, held constant (no two-year "
            "lookback dynamics here; the Tax Laboratory models those); "
            "pre-65 premiums use the engine ACA quote at that MAGI. "
            "Other care is the larger of your out-of-pocket base grown "
            f"at {health_growth_real:.1%} a year above inflation and the "
            "engine's age-band floor. Long-term care is one stated "
            "scenario, not a probability or an insurance quote. Spending "
            "and guaranteed income are held flat in real terms; survivor "
            "changes are in the Resilience Analyzer."),
    }


# --------------------------------------------------------------------------
# Financial Resilience Analyzer (shocks + survivor)
# --------------------------------------------------------------------------

def _resilience_path(portfolio, cash, spending, income, years, growth, *,
                     shock_year=None, shock_cost=0.0, income_drop=0.0,
                     asset_loss_share=0.0, spending_factor_after=1.0):
    balance, cash_bal = portfolio, min(cash, portfolio)
    rows, depleted_year = [], None
    for year in range(1, years + 1):
        spend, inc = spending, income
        extra = 0.0
        if shock_year is not None and year >= shock_year:
            inc -= income_drop
            spend = spending * spending_factor_after
            if year == shock_year:
                extra = shock_cost
                balance *= 1 - asset_loss_share
                cash_bal = min(cash_bal, balance)
        withdrawal = max(0.0, spend + extra - inc)
        take = min(withdrawal, balance)
        if take < withdrawal and depleted_year is None:
            depleted_year = year
        cash_bal = max(0.0, cash_bal - take)
        balance = max(0.0, (balance - take) * (1 + growth))
        cash_bal = min(cash_bal * (1 + growth), balance)
        rows.append({"year": year, "spending": spend, "income": inc,
                     "extra_cost": extra, "withdrawal": take,
                     "balance": balance, "cash": cash_bal,
                     "withdrawal_rate": take / balance if balance else 0.0})
    return {"rows": rows, "ending_balance": balance,
            "depleted_year": depleted_year,
            "balances": [portfolio] + [r["balance"] for r in rows]}


def resilience_analyzer(portfolio=1_000_000.0, cash_reserves=60_000.0,
                        annual_spending=70_000.0, guaranteed_income=54_000.0,
                        ss_you=30_000.0, ss_partner=18_000.0,
                        pension=12_000.0, pension_survivor_share=0.5,
                        survivor_spending_factor=0.8, shock_year=5,
                        one_time_expense=75_000.0, asset_loss_share=0.2,
                        ltc_annual_cost=120_000.0, ltc_years=3,
                        years=30, stock_alloc=0.6, age=67):
    """Baseline vs one-time expense, asset loss, LTC, and survivor.

    Survivor: Social Security falls to the larger benefit, pension to
    its survivor share, spending to the stated factor, and filing
    status to Single (tax estimate shown for the shock year at the
    same withdrawal, engine 2026 tables). Before tax otherwise.
    """
    portfolio = _pos("portfolio", portfolio)
    years = _years(years)
    growth = _expected_real_return(_alloc(stock_alloc))
    shock_year = min(max(1, int(shock_year)), years)
    survivor_income = (max(ss_you, ss_partner)
                       + pension * float(pension_survivor_share)
                       + max(0.0, guaranteed_income
                             - ss_you - ss_partner - pension))
    scenarios = {
        "baseline": _resilience_path(
            portfolio, cash_reserves, annual_spending, guaranteed_income,
            years, growth),
        "one-time-expense": _resilience_path(
            portfolio, cash_reserves, annual_spending, guaranteed_income,
            years, growth, shock_year=shock_year,
            shock_cost=_nn("one_time_expense", one_time_expense)),
        "asset-loss": _resilience_path(
            portfolio, cash_reserves, annual_spending, guaranteed_income,
            years, growth, shock_year=shock_year,
            asset_loss_share=float(asset_loss_share)),
        "long-term-care": _resilience_path(
            portfolio, cash_reserves, annual_spending, guaranteed_income,
            years, growth, shock_year=shock_year,
            shock_cost=float(ltc_annual_cost) * int(ltc_years)),
        "survivor": _resilience_path(
            portfolio, cash_reserves, annual_spending, guaranteed_income,
            years, growth, shock_year=shock_year,
            income_drop=guaranteed_income - survivor_income,
            spending_factor_after=float(survivor_spending_factor)),
    }
    # Survivor tax illustration: same ordinary income, MFJ vs Single.
    ordinary = survivor_income + max(
        0.0, annual_spending * survivor_spending_factor - survivor_income)
    tax_mfj, _, _ = _federal_tax(ordinary, 0.0, "MFJ", (age, age), ordinary)
    tax_single, _, _ = _federal_tax(ordinary, 0.0, "S", (age,), ordinary)
    base_end = scenarios["baseline"]["ending_balance"]
    for name, result in scenarios.items():
        result["ending_vs_baseline"] = result["ending_balance"] - base_end
        result["liquidity_months_start"] = (
            12 * min(cash_reserves, portfolio) / annual_spending
            if annual_spending else 0.0)
    return {
        "scenarios": scenarios, "growth": growth, "shock_year": shock_year,
        "survivor_income": survivor_income,
        "income_lost_at_survivor": guaranteed_income - survivor_income,
        "survivor_tax_illustration": {
            "ordinary_income": ordinary, "tax_mfj": tax_mfj,
            "tax_single": tax_single,
            "extra_tax_single": tax_single - tax_mfj},
        "assumptions": (
            "Today's dollars, before tax (except the survivor tax "
            "illustration, engine 2026 tables, all income treated as "
            "ordinary), deterministic expected real return "
            f"({growth:.1%}) — not a success probability. Each shock "
            f"lands in year {shock_year} alone, so effects are "
            "comparable; real life can stack them. Long-term care is "
            "charged as one lump sum in the shock year (timing "
            "simplification). Survivor Social Security is the larger "
            "benefit only; pension survivor share and spending factor "
            "are the values entered. Estate, beneficiary, fraud, debt, "
            "and insurance decisions are covered in the topics, not "
            "modeled here."),
    }


# --------------------------------------------------------------------------
# Streamlit renderers (lazy import; seeded, isolated, $ escaped)
# --------------------------------------------------------------------------

def _money(v):
    return f"${v:,.0f}"


def _num(st, key, label, default, lo, hi, step=1000.0):
    from education.profile_context import sync_seeded_widget
    sync_seeded_widget(
        st.session_state, key,
        min(hi, max(lo, float(default if default is not None else lo))))
    # sync_seeded_widget already set session_state[key]; passing
    # value= too makes Streamlit show a warning box in the tool.
    return st.number_input(label, float(lo), float(hi),
                           step=float(step), key=key)


def render_tax_withdrawal_lab(defaults=None):
    import streamlit as st
    d = dict(defaults or {})
    st.subheader("Tax & Withdrawal Laboratory")
    st.caption("Hypothetical experiment — changing these numbers does "
               "not change your plan. Assumptions are stated with the "
               "results; user-entered values seed the controls.")
    taxable = _num(st, "flag-tax-taxable", "Taxable brokerage",
                   d.get("brokerage_balance", 300_000), 0, 50_000_000, 10_000)
    traditional = _num(st, "flag-tax-traditional", "Traditional IRA / 401(k)",
                       d.get("traditional_balance", 700_000), 0, 50_000_000,
                       10_000)
    roth = _num(st, "flag-tax-roth", "Roth IRA / 401(k)",
                d.get("roth_balance", 200_000), 0, 50_000_000, 10_000)
    spending = _num(st, "flag-tax-spending", "Spending each year (after tax)",
                    d.get("annual_spending", 60_000), 1_000, 1_000_000)
    ss = _num(st, "flag-tax-ss", "Social Security each year",
              d.get("ss_income", 42_000), 0, 500_000)
    other = _num(st, "flag-tax-other", "Pension / other ordinary income",
                 d.get("other_income", 12_000), 0, 500_000)
    age = int(_num(st, "flag-tax-age", "Age", d.get("age", 67), 50, 95, 1))
    years = int(_num(st, "flag-tax-years", "Years", 25, 5, 50, 1))
    state = st.text_input("State code for state tax (blank = none)",
                          key="flag-tax-state").strip().upper() or None
    result = tax_withdrawal_lab(
        taxable, 0.6, traditional, roth, spending, ss, other, years,
        status="MFJ", ages=(age, age), state=state)
    st.line_chart({STRATEGY_LABELS[s]: r["balances"]
                   for s, r in result["by_strategy"].items()})
    st.table([{
        "Strategy": STRATEGY_LABELS[s],
        "Lifetime tax": _money(r["total_tax"]),
        "Medicare premiums (IRMAA)": _money(r["total_irmaa_premiums"]),
        "Converted to Roth": _money(r["total_converted"]),
        "Ending, after est. deferred tax":
            _money(r["ending_after_tax_estimate"]),
        "Falls short": (f"year {r['shortfall_year']}"
                        if r["shortfall_year"] else "no"),
    } for s, r in result["by_strategy"].items()])
    st.write(esc("Lowest tax + premiums here: "
                 + STRATEGY_LABELS[result["lowest_cost_strategy"]] + ". "
                 + result["assumptions"]))


def render_healthcare_longevity(defaults=None):
    import streamlit as st
    d = dict(defaults or {})
    st.subheader("Healthcare & Longevity Planner")
    st.caption("Hypothetical experiment — does not change your plan.")
    portfolio = _num(st, "flag-health-portfolio", "Portfolio",
                     d.get("starting_balance", 1_000_000), 1_000, 50_000_000,
                     10_000)
    spending = _num(st, "flag-health-spending",
                    "Spending each year (before healthcare)",
                    d.get("annual_spending", 70_000), 0, 1_000_000)
    income = _num(st, "flag-health-income", "Guaranteed income each year",
                  d.get("guaranteed_income", 54_000), 0, 500_000)
    age = int(_num(st, "flag-health-age", "Age", d.get("age", 67), 50, 90, 1))
    result = healthcare_longevity_planner(
        portfolio, age, age, spending, income)
    st.line_chart(_padded_series(
        {f"To age {end}": [r["balance"] for r in h["rows"]]
         for end, h in result["horizons"].items()}))
    st.table([{
        "Plan to age": str(end),
        "Premiums total": _money(h["total_premium"]),
        "Other care total": _money(h["total_other_care"]),
        "Long-term care scenario": _money(h["total_ltc"]),
        "Ending balance": _money(h["ending_balance"]),
        "Runs out": (f"age {h['depleted_age']}"
                     if h["depleted_age"] else "no"),
    } for end, h in result["horizons"].items()])
    st.write(esc(result["assumptions"]))


def render_resilience(defaults=None):
    import streamlit as st
    d = dict(defaults or {})
    st.subheader("Financial Resilience Analyzer")
    st.caption("Hypothetical experiment — does not change your plan.")
    portfolio = _num(st, "flag-res-portfolio", "Portfolio",
                     d.get("starting_balance", 1_000_000), 1_000, 50_000_000,
                     10_000)
    cash = _num(st, "flag-res-cash", "Cash reserves",
                d.get("cash_balance", 60_000), 0, 5_000_000, 5_000)
    spending = _num(st, "flag-res-spending", "Spending each year",
                    d.get("annual_spending", 70_000), 1_000, 1_000_000)
    income = _num(st, "flag-res-income", "Guaranteed income each year",
                  d.get("guaranteed_income", 54_000), 0, 500_000)
    shock = _num(st, "flag-res-shock", "One-time expense (year 5)",
                 75_000, 0, 2_000_000, 5_000)
    result = resilience_analyzer(portfolio, cash, spending, income,
                                 one_time_expense=shock)
    labels = {"baseline": "Baseline", "one-time-expense": "One-time expense",
              "asset-loss": "20% asset loss", "long-term-care": "Long-term care",
              "survivor": "Survivor"}
    st.line_chart({labels[s]: r["balances"]
                   for s, r in result["scenarios"].items()})
    st.table([{
        "Scenario": labels[s],
        "Ending balance": _money(r["ending_balance"]),
        "Versus baseline": _money(r["ending_vs_baseline"]),
        "Runs out": (f"year {r['depleted_year']}"
                     if r["depleted_year"] else "no"),
    } for s, r in result["scenarios"].items()])
    st.write(esc(
        f"Survivor income {_money(result['survivor_income'])} "
        f"({_money(result['income_lost_at_survivor'])} lost). "
        + result["assumptions"]))


FLAGSHIP_TAX_HEALTH = {
    "tax-withdrawal": render_tax_withdrawal_lab,
    "healthcare-longevity": render_healthcare_longevity,
    "resilience": render_resilience,
}
