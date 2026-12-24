"""Derived quantities computed from user_overrides.

All functions are pure: they take the overrides dict and return a number or
dict. They do NOT mutate state, write to session_state, or call Streamlit.
"""
from __future__ import annotations

from typing import Dict
from utils.coerce import safe_int, safe_float, as_fraction

from retirement_sim import config as cfg


def _pension_now(overrides: dict, prefix: str, age: int):
    """(gross, taxable) pension this year from the sidebar inputs: $0 before
    the start age, then the monthly amount grown at its COLA relative to
    inflation (the engine's rule, cfg.pension_by_person)."""
    monthly = max(0, safe_int(overrides.get(f"{prefix}_PENSION_MONTHLY", 0), 0))
    start = safe_int(overrides.get(f"{prefix}_PENSION_START_AGE", 65), 65)
    if monthly <= 0 or age < start:
        return 0.0, 0.0
    cola = as_fraction(overrides.get(f"{prefix}_PENSION_COLA_PCT", 0.0), 0.0)
    infl = float(cfg.INFLATION_RATES.get("general", 0.0) or 0.0)
    gross = monthly * 12.0 * ((1.0 + cola) / (1.0 + infl)) ** (age - start)
    taxable_pct = as_fraction(overrides.get(f"{prefix}_PENSION_TAXABLE_PCT", 1.0), 1.0)
    return gross, gross * max(0.0, min(1.0, taxable_pct))


def _ss_now(overrides: dict, your_age: int, partner_age: int, partner: bool,
            status: str, your_wages: float, partner_wages: float):
    """(your, partner) Social Security received this year from the sidebar
    inputs, after the earnings test on each person's own wages: own
    benefits at each person's FRA (birth year implied by age) and claim
    age, plus the married spousal top-up once both have claimed, reduced
    from the age it starts. The engine's rule
    (cfg.social_security_components_by_person +
    account_simulation.social_security_for_year) read from overrides
    instead of config globals, which this module must not mutate. The
    sidebar tax/income figures used to omit claimed benefits entirely,
    unlike pensions."""
    if not overrides.get("INCLUDE_SOCIAL_SECURITY", True):
        return 0.0, 0.0
    claim = cfg._clamp_claim_age(safe_int(overrides.get("SS_CLAIM_AGE", 67), 67))
    partner_claim = cfg._clamp_claim_age(
        safe_int(overrides.get("PARTNER_SS_CLAIM_AGE") or claim, int(claim)))
    pia_you = max(0, safe_int(overrides.get("YOUR_SS_MONTHLY_FRA", 2_000), 2_000))
    pia_partner = (max(0, safe_int(overrides.get("PARTNER_SS_MONTHLY_FRA", 1_800), 1_800))
                   if partner else 0)
    fra_you = cfg.ss_fra_for_birth_year(cfg.CURRENT_YEAR - your_age)
    fra_partner = cfg.ss_fra_for_birth_year(cfg.CURRENT_YEAR - partner_age)
    you = (pia_you * cfg.ss_claim_factor(claim, fra_you) * 12
           if your_age >= claim else 0.0)
    them = (pia_partner * cfg.ss_claim_factor(partner_claim, fra_partner) * 12
            if partner and partner_age >= partner_claim else 0.0)
    if (partner and status == cfg._FILING_MFJ
            and overrides.get("MODEL_SPOUSAL_SS_BENEFIT", True)
            and your_age >= claim and partner_age >= partner_claim):
        gap = your_age - partner_age
        them += 12 * max(0.0, 0.5 * pia_you - pia_partner) * cfg.ss_spousal_factor(
            max(partner_claim, claim - gap), fra_partner)
        you += 12 * max(0.0, 0.5 * pia_partner - pia_you) * cfg.ss_spousal_factor(
            max(claim, partner_claim + gap), fra_you)
    if cfg.CURRENT_YEAR >= safe_int(overrides.get("SS_PAYABLE_FROM_YEAR", 2033), 2033):
        cut = max(0.0, min(1.0, as_fraction(
            overrides.get("SS_PAYABLE_FRACTION", 1.0), 1.0)))
        you, them = you * cut, them * cut
    if overrides.get("SS_EARNINGS_TEST_ENABLED", True):
        you -= cfg.ss_earnings_test_withholding(you, your_wages, your_age, fra=fra_you)
        them -= cfg.ss_earnings_test_withholding(
            them, partner_wages, partner_age, fra=fra_partner)
    return you, them


def compute_total_income(overrides: dict) -> int:
    """Return household gross annual income (today's $) from the income breakdown.

    Sum of YOUR_BASE_SALARY + YOUR_BONUS_AMOUNT + YOUR_RSU_AMOUNT + YOUR_OTHER_INCOME
    + same partner fields. Falls back to HOUSEHOLD_INCOME_QUICK if breakdown missing.
    """
    keys = [
        "YOUR_BASE_SALARY", "YOUR_BONUS_AMOUNT", "YOUR_RSU_AMOUNT", "YOUR_OTHER_INCOME",
        "PARTNER_BASE_SALARY", "PARTNER_BONUS_AMOUNT", "PARTNER_RSU_AMOUNT", "PARTNER_OTHER_INCOME",
    ]
    total = sum(safe_int(overrides.get(k, 0), 0) for k in keys)
    your_age = safe_int(overrides.get("YOUR_AGE", 30), 30)
    partner_age = safe_int(overrides.get("PARTNER_AGE", 0), 0)
    total += int(round(_pension_now(overrides, "YOUR", your_age)[0]))
    if partner_age > 0:
        total += int(round(_pension_now(overrides, "PARTNER", partner_age)[0]))
    # Social Security actually received this year (claimed, after the
    # earnings test), like the pension above.
    _wages = lambda prefix: sum(  # noqa: E731
        max(0, safe_int(overrides.get(f"{prefix}_{k}", 0), 0))
        for k in ("BASE_SALARY", "BONUS_AMOUNT", "RSU_AMOUNT"))
    _status = cfg.normalize_filing_status(
        "MFJ" if overrides.get("FILING_STATUS") is None
        else overrides.get("FILING_STATUS"))
    ss_you, ss_partner = _ss_now(overrides, your_age, partner_age,
                                 partner_age > 0, _status,
                                 _wages("YOUR"), _wages("PARTNER"))
    total += int(round(ss_you + ss_partner))
    if total == 0:
        # Backwards-compat fallback
        total = safe_int(overrides.get("HOUSEHOLD_INCOME_QUICK", 0), 0)
    return total


