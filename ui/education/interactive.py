"""Live calculators for lessons without a mapped exercise.

Each lesson's experiment inputs drive a small, labelled illustration:
sliders/inputs update metrics and a chart immediately. Formulas are
deliberately simple teaching arithmetic (stated in each note), not the
planner engine and not advice. Defaults seed from the user's entered
profile when available (hide-amounts disables seeding).
"""
from __future__ import annotations

from education.md import esc


def _m(v):
    return f"${v:,.0f}"


def _path(start, annual_out, rate, years):
    bal, out = float(start), [float(start)]
    for _ in range(int(years)):
        bal = max(0.0, (bal - annual_out) * (1 + rate))
        out.append(bal)
    return out


def _grow(start, rate, years):
    return [start * (1 + rate) ** y for y in range(int(years) + 1)]


# lesson_id -> compute(values) -> {metrics, series, note}
def _net_worth(v):
    assets = v["home_value"] + v["investable_assets"] + v["cash_savings"]
    nw = assets - v["total_debts"]
    return {"metrics": [("Net worth", _m(nw)),
                        ("Spendable without selling home",
                         _m(v["investable_assets"] + v["cash_savings"]))],
            "series": {"Assets": [assets], "Debts": [v["total_debts"]],
                       "Net worth": [nw]},
            "note": "Home equity is wealth, not spendable income."}


def _cash_flow(v):
    months = v["savings_balance"] / v["monthly_gap"] if v["monthly_gap"] else 0
    return {"metrics": [("Months the gap is covered", f"{months:,.0f}")],
            "series": {"Savings": [max(0.0, v["savings_balance"]
                                        - v["monthly_gap"] * m)
                                   for m in range(37)]},
            "note": "Net worth can be high while monthly cash flow is short."}


def _gross_net(v):
    tax = v["gross_income"] * v["effective_tax_rate"] / 100
    return {"metrics": [("Tax (illustrative)", _m(tax)),
                        ("Kept", _m(v["gross_income"] - tax))],
            "series": {"Gross": [v["gross_income"]],
                       "Kept": [v["gross_income"] - tax]},
            "note": "Effective rate = total tax ÷ total income."}


# Uniform Life Table divisors (IRS Pub. 590-B), ages 72-85.
_RMD_DIVISORS = {72: 27.4, 73: 26.5, 74: 25.5, 75: 24.6, 76: 23.7, 77: 22.9,
                 78: 22.0, 79: 21.1, 80: 20.2, 81: 19.4, 82: 18.5,
                 83: 17.7, 84: 16.8, 85: 16.0}


def _rmd(v):
    age = int(min(85, max(72, v["age"])))
    rmd = v["traditional_balance"] / _RMD_DIVISORS[age]
    return {"metrics": [("Required withdrawal", _m(rmd)),
                        ("Share of balance",
                         f"{100 / _RMD_DIVISORS[age]:.1f}%")],
            "series": {"RMD at each age": [
                v["traditional_balance"] / _RMD_DIVISORS[a]
                for a in range(72, 86)]},
            "note": "IRS Uniform Life Table divisor; balance held level "
                    "for illustration. Taxed as ordinary income."}


def _stocks_bonds_cash(v):
    total = v["stock_share"] + v["bond_share"] + v["cash_share"] or 1
    drop = 100_000 * (v["stock_share"] * -0.30 + v["bond_share"] * -0.05) / total
    return {"metrics": [("Stocks", f"{100*v['stock_share']/total:.0f}%"),
                        ("$100k in a bad year (−30% stocks, −5% bonds)",
                         _m(100_000 + drop))],
            "series": {"Stocks": [v["stock_share"]],
                       "Bonds": [v["bond_share"]], "Cash": [v["cash_share"]]},
            "note": "Cash cushions falls; it rarely keeps up with inflation."}


def _fees(v):
    g, f, y = v["gross_return"] / 100, v["expense_ratio"] / 100, v["years"]
    low = _grow(v["balance"], g - 0.001, y)
    high = _grow(v["balance"], g - f, y)
    return {"metrics": [("At 0.10% fee", _m(low[-1])),
                        (f"At {v['expense_ratio']:.2f}% fee", _m(high[-1])),
                        ("Cost of the higher fee", _m(low[-1] - high[-1]))],
            "series": {"0.10% fee": low, "Your fee": high},
            "note": "Same return before fees; only the fee differs."}