def _working_tax_inputs(overrides: dict, pretax_savings: bool = True) -> dict:
    """Keyword arguments for cfg.working_year_taxes from the sidebar inputs.

    Missing keys count as 0 / not set, like the rest of this module. A partner
    is present when PARTNER_AGE > 0 (or, without an age, when they have income).
    Deferrals are capped at this year's IRS limits, as the simulation caps them.
    """
    from retirement_sim import config as cfg

    def _sum(keys):
        return sum(max(0, safe_int(overrides.get(k, 0), 0)) for k in keys)

    your_wages = _sum(("YOUR_BASE_SALARY", "YOUR_BONUS_AMOUNT", "YOUR_RSU_AMOUNT"))
    partner_wages = _sum(("PARTNER_BASE_SALARY", "PARTNER_BONUS_AMOUNT", "PARTNER_RSU_AMOUNT"))
    your_other = _sum(("YOUR_OTHER_INCOME",))
    partner_other = _sum(("PARTNER_OTHER_INCOME",))
    if your_wages + partner_wages + your_other + partner_other == 0:
        # Only a quick household figure: it stands in for one salary.
        your_wages = max(0, safe_int(overrides.get("HOUSEHOLD_INCOME_QUICK", 0), 0))

    your_age = safe_int(overrides.get("YOUR_AGE", 30), 30)
    if "PARTNER_AGE" in overrides:
        partner_age = safe_int(overrides.get("PARTNER_AGE", 0), 0)
        partner = partner_age > 0
    else:
        partner = (partner_wages + partner_other) > 0
        partner_age = your_age if partner else 0

    raw_status = overrides.get("FILING_STATUS")
    status = cfg.normalize_filing_status("MFJ" if raw_status is None else raw_status)

    k401 = hsa = p401 = 0.0
    if pretax_savings:
        year = cfg.CURRENT_YEAR
        k401 = min(max(0, safe_int(overrides.get("YOUR_401K_CONTRIBUTION", 0), 0)),
                   cfg.get_401k_limit(your_age, year))
        hsa = min(max(0, safe_int(overrides.get("YOUR_HSA_CONTRIBUTION", 0), 0)),
                  hsa_employee_limit(overrides, your_age,
                                     family=partner or bool(cfg.children_in(overrides))))
        if partner:
            p401 = min(max(0, safe_int(overrides.get("PARTNER_401K_CONTRIBUTION", 0), 0)),
                       cfg.get_401k_limit(partner_age, year))
        # A high earner's catch-up is Roth (after tax), as in the simulation;
        # this year's pay stands in for last year's.
        k401 -= cfg.roth_catchup_amount(k401, your_age, year, your_wages)
        p401 -= cfg.roth_catchup_amount(p401, partner_age, year, partner_wages)

    # Taxable Social Security claimed this year, per return (the
    # provisional-income rule against each return's other AGI, pensions
    # included), as the engine's working-year cash flow computes it.
    your_pension_taxable = _pension_now(overrides, "YOUR", your_age)[1]
    partner_pension_taxable = (_pension_now(overrides, "PARTNER", partner_age)[1]
                               if partner else 0.0)
    ss_you, ss_partner = _ss_now(overrides, your_age, partner_age, partner,
                                 status, your_wages, partner_wages)
    if cfg.files_two_returns(status, partner):
        ss_taxable_you = cfg.calculate_taxable_social_security(
            ss_you, your_wages - k401 - hsa + your_other + your_pension_taxable,
            status=cfg.return_status("you", status, partner))
        ss_taxable_partner = cfg.calculate_taxable_social_security(
            ss_partner,
            partner_wages - p401 + partner_other + partner_pension_taxable,
            status=cfg.return_status("partner", status, partner))
    else:
        joint_taxable = cfg.calculate_taxable_social_security(
            ss_you + ss_partner,
            your_wages + partner_wages - k401 - p401 - hsa
            + your_other + partner_other
            + your_pension_taxable + partner_pension_taxable,
            status=status)
        ss_total = ss_you + ss_partner
        ss_taxable_you = joint_taxable * ss_you / ss_total if ss_total > 0 else 0.0
        ss_taxable_partner = joint_taxable - ss_taxable_you

    # Student loan interest deduction, this year's interest on the plan's
    # student loans (the simulation's rule, cfg.student_loan_deduction_amount).
    deduction = 0.0
    if overrides.get("DEBTS"):
        from retirement_sim import debts as debt_math
        by_year = debt_math.student_interest_by_year(
            overrides.get("DEBTS"), overrides.get("DEBT_EXTRA_MONTHLY", 0),
            overrides.get("DEBT_STRATEGY"))
        if by_year:
            two = cfg.files_two_returns(status, partner)
            magi = your_wages + your_other - k401 - hsa + ss_taxable_you
            if not two:
                magi += partner_wages + partner_other - p401 + ss_taxable_partner
            deduction = cfg.student_loan_deduction_amount(
                by_year[0], magi, cfg.return_status("you", status, partner) if two else status)

    return dict(
        your_wages=your_wages, partner_wages=partner_wages,
        your_other=your_other, partner_other=partner_other,
        your_pension=your_pension_taxable,
        partner_pension=partner_pension_taxable,
        your_ss_taxable=ss_taxable_you,
        partner_ss_taxable=ss_taxable_partner,
        your_401k=k401, partner_401k=p401, your_hsa=hsa, your_deduction=deduction,
        your_hsa_employer=hsa_employer(overrides, your_age, partner or bool(cfg.children_in(overrides)))
        if pretax_savings else 0.0,
        your_age=your_age, partner_age=partner_age, status=status, partner=partner,
        state=overrides.get("STATE_CHOICE", "CA"),
        flat_rate=as_fraction(overrides.get("YOUR_MARGINAL_TAX_RATE", 0.05), 0.05),
        # The child tax credit counts the children under 17 THIS plan has today.
        children_under_17=cfg.children_under_17(0, cfg.children_in(overrides)),
    )


def compute_taxes(overrides: dict, pretax_savings: bool = True) -> Dict[str, float]:
    """Return a dict with federal, state, fica, total, effective_rate.

    This year's tax on the household's pay, from the SAME function the
    simulation uses for every working year (cfg.working_year_taxes): federal
    brackets and standard deduction by filing status (two returns for an
    unmarried couple), the chosen state's table (STATE_CHOICE; "Other" = flat
    YOUR_MARGINAL_TAX_RATE above the federal standard deduction), and FICA per
    earner with the Social Security wage base and the Additional Medicare Tax.
    "state" includes state payroll tax (California SDI).

    ``pretax_savings`` (default True) lowers taxable income by the 401(k)/HSA
    contributions in ``overrides``, as the simulation does. (savings_budget
    works out those contributions and this tax together.)
    """
    income = compute_total_income(overrides)
    if income <= 0:
        return {"federal": 0.0, "state": 0.0, "fica": 0.0, "total": 0.0, "effective_rate": 0.0}

    from retirement_sim import config as cfg

    t = cfg.working_year_taxes(**_working_tax_inputs(overrides, pretax_savings))
    total = t["federal"] + t["state"] + t["fica"]
    return {
        "federal": float(t["federal"]),
        "state": float(t["state"]),
        "fica": float(t["fica"]),
        "total": float(total),
        "effective_rate": float(total / income) if income > 0 else 0.0,
    }


def files_two_returns(overrides: dict) -> bool:
    """Whether the sidebar inputs describe an unmarried couple (two returns)."""
    from retirement_sim import config as cfg

    kw = _working_tax_inputs(overrides, pretax_savings=False)
    return cfg.files_two_returns(kw["status"], kw["partner"])


def children_at_home_now(overrides: dict) -> list:
    """The children living at home today: born already and not yet at their
    leaves-home age (the rule ``cfg.calculate_child_expenses`` applies at your
    current age)."""
    return [kid for kid in cfg.children_in(overrides)
            if 0 <= -kid["years_until_birth"] < kid["leaves_home_age"]]


def child_monthly_now(kid: dict) -> int:
    """What one child at home costs a month today: their monthly cost, plus their childcare
    while they are under ``cfg.CHILDCARE_END_AGE`` (same rule as ``cfg.calculate_child_expenses``)."""
    cost = safe_int(kid["monthly_cost"], 0)
    if -int(kid["years_until_birth"]) < cfg.CHILDCARE_END_AGE:
        cost += safe_int(kid.get("childcare_monthly", 0), 0)
    return cost


def debt_payments_this_year(overrides: dict) -> float:
    """What the debts (DEBTS, Debts section) cost this plan year: the minimums
    plus the extra each month, less any month after the last debt is gone.
    The simulation's first-year figure (cfg.debt_payment_for_age), which needs
    no inflation adjustment in year one."""
    from retirement_sim import debts as dm

    debts = overrides.get("DEBTS")
    if not debts:
        return 0.0
    plan = dm.amortize(debts, overrides.get("DEBT_EXTRA_MONTHLY", 0), overrides.get("DEBT_STRATEGY"))
    return float(sum(plan.payments[:12]))


def housing_parts(overrides: dict) -> tuple:
    """Today's housing as the plan counts it: (monthly payment, yearly carrying cost).

    The payment is the mortgage while the loan is active (a payment with no years left is a
    paid-off loan, like cfg.has_mortgage), else the rent of a renter. An owner with no loan
    still owes property tax and insurance: the yearly carrying cost, at the same rate and
    toggle as the engine (cfg.home_carrying_cost_annual), so this and the simulation agree.
    """
    mortgage = safe_int(overrides.get("MORTGAGE_MONTHLY", 0), 0)
    rent = safe_int(overrides.get("SPEND_RENT_MONTHLY", 0), 0)
    home_value = safe_int(overrides.get("HOME_VALUE", 0), 0)
    loan_active = mortgage > 0 and safe_int(overrides.get("MORTGAGE_YEARS_REMAINING", 0), 0) > 0
    payment = 0
    if loan_active:
        payment = mortgage
    elif mortgage <= 0 and home_value == 0 and rent > 0:
        payment = rent
    carrying = 0.0
    if not loan_active and home_value > 0 and bool(
            overrides.get("MODEL_HOME_CARRYING_COST_AFTER_PAYOFF", True)):
        pct = safe_float(overrides.get("HOME_CARRYING_COST_PCT",
                                       overrides.get("NEW_HOME_ESCROW_PCT", 0.0135)), 0.0135)
        carrying = home_value * max(0.0, pct)
    return payment, carrying


def compute_expenses_today(overrides: dict) -> int:
    """Sum of all monthly spending categories × 12 + housing (mortgage or rent) × 12.

    Categories from spending_inputs: utilities, food, transport, health, discretionary, other.
    Housing auto-derived from MORTGAGE_MONTHLY (only while MORTGAGE_YEARS_REMAINING > 0:
    a paid-off loan costs nothing, like cfg.has_mortgage), the owned-outright carrying
    cost, or SPEND_RENT_MONTHLY (if renting). Plus this year's debt payments
    (``debt_payments_this_year``).
    """
    cats = [
        "SPEND_UTILITIES_MONTHLY", "SPEND_FOOD_MONTHLY",
        "SPEND_TRANSPORT_MONTHLY", "SPEND_HEALTH_MONTHLY",
        "SPEND_DISCRETIONARY_MONTHLY", "SPEND_OTHER_MONTHLY",
    ]
    monthly = sum(safe_int(overrides.get(k, 0), 0) for k in cats)

    # Partner's personal monthly spending. Must be PARTNER_OTHER_MONTHLY, NOT
    # PARTNER_MONTHLY_SPENDING: config.py documents these as a deliberate
    # footgun pair -- only PARTNER_OTHER_MONTHLY feeds CURRENT_ANNUAL_EXPENSES /
    # granular_nonhousing_annual(), i.e. what the ENGINE actually spends.
    # PARTNER_MONTHLY_SPENDING is the separate savings-math knob. Using it here
    # made this helper disagree with the engine (on a real profile it showed a
    # few thousand dollars a year less than was simulated). The same
    # substitution was already fixed in sim_runner (finding #18d) but not here.
    # Falls back to the legacy key, then to the shared $1,500 default, so a
    # profile that only sets the old key still reads sensibly.
    _partner = overrides.get("PARTNER_OTHER_MONTHLY",
                             overrides.get("PARTNER_MONTHLY_SPENDING", 1_500))
    monthly += safe_int(_partner, 1_500)

    payment, carrying = housing_parts(overrides)
    monthly += payment

    # Children living at home today, each at their own monthly cost: the same
    # rule cfg.calculate_child_expenses applies at your current age. (This used
    # to count only the first child, even with two at home.)
    for kid in children_at_home_now(overrides):
        monthly += child_monthly_now(kid)

    annual = monthly * 12 + round(carrying)

    # Extra mortgage principal is REAL CASH the engine charges on top of the
    # scheduled payment (see cfg.EXTRA_MORTGAGE_PAYMENT_ANNUAL), so it belongs in
    # "what we spend this year". Added once, here, and only while a loan actually
    # exists this year (the schedule knows; a renter planning to buy has none
    # yet) -- the mortgage term above already contributes the scheduled payment,
    # so this cannot double-count it. Without this the sidebar total and
    # compute_disposable both ignored it, overstating investable surplus by the
    # prepayment amount.
    if extra_mortgage_for_age(overrides, safe_int(overrides.get("YOUR_AGE", 25), 25)) > 0:
        today = safe_int(overrides.get("YOUR_AGE", 25), 25)
        annual += mortgage_schedule(overrides, [today])["by_age"][today]["extra"]

    # Debt payments (minimums + extra) are spending in the simulation's year
    # too, so they count here: the Investments section's "Left to save" then
    # leaves them out, as the simulation's savings do. 0 with no debts.
    annual += round(debt_payments_this_year(overrides))

    return int(annual)


def compute_disposable(overrides: dict) -> int:
    """Income - taxes - expenses today (annual): what's left to save.

    The tax is the tax on the 401(k)/HSA amounts actually saved, as in the
    Taxes section and the simulation's first working year. See savings_budget.
    """
    return savings_budget(overrides)["disposable"]


# Pre-tax payroll savings: they lower this year's income tax (_working_tax_inputs).
PRETAX_KEYS = ("YOUR_401K_CONTRIBUTION", "YOUR_HSA_CONTRIBUTION", "PARTNER_401K_CONTRIBUTION")

COLLEGE_529_LABEL = "529 college savings"
AFTER_TAX_401K_LABEL = "After-tax 401(k) → Roth"


def college_saving_this_year(overrides: dict) -> float:
    """This year's 529 saving across the children, as the simulation has it
    (cfg.calculate_529_contribution at your current age): each child's college
    target spread evenly from birth until COLLEGE_START_AGE."""
    start = safe_int(overrides.get("COLLEGE_START_AGE", cfg.COLLEGE_START_AGE),
                     cfg.COLLEGE_START_AGE)
    if start <= 0:
        return 0.0
    return float(sum(cfg.college_target(kid) / start for kid in cfg.children_in(overrides)
                     if 0 <= -cfg._child(kid, "years_until_birth") < start))


def after_tax_401k_this_year(overrides: dict, deferral: float) -> float:
    """This year's after-tax 401(k) -> Roth (mega backdoor), sized as the
    simulation sizes it (account_simulation.working_year_cashflow):
    YOUR_AFTER_TAX_401K_PCT of base pay, up to the total 401(k) limit left
    after your own ``deferral`` and the match it earns."""
    pct = as_fraction(overrides.get("YOUR_AFTER_TAX_401K_PCT", 0.0), 0.0)
    if pct <= 0:
        return 0.0
    age = safe_int(overrides.get("YOUR_AGE", 30), 30)
    year = cfg.CURRENT_YEAR
    base = max(0, safe_int(overrides.get("YOUR_BASE_SALARY", 0), 0))
    wages = base + sum(max(0, safe_int(overrides.get(k, 0), 0))
                       for k in ("YOUR_BONUS_AMOUNT", "YOUR_RSU_AMOUNT"))
    deferral = max(0.0, min(float(deferral), cfg.get_401k_limit(age, year), wages))
    match = min(deferral, base * as_fraction(overrides.get("YOUR_401K_MATCH_PCT", 0.0), 0.0))
    room = max(0.0, cfg.get_401k_total_limit(age, year) - deferral - match)
    return float(min(pct * base, room))