def _inflation_assumptions(v):
    real = (1 + v["nominal_return"] / 100) / (1 + v["inflation_rate"] / 100) - 1
    return {"metrics": [("Real return", f"{real:.1%}"),
                        ("$100k purchasing power at end",
                         _m(100_000 * (1 + real) ** v["years"]))],
            "series": {"Nominal": _grow(100_000, v["nominal_return"] / 100,
                                        v["years"]),
                       "Purchasing power": _grow(100_000, real, v["years"])},
            "note": "Plans live or die on the real (after-inflation) return."}


def _withdrawal_methods(v):
    years = 30
    fixed = _path(v["starting_balance"], v["initial_withdrawal"], 0.04, years)
    pct, bal = [], v["starting_balance"]
    rate = v["initial_withdrawal"] / v["starting_balance"]
    for _ in range(years + 1):
        pct.append(bal)
        bal = max(0.0, bal * (1 - rate) * 1.04)
    return {"metrics": [("Fixed amount ends at", _m(fixed[-1])),
                        ("% of balance ends at", _m(pct[-1]))],
            "series": {"Fixed amount": fixed, "% of balance": pct},
            "note": "Illustrative 4% real return. Fixed amounts risk "
                    "depletion; percentages cut spending after falls."}


def _guardrails(v):
    spend = v["starting_balance"] * v["initial_rate"] / 100
    lo = v["initial_rate"] * (1 - v["guardrail_width"] / 100)
    hi = v["initial_rate"] * (1 + v["guardrail_width"] / 100)
    return {"metrics": [("Starting spending", _m(spend)),
                        ("Cut spending if rate passes", f"{hi:.1f}%"),
                        ("Raise spending if rate falls below", f"{lo:.1f}%"),
                        ("Adjustment size",
                         _m(spend * v["adjustment_size"] / 100))],
            "series": {"Spending": [spend,
                                    spend * (1 - v["adjustment_size"] / 100),
                                    spend * (1 + v["adjustment_size"] / 100)]},
            "note": "Small, pre-set adjustments instead of rigid spending."}


def _cash_reserve(v):
    reserve = v["annual_withdrawal"] * v["reserve_years"]
    return {"metrics": [("Cash reserve", _m(reserve)),
                        ("Drag vs 5% invested, per year",
                         _m(reserve * (0.05 - v["cash_return"] / 100)))],
            "series": {"Reserve": [reserve]},
            "note": "Reserve buys time in a downturn; idle cash has a cost."}


def _volatility(v):
    mu, sd = v["expected_return_pct"] / 100, v["volatility_pct"] / 100
    return {"metrics": [("Typical year range",
                         f"{mu - sd:.0%} to {mu + sd:.0%}"),
                        ("Bad year (−2 SD) on balance",
                         _m(v["starting_balance"] * (1 + mu - 2 * sd)))],
            "series": {"Expected path": _grow(v["starting_balance"], mu,
                                              v["years"]),
                       "One SD below": _grow(v["starting_balance"], mu - sd,
                                             v["years"])},
            "note": "Volatility is the spread of outcomes, not just loss."}


def _longevity(v):
    for rate in (0.0, 0.02, 0.04):
        pass
    series = {f"{int(r*100)}% real return": _path(
        v["starting_balance"], v["annual_withdrawal"], r,
        v["retirement_years"]) for r in (0.0, 0.02, 0.04)}
    return {"metrics": [(k, _m(s[-1])) for k, s in series.items()],
            "series": series,
            "note": "Longer retirements need lower withdrawals or more return."}


def _success_rate(v):
    rate = v["annual_spending"] / 1_000_000
    real = (1 + v["expected_return_pct"] / 100) / (1 + v["inflation_pct"] / 100) - 1
    return {"metrics": [("Withdrawal rate on $1M", f"{rate:.1%}"),
                        ("Real return assumed", f"{real:.1%}"),
                        ("Stock share", f"{v['stock_pct']:.0f}%")],
            "series": {"Smooth path (not a probability)":
                       _path(1_000_000, v["annual_spending"], real,
                             v["retirement_years"])},
            "note": "A success rate is the share of modelled scenarios that "
                    "last — not a guarantee. Volatility widens the spread."}