def savings_budget(overrides: dict, custom_pcts: Dict[str, float] = None) -> Dict[str, object]:
    """This year's income, tax, expenses and what's left to save.

    The tax is the tax on what's actually put into the 401(k)s and HSA, so it
    is the Taxes section's figure and the simulation's (cfg.working_year_taxes).
    Those amounts can depend on what's left: Auto-allocate fills the 401(k)s
    and HSA from it and Custom % takes shares of it, and pre-tax saving lowers
    the tax, which leaves more. So this solves
        left = income - tax(amounts(left)) - expenses
    in whole dollars, starting from the tax with no pre-tax saving. Each pass
    can only raise ``left`` (more pre-tax saving, less tax), by less than the
    change before it, so it settles in a few passes and gives the same answer
    on every rerun (it never feeds back across reruns).

    Amounts by SAVINGS_MODE: Auto-allocate -> auto_allocate_savings(left);
    Custom % with ``custom_pcts`` -> custom_pct_amounts(custom_pcts, left);
    otherwise the amounts already in ``overrides`` (they don't depend on left).

    ``set_aside``: this year's 529 saving and after-tax 401(k). The simulation
    pays them from take-home ahead of its brokerage sweep, so Auto-allocate's
    brokerage share is what's left after them -- never more than the
    simulation's own sweep (a larger brokerage figure would act as a floor
    the simulation has to fund by selling investments).

    Returns {"income", "taxes" (a compute_taxes dict), "expenses",
    "disposable" (int), "amounts", "set_aside" ({label: dollars})}.
    ``amounts`` are this year's contributions as the simulation makes them:
    in the two auto modes the brokerage keys are its sweep of everything left
    (not a floor to store -- see sec_savings._render_auto).
    """
    income = compute_total_income(overrides)
    expenses = compute_expenses_today(overrides)
    college = college_saving_this_year(overrides)
    mode = str(overrides.get("SAVINGS_MODE", AUTO_ALLOCATE_MODE))
    if mode == AUTO_ALLOCATE_MODE:
        def amounts_for(left: int) -> Dict[str, int]:
            # The set-aside comes off the budget before the accounts are filled, and
            # the after-tax 401(k) depends on the 401(k) deferral that leaves: settle
            # the two (a couple of passes; the deferral only falls as extra grows).
            amounts = auto_allocate_savings(left, overrides)
            for _ in range(4):
                extra = college + after_tax_401k_this_year(
                    overrides, amounts["YOUR_401K_CONTRIBUTION"])
                again = auto_allocate_savings(left, overrides, set_aside=extra)
                settled = again["YOUR_401K_CONTRIBUTION"] == amounts["YOUR_401K_CONTRIBUTION"]
                amounts = again
                if settled:
                    break
            return amounts
    elif mode == CUSTOM_PCT_MODE and custom_pcts is not None:
        def amounts_for(left: int) -> Dict[str, int]:
            return custom_pct_amounts(custom_pcts, left, overrides)
    else:
        fixed = {k: max(0, safe_int(overrides.get(k, 0), 0)) for k in PRETAX_KEYS}

        def amounts_for(left: int) -> Dict[str, int]:
            return fixed

    def solve(amounts: Dict[str, int]):
        taxes = compute_taxes({**overrides, **{k: amounts.get(k, 0) for k in PRETAX_KEYS}})
        return taxes, int(max(0.0, income - taxes["total"] - expenses))

    amounts: Dict[str, int] = {}
    taxes, left = solve(amounts)
    for _ in range(200):
        amounts = amounts_for(left)
        taxes, new_left = solve(amounts)
        if new_left == left:
            break
        left = new_left
    deferral = amounts.get("YOUR_401K_CONTRIBUTION", overrides.get("YOUR_401K_CONTRIBUTION", 0))
    set_aside = {COLLEGE_529_LABEL: college,
                 AFTER_TAX_401K_LABEL: after_tax_401k_this_year(overrides, safe_int(deferral, 0))}
    set_aside = {k: v for k, v in set_aside.items() if v > 0}
    if mode == KEEP_AMOUNTS_MODE:
        # Your amounts stay; the simulation invests the rest in the brokerage.
        kept = {k: max(0, safe_int(overrides.get(k, 0), 0)) for k in CONTRIBUTION_KEYS
                if "BROKERAGE" not in k}
        # The simulation holds your HSA to the limit less your employer's deposit.
        kept["YOUR_HSA_CONTRIBUTION"] = min(
            kept["YOUR_HSA_CONTRIBUTION"],
            hsa_employee_limit(overrides, safe_int(overrides.get("YOUR_AGE", 30), 30)))
        if safe_int(overrides.get("PARTNER_AGE", 0), 0) > 0:
            kept["PARTNER_ROTH_CONTRIBUTION"] = int(min(
                kept["PARTNER_ROTH_CONTRIBUTION"], partner_roth_allowed(overrides, kept)))
        else:
            kept["PARTNER_401K_CONTRIBUTION"] = kept["PARTNER_ROTH_CONTRIBUTION"] = 0
        sweep = int(max(0.0, left - sum(kept.values()) - sum(set_aside.values())))
        amounts = {**kept, **split_brokerage(sweep, overrides, kept, sum(set_aside.values()))}
    return {"income": income, "taxes": taxes, "expenses": expenses,
            "disposable": left, "amounts": amounts, "set_aside": set_aside}


def hsa_family(overrides: dict) -> bool:
    """Family HSA coverage: a partner or at least one child in the plan (the
    engine's rule, ``cfg.hsa_is_family``, for an overrides dict)."""
    return (safe_int(overrides.get("PARTNER_AGE", 0), 0) > 0
            or bool(cfg.children_in(overrides)))


def hsa_employer(overrides: dict, age: int = 30, family: bool = None) -> int:
    """Your employer's HSA deposit (YOUR_HSA_MATCH, a flat amount in today's
    dollars), held to the IRS limit, which covers the employer's money too."""
    if family is None:
        family = hsa_family(overrides)
    match = max(0, safe_int(overrides.get("YOUR_HSA_MATCH", 0), 0))
    return min(match, get_limit("hsa", age, family=family))


def hsa_employee_limit(overrides: dict, age: int = 30, family: bool = None) -> int:
    """What you can put in your own HSA: the IRS limit less your employer's
    deposit (the engine's rule, account_simulation.working_year_cashflow)."""
    if family is None:
        family = hsa_family(overrides)
    return get_limit("hsa", age, family=family) - hsa_employer(overrides, age, family)


def hsa_limit_note(employee: float, employer: float, limit: float, plan: bool = True):
    """A warning when your HSA amount plus your employer's is over the IRS
    ``limit`` (markdown-safe), else None. With ``plan`` it says what the plan
    uses instead (the Money check-up has no plan, so it leaves that out)."""
    employee, employer, limit = max(0, int(employee)), max(0, int(employer)), int(limit)
    over = employee + employer - limit
    if over <= 0:
        return None
    if employer <= 0:
        text, uses = f"Your \\${employee:,} is \\${over:,} over the \\${limit:,} HSA limit.", limit
    elif employee <= 0:
        text, uses = (f"Your employer's \\${employer:,} is \\${over:,} over the "
                      f"\\${limit:,} HSA limit."), limit
    else:
        text, uses = (f"Your \\${employee:,} plus \\${employer:,} from your employer is "
                      f"\\${over:,} over the \\${limit:,} limit."), max(0, limit - employer)
    return f"{text} The plan uses \\${uses:,}." if plan else text


def get_limit(name: str, age: int = 30, family: bool = True) -> int:
    """Return the IRS limit (today's dollars) for a contribution type at ``age``.

    The engine's own limits (cfg.get_401k_limit etc., 2026 base year with the
    50+ / 60-63 / 55+ catch-ups), so the buttons and Auto-allocate can never
    differ from what the simulation allows."""
    year = cfg.CURRENT_YEAR
    if name == "401k":
        return int(cfg.get_401k_limit(age, year))
    if name == "ira":
        return int(cfg.get_ira_limit(age, year))
    if name == "hsa":
        return int(cfg.get_hsa_limit(age, year, is_family=family))
    return 0


# Savings modes (components/sec_savings.py). The engine sweeps un-spent income
# into the brokerage for any mode starting with "Auto"; this one keeps the
# user's own 401(k) / HSA / IRA amounts instead of auto_allocate_savings'.
AUTO_ALLOCATE_MODE = "Auto-allocate (recommended)"
KEEP_AMOUNTS_MODE = "Auto-invest what's left (keep my amounts)"
CUSTOM_PCT_MODE = "Custom %"
MANUAL_MODE = "Manual amounts"
SAVINGS_MODES = [AUTO_ALLOCATE_MODE, KEEP_AMOUNTS_MODE, CUSTOM_PCT_MODE, MANUAL_MODE]
# The employer 401(k) match when none is entered: none. (config.py's 4% is its sample household's.)
EMPLOYER_MATCH_DEFAULT = 0.0
# The other two "pick one of these stored strings" settings. widget_sync checks a loaded
# value against them, so an unknown (renamed or hand-edited) string falls back to the first.
RETIREMENT_SPENDING_MODES = ["Same as today's expenses", "% of today's expenses",
                             "Absolute amount ($/yr)"]
LIFECYCLE_PRESETS = ["Flat (no change)", "Early-retirement travel boom, quieter later",
                     "Conservative senior years", "Children then empty-nest"]
# DISPLAY names for the two auto modes (the stored values above must not change:
# saved profiles hold them). Use these wherever a mode is shown to the user.
AUTO_ALLOCATE_LABEL = "Fill tax-advantaged accounts first (recommended)"
KEEP_AMOUNTS_LABEL = "Keep my amounts, invest the rest"
SAVINGS_MODE_LABELS = {AUTO_ALLOCATE_MODE: AUTO_ALLOCATE_LABEL, KEEP_AMOUNTS_MODE: KEEP_AMOUNTS_LABEL}

# Contribution keys in the Investments section's saving order, and its savings widgets
# that hold them a rerun before user_overrides does.
CONTRIBUTION_KEYS = (
    "YOUR_401K_CONTRIBUTION", "PARTNER_401K_CONTRIBUTION", "YOUR_HSA_CONTRIBUTION",
    "YOUR_BACKDOOR_ROTH", "PARTNER_ROTH_CONTRIBUTION",
    "YOUR_BROKERAGE_CONTRIBUTION", "PARTNER_BROKERAGE_CONTRIBUTION",
)
_MANUAL_WIDGETS = {
    "YOUR_401K_CONTRIBUTION": "sv_manual_your_401k",
    "YOUR_HSA_CONTRIBUTION": "sv_manual_your_hsa",
    "PARTNER_401K_CONTRIBUTION": "sv_manual_partner_401k",
    "YOUR_BACKDOOR_ROTH": "sv_manual_your_roth",
    "PARTNER_ROTH_CONTRIBUTION": "sv_manual_partner_roth",
}


def pct_widget_key(key: str) -> str:
    """The Custom % slider for a contribution key."""
    return f"sv_pct_{key.lower()}"


def custom_pct_defaults(overrides: dict) -> Dict[str, int]:
    """Starting Custom % split (sums to 100), over the accounts shown."""
    if safe_int(overrides.get("PARTNER_AGE", 0), 0) > 0:
        return {"YOUR_401K_CONTRIBUTION": 30, "PARTNER_401K_CONTRIBUTION": 20,
                "YOUR_HSA_CONTRIBUTION": 8, "YOUR_BACKDOOR_ROTH": 7,
                "PARTNER_ROTH_CONTRIBUTION": 5, "YOUR_BROKERAGE_CONTRIBUTION": 15,
                "PARTNER_BROKERAGE_CONTRIBUTION": 15}
    return {"YOUR_401K_CONTRIBUTION": 50, "YOUR_HSA_CONTRIBUTION": 8,
            "YOUR_BACKDOOR_ROTH": 12, "YOUR_BROKERAGE_CONTRIBUTION": 30}


def custom_pct_amounts(pcts: Dict[str, float], disposable: int, overrides: dict) -> Dict[str, int]:
    """Custom %: each account gets pct x disposable, capped at its IRS limit."""
    your_age = safe_int(overrides.get("YOUR_AGE", 30), 30)
    partner_age = safe_int(overrides.get("PARTNER_AGE", 0), 0)
    caps = {
        "YOUR_401K_CONTRIBUTION": get_limit("401k", your_age),
        "PARTNER_401K_CONTRIBUTION": get_limit("401k", partner_age) if partner_age > 0 else 0,
        "YOUR_HSA_CONTRIBUTION": hsa_employee_limit(overrides, your_age),
        "YOUR_BACKDOOR_ROTH": get_limit("ira", your_age),
        "PARTNER_ROTH_CONTRIBUTION": get_limit("ira", partner_age) if partner_age > 0 else 0,
    }
    return {key: min(int(disposable * float(pct) / 100), caps.get(key, 10_000_000))
            for key, pct in pcts.items()}


def sidebar_savings_budget(state) -> Dict[str, object]:
    """savings_budget for the sidebar as it stands this rerun.

    ``state`` is st.session_state: user_overrides plus the Savings widgets
    (mode, Custom % sliders, kept/manual amounts, match and after-tax 401(k)
    percents), which hold this rerun's values before the Investments section
    writes them to user_overrides.
    The Taxes section and the Investments section both call this, so they show
    one tax figure even when the Taxes section draws first. Debts too: their
    payments are this year's expenses (``debt_view.live``).
    """
    overrides = dict(state.get("user_overrides", {}) or {})
    mode = state.get("sv_mode")
    if mode in SAVINGS_MODES:
        overrides["SAVINGS_MODE"] = mode
    mode = str(overrides.get("SAVINGS_MODE", AUTO_ALLOCATE_MODE))
    pcts = None
    if mode == CUSTOM_PCT_MODE:
        pcts = {k: state.get(pct_widget_key(k), d)
                for k, d in custom_pct_defaults(overrides).items()}
    elif mode != AUTO_ALLOCATE_MODE:
        for key, widget in _MANUAL_WIDGETS.items():
            if widget in state:
                overrides[key] = state[widget]
    # The Debts section's rows, extra and order (drawn after Taxes).
    try:
        from utils.debt_view import live
    except ImportError:  # pragma: no cover
        from ui.utils.debt_view import live  # type: ignore
    overrides = live(state, overrides)
    # Percent widgets stored as fractions.
    for key, widget in (("YOUR_AFTER_TAX_401K_PCT", "sv_after_tax_401k"),
                        ("YOUR_401K_MATCH_PCT", "sv_match_pct")):
        if state.get(widget) is not None:
            overrides[key] = safe_float(state[widget], 0.0) / 100.0
    if state.get("sv_hsa_match") is not None:     # your employer's HSA deposit
        overrides["YOUR_HSA_MATCH"] = safe_int(state["sv_hsa_match"], 0)
    return savings_budget(overrides, custom_pcts=pcts)


def auto_stored_amounts(allocation: Dict[str, int]) -> Dict[str, int]:
    """The contribution amounts Auto-allocate stores (components/sec_savings._render_auto).
    Like "keep my amounts", the simulation invests everything left each year (its
    brokerage sweep), so the brokerage figure shown is this year's sweep, not a
    minimum to store: stored, the engine would enforce it as a floor in every working
    year and sell investments to fund it whenever a later year leaves less."""
    return {key: 0 if "BROKERAGE" in key else int(amount) for key, amount in allocation.items()}


def auto_allocate_defaults(overrides: dict) -> Dict[str, int]:
    """Auto-allocate's stored contribution amounts for ``overrides`` (the Investments
    section's own figures: sidebar_savings_budget on a plan with no widgets yet)."""
    return auto_stored_amounts(sidebar_savings_budget({"user_overrides": overrides})["amounts"])


def has_contributions(overrides: dict) -> bool:
    """Does ``overrides`` already say how much goes into some account each year?"""
    return any(overrides.get(k) is not None for k in CONTRIBUTION_KEYS)


def partner_roth_allowed(overrides: dict, amounts: dict) -> float:
    """Your partner's Roth IRA this year, as the simulation allows it
    (account_simulation.working_year_cashflow): the IRA limit, no more than the
    earned income behind it. There is no income phase-out: above the direct-Roth
    range it goes in as a backdoor Roth, as your own (YOUR_BACKDOOR_ROTH) does."""
    partner_age = safe_int(overrides.get("PARTNER_AGE", 0), 0)
    kw = _working_tax_inputs({**overrides, **amounts})
    joint = (kw["status"] == cfg.normalize_filing_status("MFJ")
             and not cfg.files_two_returns(kw["status"], kw["partner"]))
    your_roth = float(amounts.get("YOUR_BACKDOOR_ROTH", 0) or 0)
    earned = kw["partner_wages"] + (max(0.0, kw["your_wages"] - your_roth) if joint else 0.0)
    return max(0.0, min(float(get_limit("ira", partner_age)), earned))