def _stress(v):
    base = (1 + v["expected_return_pct"] / 100) / (1 + v["inflation_pct"] / 100) - 1
    series = {"Assumptions hold": _path(1_000_000, v["annual_spending"],
                                        base, v["retirement_years"]),
              "Return 2 pts lower": _path(1_000_000, v["annual_spending"],
                                          base - 0.02, v["retirement_years"]),
              "Inflation 2 pts higher": _path(
                  1_000_000, v["annual_spending"],
                  (1 + v["expected_return_pct"] / 100)
                  / (1.02 + v["inflation_pct"] / 100) - 1,
                  v["retirement_years"])}
    return {"metrics": [(k, _m(s[-1])) for k, s in series.items()],
            "series": series,
            "note": "Stress-test assumptions, not just markets."}


def _account_tax(v):
    amt = v["withdrawal_amount"]
    trad = amt * v["marginal_rate_pct"] / 100
    gain = amt * (1 - v["cost_basis_pct"] / 100)
    brok = gain * v["capital_gains_rate_pct"] / 100
    return {"metrics": [("Traditional: tax", _m(trad)),
                        ("Brokerage: tax", _m(brok)), ("Roth: tax", "$0")],
            "series": {"Traditional kept": [amt - trad],
                       "Brokerage kept": [amt - brok], "Roth kept": [amt]},
            "note": "Same withdrawal, different tax. Roth qualified "
                    "withdrawals are tax-free."}


def _income_types(v):
    gain_share = 1 - v["cost_basis_pct"] / 100
    gross_up = v["amount_needed"] / max(
        0.01, 1 - gain_share * v["marginal_rate_pct"] / 100)
    return {"metrics": [("Sell this much brokerage", _m(gross_up)),
                        ("Tax on the gain", _m(gross_up - v["amount_needed"]))],
            "series": {"Needed": [v["amount_needed"]], "Sell": [gross_up]},
            "note": "Only the gain portion is taxed; basis returns tax-free. "
                    "Illustrative rate applied to the gain."}


def _brackets(v):
    # 2026 MFJ ordinary brackets (approx. thresholds, taxable income).
    brackets = [(0, .10), (24800, .12), (100800, .22), (211100, .24),
                (403550, .32), (512450, .35), (768700, .37)]

    def tax(income):
        total = 0.0
        for i, (floor, rate) in enumerate(brackets):
            top = brackets[i + 1][0] if i + 1 < len(brackets) else income
            total += max(0.0, min(income, top) - floor) * rate
        return total

    base, extra = v["base_income"], v["extra_income"]
    inc = tax(base + extra) - tax(base)
    return {"metrics": [("Tax on the extra income", _m(inc)),
                        ("Rate on that slice",
                         f"{inc / extra:.0%}" if extra else "—"),
                        ("Effective rate overall",
                         f"{tax(base + extra) / (base + extra):.1%}"
                         if base + extra else "—")],
            "series": {"Tax at income": [tax(x) for x in
                                         range(0, 400001, 50000)]},
            "note": "Marginal = rate on the next dollar. Illustrative "
                    "2026 married-joint brackets on taxable income."}


def _interaction(v):
    ss_taxable = min(0.85 * v["social_security_income"],
                     0.85 * max(0.0, v["extra_ordinary_income"]
                                + v["investment_income"]))
    return {"metrics": [("Social Security pulled into tax (up to)",
                         _m(ss_taxable)),
                        ("RMD at 73 on balance",
                         _m(v["traditional_balance"] / 26.5))],
            "series": {"Extra income": [v["extra_ordinary_income"]],
                       "SS taxed": [ss_taxable]},
            "note": "Extra income can tax more of Social Security and lift "
                    "Medicare premiums (IRMAA) two years later."}


def _roth_conversion(v):
    converted = v["annual_conversion"] * v["conversion_years"]
    return {"metrics": [("Total converted", _m(converted)),
                        ("Traditional left",
                         _m(max(0.0, v["traditional_balance"] - converted))),
                        ("Years of spending covered",
                         f"{converted / v['annual_spending']:.1f}"
                         if v["annual_spending"] else "—")],
            "series": {"Traditional": [max(0.0, v["traditional_balance"]
                                           - v["annual_conversion"] * y)
                                       for y in range(int(v["conversion_years"]) + 1)]},
            "note": "Convert in low-income years; tax is due each year. "
                    "Growth ignored for illustration."}