def split_brokerage(remaining: int, overrides: dict, allocated: dict,
                    set_aside: float = 0) -> Dict[str, int]:
    """Split ``remaining`` between your and your partner's brokerage.

    The couple SPLITS EXPENSES EVENLY, so each person covers HALF of household
    expenses from their own take-home and banks their OWN remainder in their
    OWN brokerage -> the residual lands MOSTLY in the higher earner's account
    (entirely, if the other's take-home only covers their half), NOT 50/50.
    The same split as the simulation's sweep
    (account_simulation.simulate_accumulation_year): each person's take-home
    after the 401(k)/HSA in ``allocated`` and their own Roth (and, for you,
    the 529 and after-tax 401(k) in ``set_aside``). Falls back to an even
    split only when no per-person income breakdown is available.
    """
    has_partner = safe_int(overrides.get("PARTNER_AGE", 0), 0) > 0
    out = {"YOUR_BROKERAGE_CONTRIBUTION": 0, "PARTNER_BROKERAGE_CONTRIBUTION": 0}
    if remaining > 0:
        if has_partner:
            your_gross = sum(safe_int(overrides.get(k, 0), 0) for k in
                             ("YOUR_BASE_SALARY", "YOUR_BONUS_AMOUNT", "YOUR_RSU_AMOUNT", "YOUR_OTHER_INCOME"))
            partner_gross = sum(safe_int(overrides.get(k, 0), 0) for k in
                                ("PARTNER_BASE_SALARY", "PARTNER_BONUS_AMOUNT", "PARTNER_RSU_AMOUNT", "PARTNER_OTHER_INCOME"))
            exp = float(compute_expenses_today(overrides))
            if bool(overrides.get("PRIMARY_PAYS_HOUSING", False)):
                # Primary covers the full mortgage; only the rest is split evenly.
                mortgage = 12.0 * safe_int(overrides.get("MORTGAGE_MONTHLY", 0), 0)
                rest = max(0.0, exp - mortgage)
                your_exp = mortgage + 0.5 * rest
                partner_exp = 0.5 * rest
            else:
                your_exp = partner_exp = 0.5 * exp
            pay = cfg.working_year_taxes(**_working_tax_inputs({**overrides, **allocated}))
            your_cap = max(0.0, pay["you"]["take_home"]
                           - float(allocated.get("YOUR_BACKDOOR_ROTH", 0)) - float(set_aside))
            partner_cap = max(0.0, pay["partner"]["take_home"]
                              - float(allocated.get("PARTNER_ROTH_CONTRIBUTION", 0)))
            your_left = max(0.0, your_cap - your_exp)
            partner_left = max(0.0, partner_cap - partner_exp)
            leftover_total = your_left + partner_left
            if your_gross + partner_gross <= 0:
                your_amt = remaining // 2            # no breakdown -> keep even split
            elif leftover_total > 0:
                your_amt = int(round(remaining * your_left / leftover_total))
            else:
                your_amt = remaining                 # neither covers their half -> primary banks it
            out["YOUR_BROKERAGE_CONTRIBUTION"] = your_amt
            out["PARTNER_BROKERAGE_CONTRIBUTION"] = remaining - your_amt
        else:
            out["YOUR_BROKERAGE_CONTRIBUTION"] = remaining
    return out


def auto_allocate_savings(disposable: int, overrides: dict, set_aside: float = 0) -> Dict[str, int]:
    """Default allocation rule: max tax-advantaged first, residual to brokerage.

    ``set_aside`` is paid from the budget before any account is filled: this
    year's 529 saving and after-tax 401(k), which the simulation funds from
    take-home ahead of its brokerage sweep (see savings_budget). The accounts
    below share what is left, so allocated + set aside = the disposable amount.

    Order:
      1. Your 401(k) → IRS limit
      2. Partner 401(k) → IRS limit (if partner exists)
      3. Your HSA family → IRS limit (only if HSA-eligible — assume yes if user has any HSA balance)
      4. Your IRA / backdoor Roth → IRS limit
      5. Partner IRA → IRS limit, less any Roth income phase-out
      6. Brokerage → the remainder, split between you as the simulation splits it
         (split_brokerage)

    Returns a dict with keys matching the simulator's contribution config keys:
      YOUR_401K_CONTRIBUTION, PARTNER_401K_CONTRIBUTION, YOUR_HSA_CONTRIBUTION,
      YOUR_BACKDOOR_ROTH, PARTNER_ROTH_CONTRIBUTION,
      YOUR_BROKERAGE_CONTRIBUTION, PARTNER_BROKERAGE_CONTRIBUTION
    """
    your_age = safe_int(overrides.get("YOUR_AGE", 30), 30)
    partner_age = safe_int(overrides.get("PARTNER_AGE", 0), 0)
    has_partner = partner_age > 0

    allocated = {
        "YOUR_401K_CONTRIBUTION": 0,
        "PARTNER_401K_CONTRIBUTION": 0,
        "YOUR_HSA_CONTRIBUTION": 0,
        "YOUR_BACKDOOR_ROTH": 0,
        "PARTNER_ROTH_CONTRIBUTION": 0,
        "YOUR_BROKERAGE_CONTRIBUTION": 0,
        "PARTNER_BROKERAGE_CONTRIBUTION": 0,
    }
    # ``set_aside`` (529, after-tax 401(k)) is funded from take-home before anything
    # else is, so it comes off the budget FIRST. Taken only from the brokerage's
    # share, the 401(k)s could use the whole budget and the simulation would pay the
    # 529 out of cash ("Left to save" would then disagree with "Total allocated").
    remaining = max(0, int(disposable) - int(round(set_aside)))

    # 1. Your 401k
    cap = get_limit("401k", your_age)
    fill = min(cap, remaining)
    allocated["YOUR_401K_CONTRIBUTION"] = fill
    remaining -= fill

    # 2. Partner 401k
    if has_partner and remaining > 0:
        cap = get_limit("401k", partner_age)
        fill = min(cap, remaining)
        allocated["PARTNER_401K_CONTRIBUTION"] = fill
        remaining -= fill

    # 3. HSA (assume eligibility): the family limit with a partner or a child, else self-only
    if remaining > 0:
        cap = hsa_employee_limit(overrides, your_age)
        fill = min(cap, remaining)
        allocated["YOUR_HSA_CONTRIBUTION"] = fill
        remaining -= fill

    # 4. IRA (your)
    if remaining > 0:
        cap = get_limit("ira", your_age)
        fill = min(cap, remaining)
        allocated["YOUR_BACKDOOR_ROTH"] = fill
        remaining -= fill

    # 5. IRA (partner): a direct Roth, so only what the simulation allows at
    #    this income (the rest goes to the brokerage, as it does there).
    if has_partner and remaining > 0:
        cap = int(partner_roth_allowed(overrides, allocated))
        fill = min(cap, remaining)
        allocated["PARTNER_ROTH_CONTRIBUTION"] = fill
        remaining -= fill

    # 6. Brokerage (residual), split between you as the simulation splits it.
    if remaining > 0:
        allocated.update(split_brokerage(remaining, overrides, allocated, set_aside))

    return allocated


# ---------------------------------------------------------------------------
# Mortgage math (house-move planning)
# ---------------------------------------------------------------------------
# The big-purchase section used to take the new loan balance AND the new monthly
# payment as independent free-text inputs alongside the home price. Nothing tied
# them together, so raising "New home value" left the loan and payment untouched
# and the model silently costed the OLD house -- reporting e.g. 80.4% success for
# a $1.6M purchase that actually scores 78.0%, i.e. flipping a "meets your 80%
# target" verdict to a miss. These helpers let the UI derive both from the
# numbers a buyer actually knows: price, down payment, rate, term, escrow.

def mortgage_payment(loan: float, annual_rate: float, years: int) -> float:
    """Level monthly principal + interest for a fully-amortizing loan.

    ``annual_rate`` is a fraction (0.0611 == 6.11%). Falls back to simple
    division at a zero rate so a 0% entry can't divide by zero.
    """
    loan = max(0.0, safe_float(loan, 0.0))
    years = max(1, safe_int(years, 30))
    n = years * 12
    r = safe_float(annual_rate, 0.0) / 12.0
    if loan <= 0:
        return 0.0
    if r <= 0:
        return loan / n
    return loan * r / (1.0 - (1.0 + r) ** -n)


def implied_mortgage_rate(loan: float, pi_payment: float, years: int) -> float:
    """Invert ``mortgage_payment`` — the rate implied by a known P&I payment.

    Used to seed the rate input from a plan that predates the derived fields, so
    an existing saved profile keeps producing its original monthly payment
    instead of silently jumping to a new default rate.
    """
    loan = safe_float(loan, 0.0)
    pi_payment = safe_float(pi_payment, 0.0)
    years = max(1, safe_int(years, 30))
    if loan <= 0 or pi_payment <= 0:
        return 0.0
    if pi_payment * years * 12 <= loan:          # payment can't even cover principal
        return 0.0
    lo, hi = 0.0, 0.50
    for _ in range(60):                          # bisection: monotonic in rate
        mid = (lo + hi) / 2.0
        if mortgage_payment(loan, mid, years) > pi_payment:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2.0


def new_home_financing(overrides: dict) -> Dict[str, float]:
    """Derive the new-home loan and all-in monthly payment from the UI inputs.

    Returns ``{loan, principal_interest, escrow, monthly, down_payment}``.
    ``monthly`` is what the engine consumes as ``NEW_MORTGAGE_MONTHLY`` — it is
    all-in (P&I + property tax + insurance), because the engine treats that
    single number as the household's housing outflow.
    """
    price = max(0.0, safe_float(overrides.get("NEW_HOME_VALUE", 0), 0.0))
    down_pct = safe_float(overrides.get("NEW_HOME_DOWN_PCT", 0.20), 0.20)
    down_pct = min(max(down_pct, 0.0), 1.0)
    rate = safe_float(overrides.get("NEW_MORTGAGE_RATE", 0.065), 0.065)
    years = safe_int(overrides.get("NEW_MORTGAGE_YEARS", 30), 30)
    escrow_pct = safe_float(overrides.get("NEW_HOME_ESCROW_PCT", 0.0135), 0.0135)

    down = price * down_pct
    loan = max(0.0, price - down)
    pi = mortgage_payment(loan, rate, years)
    escrow = price * max(0.0, escrow_pct) / 12.0
    return {
        "loan": loan,
        "principal_interest": pi,
        "escrow": escrow,
        "monthly": pi + escrow,
        "down_payment": down,
    }


def advance_mortgage(balance: float, annual_rate: float, pi_payment: float,
                     months: int = 12, extra_annual: float = 0.0) -> float:
    """Amortize ``balance`` forward ``months`` at ``annual_rate``.

    Returns the remaining principal (floored at 0). ``pi_payment`` must be
    PRINCIPAL + INTEREST only — the app's stored monthly figures are all-in
    (they include property tax and insurance), so subtract escrow first or the
    loan appears to pay off far too fast.

    ``extra_annual`` is additional principal for a 12-month year, applied evenly
    per month so it compounds into the interest saving the same way the engine's
    ``_amortize_mortgage_year`` does. Default 0.0 keeps every existing caller
    byte-identical.
    """
    bal = max(0.0, safe_float(balance, 0.0))
    r = max(0.0, safe_float(annual_rate, 0.0)) / 12.0
    pmt = max(0.0, safe_float(pi_payment, 0.0))
    extra_m = max(0.0, safe_float(extra_annual, 0.0)) / 12.0
    for _ in range(max(0, int(months))):
        if bal <= 0:
            return 0.0
        bal = bal * (1.0 + r) - pmt - extra_m
        if bal < 0:
            return 0.0
    # Snap a sub-cent floating-point residual to zero: after exactly `term`
    # payments the balance lands on ~1e-8 rather than 0.0, which would otherwise
    # read as a still-outstanding loan.
    return 0.0 if bal < 0.01 else bal


def advance_mortgage_with_extra(balance: float, annual_rate: float,
                                pi_payment: float, months: int = 12,
                                extra_annual: float = 0.0):
    """Like :func:`advance_mortgage`, but also returns the extra principal
    ACTUALLY consumed by the loan — which is what a caller must charge against
    savings.

    In the payoff year the loan absorbs only part of the intended extra: the
    scheduled payment may retire the balance in, say, month 3, and no further
    payments are made. Charging the full intended ``extra_annual`` anyway
    destroys the difference (measured: ~$30k vanished from net worth in the
    payoff year). Callers should draw only the returned amount, or refund the
    unused remainder.

    Returns ``(remaining_principal, extra_actually_paid)``. With
    ``extra_annual=0`` the balance is identical to :func:`advance_mortgage`.
    """
    bal = max(0.0, safe_float(balance, 0.0))
    r = max(0.0, safe_float(annual_rate, 0.0)) / 12.0
    pmt = max(0.0, safe_float(pi_payment, 0.0))
    extra_m = max(0.0, safe_float(extra_annual, 0.0)) / 12.0
    paid = 0.0
    for _ in range(max(0, int(months))):
        if bal <= 0:
            break
        after_sched = bal * (1.0 + r) - pmt
        if after_sched <= 0:
            bal = 0.0
            break
        take = min(extra_m, after_sched)
        paid += take
        bal = after_sched - take
        if bal < 0.01:
            bal = 0.0
            break
    return (0.0 if bal < 0.01 else bal), paid


def current_mortgage_terms(overrides: dict) -> Dict[str, float]:
    """Infer the CURRENT mortgage's P&I payment and rate from the stored inputs.

    ``MORTGAGE_MONTHLY`` is an all-in figure, so escrow (estimated from
    ``NEW_HOME_ESCROW_PCT`` applied to today's home value) is removed before
    inverting the payment for a rate. When the loan's rate was entered
    (``MORTGAGE_RATE_FOR_PAYOFF``) it is used instead, with the engine's level
    payment for the balance and term. Returns ``{balance, pi_payment, rate,
    years}``; a zero balance yields zeros so callers can skip the amortization.
    """
    balance = max(0.0, safe_float(overrides.get("MORTGAGE_BALANCE", 0), 0.0))
    years = safe_int(overrides.get("MORTGAGE_YEARS_REMAINING", 0), 0)
    monthly = max(0.0, safe_float(overrides.get("MORTGAGE_MONTHLY", 0), 0.0))
    if balance <= 0 or years <= 0 or monthly <= 0:
        return {"balance": balance, "pi_payment": 0.0, "rate": 0.0, "years": years}
    if overrides.get("MORTGAGE_RATE_FOR_PAYOFF") is not None:
        rate = max(0.0, _payoff_rate(overrides))
        return {"balance": balance, "pi_payment": mortgage_payment(balance, rate, years),
                "rate": rate, "years": years}
    home_value = max(0.0, safe_float(overrides.get("HOME_VALUE", 0), 0.0))
    escrow_pct = safe_float(overrides.get("NEW_HOME_ESCROW_PCT", 0.0135), 0.0135)
    pi = max(0.0, monthly - home_value * max(0.0, escrow_pct) / 12.0)
    if pi <= 0:                       # escrow estimate swallowed the payment
        pi = monthly
    return {
        "balance": balance,
        "pi_payment": pi,
        "rate": implied_mortgage_rate(balance, pi, years),
        "years": years,
    }


# ===========================================================================
# Mortgage schedule — SINGLE SOURCE OF TRUTH for the UI
# ===========================================================================
# Several views independently re-derived "is there still a loan, and what does
# housing cost this year": the spending chart (payoff annotation + housing
# bars), the net-worth chart (home equity), and compute_expenses_today (the
# sidebar total + disposable income). Each computed it from TERM LENGTHS, so
# none of them saw extra principal: with $30k/yr extra the sidebar correctly
# said "paid off at 47" while the spending chart still annotated age 51 and
# showed the full payment for four extra years, and never showed the $30k as a
# cost at all.
#
# This mirrors the ENGINE's amortisation exactly -- _level_payment at
# cfg.MORTGAGE_RATE_FOR_PAYOFF, with the lifecycle house move replacing the
# loan at HOUSE_MOVE_AGE -- so a payoff age shown anywhere in the UI matches
# what the simulation actually does. Consumers must take housing cost AND
# balance from here rather than recomputing, so the extra is counted exactly
# once per view.

def _pi_from_all_in(monthly: float, home_value: float, overrides: dict) -> float:
    """Strip the escrow estimate off an all-in monthly payment to get P&I.

    Same convention as :func:`current_mortgage_terms`: the app's stored monthly
    figures include property tax and insurance.
    """
    m = max(0.0, safe_float(monthly, 0.0))
    esc = max(0.0, safe_float(overrides.get("NEW_HOME_ESCROW_PCT", 0.0135), 0.0135))
    pi = m - max(0.0, safe_float(home_value, 0.0)) * esc / 12.0
    return pi if pi > 0 else m       # escrow estimate swallowed the payment


def _balance_from_payment(pi_monthly: float, annual_rate: float, years: int) -> float:
    """Principal implied by a P&I payment stream (present value of an annuity).

    The new mortgage can be specified EITHER by balance or by monthly payment +
    term. Without this, a profile that gives only ``NEW_MORTGAGE_MONTHLY`` had no
    balance to amortize, so the schedule reported no loan at all: zero housing
    cost and no payoff age.
    """
    pmt = max(0.0, safe_float(pi_monthly, 0.0))
    n = max(0, safe_int(years, 0)) * 12
    r = max(0.0, safe_float(annual_rate, 0.0)) / 12.0
    if pmt <= 0 or n <= 0:
        return 0.0
    if r <= 0:
        return pmt * n
    return pmt * (1.0 - (1.0 + r) ** -n) / r