def _ss_works(v):
    factor = {62: .70, 63: .75, 64: .80, 65: .867, 66: .933, 67: 1.0,
              68: 1.08, 69: 1.16, 70: 1.24}[int(min(70, max(62, v["claiming_age"])))]
    monthly = v["full_benefit_monthly"] * factor
    return {"metrics": [("Monthly benefit", _m(monthly)),
                        ("Annual", _m(monthly * 12))],
            "series": {"Monthly by claiming age": [
                v["full_benefit_monthly"] * f
                for f in (.70, .75, .80, .867, .933, 1.0, 1.08, 1.16, 1.24)]},
            "note": "Full retirement age 67 illustration; 35 years of "
                    "earnings set the base benefit."}


def _claiming(v):
    factors = {62: .70, 67: 1.0, 70: 1.24}
    series = {}
    for age, f in factors.items():
        annual = v["full_benefit_monthly"] * f * 12
        series[f"Claim at {age}"] = [
            annual * max(0, y - age) for y in range(62, int(v["life_expectancy_age"]) + 1)]
    chosen = v["full_benefit_monthly"] * {62: .70, 63: .75, 64: .80, 65: .867,
                                          66: .933, 67: 1.0, 68: 1.08,
                                          69: 1.16, 70: 1.24}[
        int(min(70, max(62, v["claiming_age"])))] * 12
    return {"metrics": [("Your claiming age: annual benefit", _m(chosen)),
                        ("Share of spending",
                         f"{chosen / v['annual_spending']:.0%}"
                         if v["annual_spending"] else "—")],
            "series": series,
            "note": "Cumulative benefits by age; ignores taxes, investment "
                    "returns, and survivor value."}


def _spousal(v):
    survivor = max(v["higher_benefit_monthly"], v["lower_benefit_monthly"])
    both = v["higher_benefit_monthly"] + v["lower_benefit_monthly"]
    return {"metrics": [("Both alive, monthly", _m(both)),
                        ("Survivor, monthly", _m(survivor)),
                        ("Income lost", _m(both - survivor))],
            "series": {"Both alive": [both * 12], "Survivor": [survivor * 12]},
            "note": "The smaller benefit stops; the survivor keeps the larger."}


def _pension(v):
    survivor = v["pension_monthly"] * v["survivor_pct"] / 100
    real20 = v["pension_monthly"] * ((1 + v["pension_cola_pct"] / 100)
                                     / (1 + v["inflation_pct"] / 100)) ** 20
    return {"metrics": [("Survivor monthly", _m(survivor)),
                        ("Purchasing power in 20 years", _m(real20))],
            "series": {"Purchasing power": [
                v["pension_monthly"] * ((1 + v["pension_cola_pct"] / 100)
                                        / (1 + v["inflation_pct"] / 100)) ** y
                for y in range(31)]},
            "note": "Without a COLA, inflation shrinks a fixed pension."}


def _medicare_ab(v):
    annual = v["part_b_premium_monthly"] * 12 + v["outpatient_costs"] * 0.2 \
        + v["hospital_stays"] * 1600
    return {"metrics": [("Illustrative annual cost", _m(annual))],
            "series": {"Premiums": [v["part_b_premium_monthly"] * 12],
                       "Cost-sharing": [annual - v["part_b_premium_monthly"] * 12]},
            "note": "Part B premium + 20% outpatient coinsurance + hospital "
                    "deductible per stay (illustrative). No out-of-pocket cap "
                    "in Original Medicare."}


def _medigap(v):
    medigap = v["medigap_premium_monthly"] * 12
    adv = v["advantage_premium_monthly"] * 12 + min(
        6000, v["annual_care_costs"] * 0.2 + v["annual_drug_costs"] * 0.25)
    return {"metrics": [("Original + Medigap premiums", _m(medigap)),
                        ("Advantage premium + cost-sharing", _m(adv))],
            "series": {"Medigap route": [medigap], "Advantage route": [adv]},
            "note": "Illustrative cost-sharing; Advantage has an annual "
                    "out-of-pocket maximum, networks vary."}