def _payoff_rate(overrides: dict) -> float:
    return safe_float(overrides.get("MORTGAGE_RATE_FOR_PAYOFF", 0.065), 0.065)


def housing_timeline(overrides: dict) -> list:
    """The plan's housing events (buy / sell and buy / sell and rent), resolved
    exactly as the engine resolves them (``cfg.housing_events``, legacy house
    move included) from ``overrides`` over the config defaults. The escrow %
    follows the one input config_builder maps onto HOME_CARRYING_COST_PCT."""
    from retirement_sim import config as cfg
    src = dict(overrides or {})
    if src.get("HOME_CARRYING_COST_PCT") is None and src.get("NEW_HOME_ESCROW_PCT") is not None:
        src["HOME_CARRYING_COST_PCT"] = src["NEW_HOME_ESCROW_PCT"]
    return cfg.housing_events(src)


def extra_mortgage_for_age(overrides: dict, age) -> float:
    """Extra principal owed at ``age`` (0 when disabled or outside the window).

    UI-side mirror of ``cfg.extra_mortgage_payment_for_age`` that reads the
    overrides dict, so charts don't have to monkeypatch the engine config.
    """
    amt = safe_float(overrides.get("EXTRA_MORTGAGE_PAYMENT_ANNUAL", 0) or 0, 0.0)
    if amt <= 0:
        return 0.0
    start = overrides.get("EXTRA_MORTGAGE_PAYMENT_START_AGE")
    start = safe_int(overrides.get("YOUR_AGE", 25), 25) if start is None else safe_int(start, 0)
    if safe_int(age, 0) < start:
        return 0.0
    stop = overrides.get("EXTRA_MORTGAGE_PAYMENT_STOP_AGE")
    if stop is not None and safe_int(age, 0) >= safe_int(stop, 10 ** 6):
        return 0.0
    return amt


def mortgage_schedule(overrides: dict, ages) -> dict:
    """Per-age housing state, honouring extra principal and the housing timeline.

    Returns ``{"by_age": {age: {"balance", "scheduled", "extra", "housing",
    "owns"}}, "payoff_age": int|None, "owns": bool}`` where

      * ``scheduled`` is the all-in annual payment (0 once the loan is gone),
        or the year's rent while renting,
      * ``extra``     is the extra principal actually paid that year (never more
                      than the loan can absorb, the engine's cap),
      * ``housing``   is scheduled + extra, i.e. the real cash going to housing;
                      for an owner with no loan outstanding (paid off, or never
                      had one) it is the property tax + insurance carrying cost
                      instead -- the engine's ``home_carrying_cost_annual`` rule,
      * ``owns``      is whether a home is owned that year.

    All in today's dollars, the engine's way: the loan is nominal, so the
    payment's principal and interest shrinks with EXPECTED_INFLATION while
    its property tax + insurance stays flat (``cfg.mortgage_real_annual``),
    ``balance`` is the nominal balance deflated, and the extra principal
    (entered in today's dollars) is paid in dollars of its year.

    ``balance`` is the principal at the START of the year. Events apply at the
    start of their year, like the engine (``AccountPortfolio.apply_housing_events``):
    a renter pays rent until a purchase and the owner's costs after it; a sale
    to rent switches to the new rent. The top-level ``owns`` is True if a home
    is owned in any year.
    """
    ages = [safe_int(a, 0) for a in ages]
    your_age = safe_int(overrides.get("YOUR_AGE", 25), 25)
    infl = safe_float(overrides.get("EXPECTED_INFLATION", cfg.EXPECTED_INFLATION),
                      cfg.EXPECTED_INFLATION)

    def cpi(age):
        return cfg.cpi_index(age, your_age, infl)

    rate = max(0.0, _payoff_rate(overrides))

    bal = safe_float(overrides.get("MORTGAGE_BALANCE", 0) or 0, 0.0)
    years = safe_int(overrides.get("MORTGAGE_YEARS_REMAINING", 0), 0)
    monthly = safe_float(overrides.get("MORTGAGE_MONTHLY", 0) or 0, 0.0)
    home_value = safe_float(overrides.get("HOME_VALUE", 0) or 0, 0.0)
    if bal > 0 and years > 0:
        pi = mortgage_payment(bal, rate, years)
    elif monthly > 0 and years > 0:
        # Loan given as payment + term with no balance: recover the principal so
        # there is something to amortize (otherwise this reports no loan at all).
        pi = _pi_from_all_in(monthly, home_value, overrides)
        bal = _balance_from_payment(pi, rate, years)
    else:
        pi = 0.0
    scheduled_annual = monthly * 12.0
    origin = your_age                      # the year the current loan's dollars are fixed in
    rent_annual = safe_float(overrides.get("SPEND_RENT_MONTHLY", 0) or 0, 0.0) * 12.0
    owns = bal > 0 or monthly > 0 or home_value > 0      # the engine's is_renter rule
    events = housing_timeline(overrides)
    purchases = [e["age"] for e in events if e["action"] != "sell_rent"]
    # Post-payoff carrying cost (mirrors cfg.home_carrying_cost_annual; the pct
    # resolves exactly as config_builder translates it onto the engine). A home
    # bought with its own carrying rate keeps it, like the engine.
    carry_on = bool(overrides.get("MODEL_HOME_CARRYING_COST_AFTER_PAYOFF", True))
    carry_pct = safe_float(overrides.get(
        "HOME_CARRYING_COST_PCT", overrides.get("NEW_HOME_ESCROW_PCT", 0.0135)), 0.0135)
    home_pct = carry_pct

    by_age, payoff_age, ever_owns = {}, None, owns
    for age in range(min(ages or [your_age]), max(ages or [your_age]) + 1):
        for e in events:
            if e["age"] != age:
                continue
            if e["action"] == "sell_rent":
                if owns and bal > 0 and not any(a > age for a in purchases):
                    payoff_age = age                         # repaid from the sale
                owns, bal, pi, scheduled_annual, home_value = False, 0.0, 0.0, 0.0, 0.0
                rent_annual = e["rent"] * 12.0
                continue
            rate = e["rate"]                                 # the new loan's own rate
            bal = e["loan"]
            if bal > 0:
                pi = mortgage_payment(bal, rate, e["years"])
            else:
                # Specified by payment + term instead of balance: strip escrow
                # off the all-in monthly (same convention as
                # current_mortgage_terms) and invert the annuity for principal.
                pi = _pi_from_all_in(e["monthly"], e["price"], overrides)
                bal = _balance_from_payment(pi, rate, e["years"])
            # Set in dollars of the purchase year (the price is today's dollars).
            bal, pi, origin = bal * cpi(age), pi * cpi(age), age
            scheduled_annual = e["monthly"] * 12.0
            home_value = e["price"]
            home_pct = e.get("carrying_pct", carry_pct)
            owns = ever_owns = True
            payoff_age = None                                # a new loan to retire

        c = cpi(age)
        start_balance = bal / c
        if owns and bal > 0 and age >= your_age:
            sched = cfg.deflate_loan_payment(
                scheduled_annual, cfg.mortgage_escrow_annual(scheduled_annual, home_value, home_pct),
                cpi(origin) / c)
            # Advance 12 months exactly like the engine (_amortize_year_capped):
            # the extra goes in monthly, never more than the loan can absorb.
            bal, paid = advance_mortgage_with_extra(
                bal, rate, pi, months=12, extra_annual=extra_mortgage_for_age(overrides, age) * c)
            extra = paid / c
            if bal <= 0 and payoff_age is None:
                # Paid off DURING this year -> the payment stops next year.
                payoff_age = age + 1
        else:
            extra, sched = 0.0, (0.0 if owns else rent_annual)
        # Owner with no loan left: property tax + insurance continue.
        carry = (max(0.0, home_value) * home_pct
                 if (owns and carry_on and start_balance <= 0) else 0.0)

        by_age[age] = {"balance": start_balance, "scheduled": sched,
                       "extra": extra, "housing": sched + extra + carry, "owns": owns}

    # A renter never "pays off"; an owner with no loan (and no purchase ahead)
    # is already paid off.
    if payoff_age is None and owns and not events and safe_float(
            overrides.get("MORTGAGE_BALANCE", 0) or 0, 0.0) <= 0:
        payoff_age = your_age
    return {"by_age": by_age, "payoff_age": payoff_age, "owns": ever_owns}