def _healthcare_irmaa(v):
    total = v["monthly_premiums"] * 12 + v["annual_cost_sharing"] \
        + v["uncovered_care"]
    return {"metrics": [("Annual healthcare budget", _m(total)),
                        ("Monthly", _m(total / 12))],
            "series": {"Premiums": [v["monthly_premiums"] * 12],
                       "Cost-sharing": [v["annual_cost_sharing"]],
                       "Uncovered": [v["uncovered_care"]]},
            "note": "Higher MAGI two years prior raises Part B/D premiums "
                    "(IRMAA tiers). Budget all three buckets."}


def _ltc(v):
    health20 = v["annual_healthcare_spending"] * (
        1 + v["healthcare_inflation_pct"] / 100) ** 20
    ltc = v["long_term_care_annual_cost"] * v["long_term_care_years"]
    return {"metrics": [("Healthcare at 85", _m(health20)),
                        ("Long-term care total", _m(ltc))],
            "series": {"Healthcare spending": [
                v["annual_healthcare_spending"]
                * (1 + v["healthcare_inflation_pct"] / 100) ** y
                for y in range(31)]},
            "note": "Medicare does not pay for long-term custodial care."}


def _shock(v):
    left = v["cash_reserve"] - v["shock_expense"]
    return {"metrics": [("Reserve after the shock", _m(left)),
                        ("Years from shock to plan end",
                         f"{max(0, v['plan_to_age'] - v['shock_age']):.0f}")],
            "series": {"Reserve": [v["cash_reserve"]], "After shock": [left]},
            "note": "A reserve turns a shock into an inconvenience, not "
                    "forced selling."}


def _downturn_housing(v):
    after = v["portfolio_balance"] * (1 - v["downturn_pct"] / 100)
    equity = v["home_value"] - v["mortgage_balance"]
    return {"metrics": [("Portfolio after downturn", _m(after)),
                        ("Home equity", _m(equity)),
                        ("Cash years of spending", f"{v['cash_reserve_years']:.0f}")],
            "series": {"Before": [v["portfolio_balance"]], "After": [after]},
            "note": "Cash years let equities recover; home equity is a "
                    "last-resort backstop."}


def _survivor(v):
    both = (v["higher_benefit_monthly"] + v["lower_benefit_monthly"]
            + v["pension_monthly"]) * 12
    surv = (max(v["higher_benefit_monthly"], v["lower_benefit_monthly"])
            + v["pension_monthly"] * v["pension_survivor_pct"] / 100) * 12
    return {"metrics": [("Household income, both alive", _m(both)),
                        ("Survivor income", _m(surv)),
                        ("Gap vs spending", _m(v["annual_spending"] - surv))],
            "series": {"Both alive": [both], "Survivor": [surv],
                       "Spending": [v["annual_spending"]]},
            "note": "Income falls more than spending; survivor files single."}


def _inherited(v):
    annual = v["inherited_ira_balance"] / max(1, v["distribution_years"])
    tax = annual * v["heir_marginal_rate_pct"] / 100
    return {"metrics": [("Withdrawal per year (level)", _m(annual)),
                        ("Tax per year at that rate", _m(tax))],
            "series": {"Balance": [max(0.0, v["inherited_ira_balance"]
                                        - annual * y)
                                   for y in range(int(v["distribution_years"]) + 1)]},
            "note": "Most non-spouse heirs must empty inherited IRAs in "
                    "10 years; spreading can soften the tax spike."}


COMPUTE = {
    "net-worth-balance-sheet": _net_worth,
    "cash-flow-vs-net-worth": _cash_flow,
    "gross-net-fixed-variable": _gross_net,
    "required-minimum-distributions": _rmd,
    "stocks-bonds-cash": _stocks_bonds_cash,
    "funds-etfs-index-fees": _fees,
    "inflation-assumptions-in-projections": _inflation_assumptions,
    "withdrawal-methods-compared": _withdrawal_methods,
    "dynamic-spending-guardrails": _guardrails,
    "cash-reserves-and-withdrawal-ordering": _cash_reserve,
    "averages-volatility-standard-deviation": _volatility,
    "sequence-and-longevity-risk": _longevity,
    "monte-carlo-success-rates": _success_rate,
    "stress-testing-assumptions-limits": _stress,
    "account-tax-treatment": _account_tax,
    "income-types-gains-dividends": _income_types,
    "marginal-effective-brackets": _brackets,
    "rmds-social-security-niit-irmaa": _interaction,
    "roth-conversions-withdrawal-ordering": _roth_conversion,
    "how-social-security-works": _ss_works,
    "claiming-early-versus-late": _claiming,
    "spousal-and-survivor-benefits": _spousal,
    "pensions-and-guaranteed-income": _pension,
    "medicare-parts-a-and-b": _medicare_ab,
    "part-d-advantage-medigap": _medigap,
    "healthcare-costs-and-irmaa": _healthcare_irmaa,
    "healthcare-inflation-and-long-term-care": _ltc,
    "longevity-and-unexpected-expenses": _shock,
    "downturns-and-housing-changes": _downturn_housing,
    "survivor-finances-and-long-term-care": _survivor,
    "beneficiaries-estate-inherited-accounts": _inherited,
}

# Profile seed keys -> experiment input names.
_SEED_ALIASES = {
    "starting_balance": ("starting_balance", "portfolio_value",
                         "portfolio_balance", "balance",
                         "investable_assets", "traditional_balance"),
    "annual_spending": ("annual_spending", "annual_expenses",
                        "essential_spending"),
    "annual_withdrawal": ("annual_withdrawal", "initial_withdrawal",
                          "first_year_withdrawal"),
    "social_security": ("social_security",),
    "pension": ("pension",),
}

_SLIDER_HINTS = ("pct", "rate", "share", "years", "age", "return",
                 "inflation", "volatility", "width", "size", "decline",
                 "stays")


def compute(lesson_id, values):
    fn = COMPUTE.get(lesson_id)
    if fn is None:
        raise ValueError(f"no interactive calculator for {lesson_id!r}")
    return fn({k: float(v) for k, v in values.items()})


def seeded_defaults(st, lesson_id, inputs):
    """Defaults from the entered profile, or content defaults.

    Hide-amounts / no profile -> content defaults (exercise_defaults
    is None). exercise_defaults is the single seed source: planner
    overrides plus Money check-up fallback, with field-name aliases.
    """
    defaults = {f["name"]: float(f.get("default", 0)) for f in inputs}
    try:
        from education.profile_context import exercise_defaults
        seed = exercise_defaults(st.session_state)
    except Exception:
        seed = None
    if seed:
        for name in defaults:
            if isinstance(seed.get(name), int | float) and seed[name]:
                defaults[name] = float(seed[name])
        for seed_key, names in _SEED_ALIASES.items():
            if seed.get(seed_key):
                for name in names:
                    if name in defaults:
                        defaults[name] = float(seed[seed_key])
    return defaults


def render_interactive(st, lesson, experiment):
    """Sliders/inputs + live metrics/chart for an unmapped lesson."""
    inputs = experiment.get("inputs", [])
    if lesson.get("id") not in COMPUTE or not inputs:
        return False
    defaults = seeded_defaults(st, lesson["id"], inputs)
    values = {}
    for field in inputs:
        name, label = field["name"], field.get("label", field["name"])
        lo = float(field["minimum"]) if field.get("minimum") is not None else None
        hi = float(field["maximum"]) if field.get("maximum") is not None else None
        default = defaults[name]
        if lo is not None and hi is not None:
            default = min(hi, max(lo, default))
        key = f"exp-{lesson['id']}-{name}"
        # A widget created on the generic example must follow the profile
        # when it is loaded/entered later (unless the visitor edited it).
        try:
            from education.profile_context import sync_seeded_widget
            default = sync_seeded_widget(st.session_state, key, default)
        except Exception:
            pass
        if any(h in name for h in _SLIDER_HINTS) and lo is not None and hi is not None:
            values[name] = st.slider(label, lo, hi, default, key=key)
        else:
            values[name] = st.number_input(
                label, min_value=lo, max_value=hi, value=default,
                step=1000.0 if default >= 1000 else 1.0, key=key)
    result = compute(lesson["id"], values)
    cols = st.columns(min(3, len(result["metrics"])))
    for col, (label, value) in zip(cols, result["metrics"]):
        col.metric(label, value)
    series = result.get("series") or {}
    if series and max(len(s) for s in series.values()) > 1:
        st.line_chart(series)
    elif series:
        st.bar_chart({k: s[0] for k, s in series.items()})
    if result.get("note"):
        st.caption(esc(result["note"]))
    return True
