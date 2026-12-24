"""
=============================================================================
RETIREMENT MONTE CARLO SIMULATOR - CONFIGURATION
=============================================================================

License: MIT (see LICENSE at project root)

PURPOSE
-------
This module holds every financial assumption and user-specific parameter used
by the retirement Monte Carlo simulator. All account balances, income
projections, contribution rates, tax tables, inflation assumptions, healthcare
models, Social Security estimates, and simulation toggles live here.

Keeping configuration in one place means that running the simulator for a
different household is a matter of editing this file (or copying it into your
own profile under ``examples/`` and pointing the simulator at it) — the core
simulation engine in ``account_simulation.py`` should not need changes.

HOW TO USE
----------
1. Copy this file (or one of the ready-made profiles under ``examples/``) and
   edit the values to match your household.
2. Update ages, balances, income projections, and toggles.
3. Replace the Social Security, marginal-rate, and state-tax defaults with
   your own estimates.
4. Run ``python -m retirement_sim.account_simulation`` or invoke the
   Monte Carlo helpers programmatically.

For a parameter-by-parameter walkthrough see ``docs/CONFIGURATION.md``. For
ready-made household profiles (single earner, dual-income, near-retirement,
FIRE scenarios, etc.) see the files under ``examples/``.

DISCLAIMER
----------
The default values in this file represent a **median US household headed by
25-year-olds** (approximate figures from the Federal Reserve Survey of
Consumer Finances 2022, BLS Current Population Survey, US Census, and
Vanguard's "How America Saves" report):

- Household income ~$85,000 combined ($45k + $42k)
- Household net worth ~$35,000 (mostly cash + starter 401k balances)
- Renters (no home or mortgage at simulation start)
- Modest employer 401k match (4%), no HSA / ESPP / RSUs

They are **not** tailored to any real person and they are **not** financial,
tax, or legal advice. Always validate the assumptions against your own
situation and consult a qualified professional before making retirement
decisions. See ``examples/`` for other profiles (mid-career couple,
near-retirement, young high-earning professional).

TAX YEAR
--------
Federal brackets, standard deductions, capital-gains thresholds, the OBBBA
senior deduction, IRMAA tiers, ACA credits, contribution limits and the
California table use **tax year 2026** (verified November 2026; sources in
docs/data_sources/2026_verification.md). The other states' tables are still
2024. The simulator inflates limits forward from 2026 using the
``CONTRIBUTION_LIMIT_INFLATION_RATE`` rate.

NAMING CONVENTION
-----------------
``YOUR_*``     refers to the primary user (user 1 / higher earner by default).
``PARTNER_*``  refers to the secondary user (user 2 / spouse or partner).
Set ``PARTNER_AGE = 0`` for a single household: the engine then leaves out every
partner account, paycheck, contribution and Social Security benefit (see
``has_partner``). ``FILING_STATUS`` says whether a couple is married.
"""

import datetime as _datetime

from . import debts as _debts

# -----------------------------------------------------------------------------
# PERSONAL INFORMATION
# -----------------------------------------------------------------------------
# Defaults represent a median US household headed by 25-year-olds.
YOUR_AGE = 25
PARTNER_AGE = 25
# This year, from the clock. Birth years (and so each person's RMD start age)
# are derived from it; saved profiles' own CURRENT_YEAR is ignored
# (ui/utils/config_builder._DERIVED_KEYS).
CURRENT_YEAR = _datetime.date.today().year

# Planning horizon - model until this age. Each person has one: PLAN_UNTIL_AGE
# is yours, PARTNER_PLAN_UNTIL_AGE your partner's (None = the same age), and the
# plan runs until the LATER of the two (plan_end_age), so a younger partner is
# covered to their own plan-until age.
# Rationale: ~30-40% chance one partner in a couple lives past 90, so plan long.
# LIMITATION (fixed-horizon / no-mortality model): the simulation assumes BOTH
# spouses survive continuously through the plan. There is no stochastic
# mortality, no survivor Social Security benefit, no filing-status change at
# first death, and no widowhood expense reduction. Plan-until-age is used only
# as a fixed simulation-length cutoff, not as a mortality assumption.
PLAN_UNTIL_AGE = 95
PARTNER_PLAN_UNTIL_AGE = None

# Partner's own retirement age (independent of the primary user's, which arrives
# as the ``retirement_age`` argument to the engine). ``None`` means "the partner
# retires the same year the primary does" -- i.e. the household-wide single switch
# used everywhere before this feature existed, so leaving it None reproduces the
# original results byte-for-byte. Set it (via the UI slider or an override) to let
# the partner keep earning + contributing after the primary retires, or stop
# earning before the primary retires. Expressed in the PARTNER's own age.
PARTNER_RETIREMENT_AGE = None

# While the partner keeps working after the primary retires, the household is on
# the partner's employer health plan: no marketplace premium or out-of-pocket is
# charged. The payroll premium belongs in the living-expense base (e.g. the
# partner's own spending line). Medicare for a 65+ primary is unaffected.
PARTNER_EMPLOYER_HEALTH_COVERAGE = True

# -----------------------------------------------------------------------------
# CURRENT ASSETS
# -----------------------------------------------------------------------------
# Defaults: median US 25-year-old household. Sources: Federal Reserve SCF 2022
# (median net worth under 35: ~$39k), Vanguard "How America Saves" (median
# 401k balance age 25-34: ~$14k), BLS Consumer Expenditure Survey.
# Combined household net worth at simulation start: ~$35,000.

# Primary user's accounts
YOUR_401K = 10_000
YOUR_ROTH_IRA = 3_500
YOUR_TRADITIONAL_IRA = 0
# Roth opening history (per owner). None = unknown, and the engine applies
# the legacy assumption explicitly: the whole opening Roth balance is
# contribution/designated basis and its five-year clock is already seasoned.
# Set a basis (0 is allowed: all earnings) and/or the first Roth tax year to
# model earnings taxation, conversion recapture and the qualified-
# distribution clock accurately when ROTH_LADDER_ENABLED is on.
YOUR_ROTH_IRA_CONTRIBUTION_BASIS = None
YOUR_FIRST_ROTH_IRA_TAX_YEAR = None
# Past Roth IRA conversions still in the opening balance, oldest first:
# [{"tax_year": 2024, "taxable": 40000, "nontaxable": 0}, ...]. ``taxable``
# is the part included in income in the conversion year (the part subject
# to the 10% recapture tax inside five taxable years and before 59.5);
# ``nontaxable`` is converted basis. Contribution basis above EXCLUDES
# conversions: they are a separate ordering layer. Empty = none recorded
# (the old behavior; an unrecorded past conversion is then whatever the
# basis figure above says it is). Recording one also dates the first
# Roth IRA tax year to its year unless an earlier year is set above.
YOUR_PAST_ROTH_CONVERSIONS = []
YOUR_ROTH_401K = 0
YOUR_ROTH_401K_BASIS = None
YOUR_FIRST_ROTH_401K_TAX_YEAR = None
# After-tax basis inside the traditional IRA (Form 8606). 0 = all pre-tax.
YOUR_TRADITIONAL_IRA_BASIS = 0
YOUR_HSA = 500
YOUR_BROKERAGE = 2_500
# Adjusted cost basis of YOUR_BROKERAGE (what you paid, plus reinvested
# distributions, from the brokerage statement). None = unknown: the plan
# assumes half the starting balance is basis and half is unrealized gain --
# the historical assumption, kept so existing profiles do not change. Set it
# (0 is a real value: every dollar sold is gain; more than the balance is an
# underwater position whose sale realizes a loss; a basis with a zero balance
# is ignored, not an error) for gains taxed on your actual basis. Carried in
# today's dollars like the rest of the model; see
# docs/TAX_MODEL.md.
YOUR_BROKERAGE_COST_BASIS = None
YOUR_CASH = 4_000

# Partner's accounts
PARTNER_401K = 7_000
PARTNER_ROTH_IRA = 2_500
PARTNER_ROTH_IRA_CONTRIBUTION_BASIS = None
PARTNER_FIRST_ROTH_IRA_TAX_YEAR = None
PARTNER_PAST_ROTH_CONVERSIONS = []  # same shape as YOUR_PAST_ROTH_CONVERSIONS
PARTNER_ROTH_401K = 0
PARTNER_ROTH_401K_BASIS = None
PARTNER_FIRST_ROTH_401K_TAX_YEAR = None
PARTNER_TRADITIONAL_IRA = 0
PARTNER_TRADITIONAL_IRA_BASIS = 0
PARTNER_BROKERAGE = 1_000
PARTNER_BROKERAGE_COST_BASIS = None  # partner's basis; None = assume half is gain (above)
PARTNER_CASH = 3_000

# Primary residence — default is RENTER (most 25-year-olds rent; homeownership
# rate under 25 is ~35%). Set HOME_VALUE and MORTGAGE_BALANCE to nonzero
# values if the household owns.
HOME_VALUE = 0
MORTGAGE_BALANCE = 0
HOME_EQUITY = HOME_VALUE - MORTGAGE_BALANCE

# What % of home equity is accessible in an emergency (net of selling costs,
# capital-gains tax on the gain over the $500k MFJ exclusion, moving costs,
# etc.). 85% is a reasonable default.
HOME_EQUITY_ACCESSIBLE_PCT = 0.85

# -----------------------------------------------------------------------------
# PRIMARY USER INCOME - DETAILED PROJECTIONS
# -----------------------------------------------------------------------------
# Defaults: median US worker starting at $45k at age 25, growing at ~3%/year
# (BLS Current Population Survey: median weekly earnings age 25-34 ≈ $1,046,
# rising to ~$1,250 at age 45-54). No bonuses or RSUs by default (these
# appear in a minority of jobs).
#
# Format per age: {base, bonus, rsu_gross, total_comp, saved[, after_tax]}
#   - base       : W-2 base salary
#   - bonus      : annual cash bonus
#   - rsu_gross  : gross value of vesting RSUs
#   - total_comp : sum of the three (the wages that are taxed)
#   - saved      : after-tax savings to brokerage in "Manual" savings mode only
#   - after_tax  : OPTIONAL. Leave it out and take-home is computed from the tax
#                  rules (working_year_taxes: federal + state + FICA, after the
#                  pre-tax 401(k)/HSA). Set it only to force a known take-home
#                  (pay after taxes AND after 401(k)/HSA deferrals).
YOUR_COMPENSATION_BY_AGE = {
    25: {"base": 45_000, "bonus": 0, "rsu_gross": 0, "total_comp": 45_000, "saved": 2_000},
    26: {"base": 46_400, "bonus": 0, "rsu_gross": 0, "total_comp": 46_400, "saved": 2_200},
    27: {"base": 47_800, "bonus": 0, "rsu_gross": 0, "total_comp": 47_800, "saved": 2_400},
    28: {"base": 49_200, "bonus": 0, "rsu_gross": 0, "total_comp": 49_200, "saved": 2_600},
    29: {"base": 50_700, "bonus": 0, "rsu_gross": 0, "total_comp": 50_700, "saved": 2_800},
    30: {"base": 52_200, "bonus": 0, "rsu_gross": 0, "total_comp": 52_200, "saved": 3_000},
    32: {"base": 55_400, "bonus": 0, "rsu_gross": 0, "total_comp": 55_400, "saved": 3_400},
    35: {"base": 60_500, "bonus": 0, "rsu_gross": 0, "total_comp": 60_500, "saved": 4_000},
    38: {"base": 66_100, "bonus": 0, "rsu_gross": 0, "total_comp": 66_100, "saved": 4_500},
    40: {"base": 70_100, "bonus": 0, "rsu_gross": 0, "total_comp": 70_100, "saved": 4_800},
}

# Beyond the last age in the table, project forward with these growth rates.
YOUR_SALARY_GROWTH_RATE = 0.02  # 2% real growth (modest for median worker)
YOUR_BONUS_PCT = 0.00           # Most median jobs don't pay bonuses
YOUR_RSU_PCT = 0.00             # RSUs are concentrated in tech/executive roles

# Primary user's contribution rates
# Median 401k participant contributes ~6-7% of salary per Vanguard data.
# At $45k salary, 6% = $2,700. Employer match median ~4%.
YOUR_401K_CONTRIBUTION = 2_700  # ~6% of starting salary (typical median)
# Employer matches your deferral dollar for dollar up to this % of base pay:
# the match is min(your 401(k) contribution, this % x base).
YOUR_401K_MATCH_PCT = 0.04
# HSA - most workers don't have / fund an HSA; defaults are 0.
YOUR_HSA_CONTRIBUTION = 0
YOUR_HSA_MATCH = 0
YOUR_HSA_TOTAL = YOUR_HSA_CONTRIBUTION + YOUR_HSA_MATCH
YOUR_BACKDOOR_ROTH = 0           # Not needed at this income level
YOUR_BROKERAGE_CONTRIBUTION = 0  # Annual after-tax savings to taxable brokerage
# Extra savings each year you work: you spend this much less and invest it in
# your taxable brokerage, on top of what the plan saves (both savings modes).
# Today's dollars, capped at that year's spending. Retirement spending is not
# changed. Set only by the What-if tile's "Extra annual savings" lever; the
# savings charts and the pay-flow chart do not read it.
EXTRA_ANNUAL_SAVINGS = 0
# Mega backdoor Roth: fraction of BASE salary contributed as after-tax 401(k),
# then converted in-plan to Roth (tax-free growth). The engine caps it at the
# 415(c) total-additions room (after employee deferral + employer match) and
# funds it from take-home, reallocating savings from taxable brokerage into Roth.
# 0.0 = off (no after-tax 401k) -> byte-identical to pre-feature behavior.
YOUR_AFTER_TAX_401K_PCT = 0.0

# Expense-sharing for brokerage attribution (results-neutral except a small LTCG
# timing effect). False (default) = the couple splits ALL living expenses evenly,
# each banking their own remainder in their own brokerage. True = the PRIMARY
# covers the full mortgage/housing and only the REST is split evenly (car
# purchases are a separate household lump-sum outflow, unaffected either way).
PRIMARY_PAYS_HOUSING = False
# Income breakdown (today's $ — UI Income Summary fields)
YOUR_BASE_SALARY = 45_000  # matches YOUR_COMPENSATION_BY_AGE[25]['base'] (median-worker persona)
YOUR_BONUS_AMOUNT = 0
YOUR_RSU_AMOUNT = 0
# Taxable income that isn't pay (rent, interest, side work): taxed as ordinary
# income but not subject to FICA, flat in today's dollars, and received only
# while you work (it stops at retirement).
YOUR_OTHER_INCOME = 0
YOUR_ESPP_PCT = 0.00             # ESPP is rare outside public tech companies
YOUR_ESPP_DISCOUNT = 0.00

# -----------------------------------------------------------------------------
# INFLATION-ADJUSTED CONTRIBUTION LIMITS
# -----------------------------------------------------------------------------
# Base year limits (2026, IRS Notice 2025-67 and Rev. Proc. 2025-19). In the
# model's all-real frame they are held flat at these values (see below).
LIMITS_BASE_YEAR = 2026
CONTRIBUTION_LIMITS_2026 = {
    '401k': 24_500,
    '401k_total': 72_000,   # 415(c) total additions limit: employee + employer + after-tax
    '401k_catchup': 8_000,  # Additional for age 50+
    '401k_supercatchup': 11_250,  # Replaces the 50+ catch-up at ages 60-63 (SECURE 2.0)
    'ira': 7_500,
    'ira_catchup': 1_100,   # Additional for age 50+
    'hsa_family': 8_750,
    'hsa_individual': 4_400,
    'hsa_catchup': 1_000,   # Additional for age 55+ (not indexed)
}

# IRS typically adjusts limits in ~$500 increments for inflation. In the model's
# ALL-REAL (today's-dollars) frame, general inflation does not grow any nominal
# quantity, and IRS limits are indexed to CPI -- so in real terms they are held
# constant at their base-year values (real-excess growth of contribution limits is ~0).
CONTRIBUTION_LIMIT_INFLATION_RATE = 0.0

def get_inflation_adjusted_limit(limit_type: str, years_from_base: int) -> float:
    """
    Calculate inflation-adjusted contribution limit.

    Args:
        limit_type: Type of limit ('401k', 'ira', 'hsa_family', etc.)
        years_from_base: Number of years from LIMITS_BASE_YEAR

    Returns:
        Inflation-adjusted limit rounded to nearest $500 (like IRS does)

    """
    if limit_type not in CONTRIBUTION_LIMITS_2026:
        return 0

    base_limit = CONTRIBUTION_LIMITS_2026[limit_type]

    # No adjustment to make -> return the statutory base UNROUNDED. Rounding an
    # unadjusted limit corrupts the limits that aren't $500 multiples (hsa_family
    # 8,750 -> 9,000, letting a family HSA be funded $250/yr over the legal max;
    # ira_catchup 1,100 -> 1,000, truncating a legal contribution).
    if years_from_base == 0 or CONTRIBUTION_LIMIT_INFLATION_RATE == 0:
        return base_limit

    adjusted = base_limit * ((1 + CONTRIBUTION_LIMIT_INFLATION_RATE) ** years_from_base)

    # Round to nearest $500 (IRS convention)
    return round(adjusted / 500) * 500


def _catchup_401k(your_age: int, years_from_base: int) -> float:
    """401(k) catch-up for ``your_age``: the regular one from 50, the larger
    "super" one instead of it at 60-63."""
    if your_age < 50:
        return 0
    if 60 <= your_age <= 63:
        return get_inflation_adjusted_limit('401k_supercatchup', years_from_base)
    return get_inflation_adjusted_limit('401k_catchup', years_from_base)


def get_401k_limit(your_age: int, year: int) -> float:
    """Get 401k contribution limit for a given year and age."""
    years_from_base = year - LIMITS_BASE_YEAR
    return (get_inflation_adjusted_limit('401k', years_from_base)
            + _catchup_401k(your_age, years_from_base))

# SECURE 2.0 Roth catch-up (from 2026): someone whose FICA wages from the
# employer in the PRIOR year passed this threshold must make any 401(k)
# catch-up (50+, and the 60-63 super catch-up) as Roth, after tax. $150,000 is
# the IRS figure for 2026 (2025 wages; $145,000 indexed). Indexed, so flat in
# today's dollars. The engine has no separate Roth 401(k) account: those dollars
# go to the Roth account (``your_roth_ira`` / ``partner_roth_ira``), which is
# taxed the same way (tax-free growth, Roth withdrawal order). False = the
# catch-up stays pre-tax for everyone (the earlier results).
MODEL_ROTH_CATCHUP_RULE = True
ROTH_CATCHUP_WAGE_THRESHOLD = 150_000


def roth_catchup_amount(deferral: float, age: int, year: int, prior_year_wages: float) -> float:
    """The part of a year's 401(k) deferral that must go in as Roth: the
    amount above the regular limit (the catch-up), when the prior year's FICA
    wages passed ROTH_CATCHUP_WAGE_THRESHOLD. 0 otherwise."""
    if not MODEL_ROTH_CATCHUP_RULE or age < 50:
        return 0.0
    if float(prior_year_wages or 0.0) <= ROTH_CATCHUP_WAGE_THRESHOLD:
        return 0.0
    regular = get_inflation_adjusted_limit('401k', year - LIMITS_BASE_YEAR)
    return max(0.0, float(deferral or 0.0) - regular)


def get_ira_limit(your_age: int, year: int) -> float:
    """Get IRA contribution limit for a given year and age."""
    years_from_base = year - LIMITS_BASE_YEAR
    base_limit = get_inflation_adjusted_limit('ira', years_from_base)
    if your_age >= 50:
        base_limit += get_inflation_adjusted_limit('ira_catchup', years_from_base)
    return base_limit


def get_401k_total_limit(your_age: int, year: int) -> float:
    """415(c) total 401(k) additions limit (employee deferral + employer match +
    after-tax) for a given year/age. The 'mega backdoor Roth' after-tax room is
    this limit minus the employee deferral and the employer match."""
    years_from_base = year - LIMITS_BASE_YEAR
    return (get_inflation_adjusted_limit('401k_total', years_from_base)
            + _catchup_401k(your_age, years_from_base))

def get_hsa_limit(your_age: int, year: int, is_family: bool = True) -> float:
    """Get HSA contribution limit for a given year and age."""
    years_from_base = year - LIMITS_BASE_YEAR
    limit_type = 'hsa_family' if is_family else 'hsa_individual'
    base_limit = get_inflation_adjusted_limit(limit_type, years_from_base)
    if your_age >= 55:
        base_limit += get_inflation_adjusted_limit('hsa_catchup', years_from_base)
    return base_limit


def hsa_is_family() -> bool:
    """Family HSA coverage: a partner or at least one child in the plan.

    A single filer with no children is self-only (half the family limit). This
    is the one rule the engine, Auto-allocate and the Max out buttons share
    (ui/utils/planner_max.hsa_family applies it to an overrides dict)."""
    return has_partner() or bool(normalize_children(CHILDREN))

# Flat STATE income tax rate for STATE_CHOICE "Other" (a state you'd rather
# describe by one rate): applied to income above the federal standard
# deduction, with Social Security exempt as in most states.
YOUR_MARGINAL_TAX_RATE = 0.05

# State of residence for state income tax. One of:
#   a two-letter code ("CA", "NY", "TX", "DC", ...) -> that state's 2026 tax
#       table in state_tax_data.py (brackets by filing status, deductions,
#       Social Security and retirement-income rules)
#   "No state tax"  -> no state income tax (legacy; same as picking TX/FL/...)
#   "Other"         -> flat rate YOUR_MARGINAL_TAX_RATE
# Unknown values fall back to "CA" (the historical default).
STATE_CHOICE = "CA"

# State whose income tax applies to RETIREMENT-phase withdrawals, Roth conversions
# and RMDs (the portfolio's tax model). None = the same as STATE_CHOICE, so every
# existing plan is unchanged. Working-year tax always uses STATE_CHOICE. The UI's
# "Freedom milestones" check sets it to test retiring in another place while the
# working years stay where you live now. Same value forms as STATE_CHOICE.
RETIREMENT_STATE_CHOICE = None

# -----------------------------------------------------------------------------
# COMPLETE SAVINGS CALCULATION
# -----------------------------------------------------------------------------
# Primary user's total annual savings includes:
# - 401k contribution + employer match
# - HSA contribution + employer match
# - Backdoor Roth
# - ESPP
# - Remaining to brokerage (from "saved after living expenses")

def calculate_your_total_savings(age: int) -> float:
    """Calculate primary user's TOTAL savings including all tax-advantaged accounts."""
    if age in YOUR_COMPENSATION_BY_AGE:
        comp = YOUR_COMPENSATION_BY_AGE[age]
        base_salary = comp['base']
        saved_to_taxable = comp['saved']  # After-tax savings to brokerage/ESPP/Roth

        # Add pre-tax savings that aren't in the "saved" number
        total = (
            saved_to_taxable +           # Brokerage, ESPP, Backdoor Roth
            YOUR_401K_CONTRIBUTION +      # Your 401k
            min(YOUR_401K_CONTRIBUTION, base_salary * YOUR_401K_MATCH_PCT) +  # match
            YOUR_HSA_TOTAL                # HSA (you + employer)
        )
        return total
    else:
        # Beyond the table, project forward with salary growth rate.
        last_known_age = max(YOUR_COMPENSATION_BY_AGE.keys())
        last_known = calculate_your_total_savings(last_known_age)
        years_beyond = age - last_known_age
        return last_known * ((1 + YOUR_SALARY_GROWTH_RATE) ** years_beyond)

# -----------------------------------------------------------------------------
# PARTNER INCOME
# -----------------------------------------------------------------------------
# Default: median US 25-year-old individual income ~$42,000 (slightly below
# primary user to reflect typical spread in partner earnings).
# PARTNER_SALARY is the partner's BASE pay; the engine adds PARTNER_BONUS_AMOUNT
# + PARTNER_RSU_AMOUNT (wages) and PARTNER_OTHER_INCOME (not wages), all grown
# at PARTNER_SALARY_GROWTH_RATE except other income (flat).
PARTNER_SALARY = 42_000
PARTNER_SALARY_GROWTH_RATE = 0.02  # Modest real wage growth

# Partner's contributions
PARTNER_401K_CONTRIBUTION = 2_500  # ~6% of salary (median contribution)
# Partner's employer match, same rule as YOUR_401K_MATCH_PCT: dollar for dollar
# on the partner's deferral, up to this % of the partner's base pay.
PARTNER_401K_MATCH_PCT = 0.0       # Many jobs have no match
# Roth IRA, limited by earned income and the IRA limit. No income phase-out: above
# the direct-Roth range it is a backdoor Roth, as YOUR_BACKDOOR_ROTH is for you.
# The split matters for withdrawability: the direct part is contribution
# basis (reachable any time), the backdoor part is a nontaxable conversion
# layer (reachable penalty-free, but only in conversion order, behind any
# older unseasoned taxable conversion) -- exactly as your backdoor is kept.
PARTNER_ROTH_CONTRIBUTION = 2_000
PARTNER_BROKERAGE_CONTRIBUTION = 0 # Annual partner after-tax savings to brokerage

# -----------------------------------------------------------------------------
# SAVINGS ALLOCATION MODE
# -----------------------------------------------------------------------------
# Controls how each working year's after-tax income is invested. These are
# REAL module attributes (not just UI keys) so UI overrides reach the engine
# via sim_runner._apply_overrides (which only sets attrs that already exist on
# the config module).
#   - "Auto-allocate (recommended)"  (SAVINGS_MODE.startswith("Auto")): each
#     working year sweeps ALL un-spent after-tax income into the taxable
#     brokerage (household after-tax income - living expenses - after-tax
#     electives). The flat *_BROKERAGE_CONTRIBUTION knobs act as a FLOOR.
#   - Any other value ("Manual", etc.): keep the legacy flat-override behavior
#     (invest exactly YOUR/PARTNER_BROKERAGE_CONTRIBUTION, no surplus sweep).
SAVINGS_MODE = "Auto-allocate (recommended)"
# In the all-real (today's-dollars) auto sweep this flag is inherently
# subsumed: income already grows in real terms via YOUR_COMPENSATION_BY_AGE and
# the partner salary growth rate, so the swept residual scales up on its own.
# Kept as a real attribute only so the UI override plumbs through cleanly.
SAVINGS_INFLATION_ADJUST = True
# Partner income breakdown (today's $)
PARTNER_BASE_SALARY = 42_000
PARTNER_BONUS_AMOUNT = 0
PARTNER_RSU_AMOUNT = 0
PARTNER_OTHER_INCOME = 0

# Partner's spending and taxes
# FOOTGUN: there are TWO independent partner-spend knobs in this file that are
# NOT wired together - changing one does not change the other:
#   - PARTNER_MONTHLY_SPENDING (below): consumed only by
#     calculate_partner_total_savings() to net partner's own savings/brokerage
#     contribution (partner's personal budget math).
#   - PARTNER_OTHER_MONTHLY (below, in DETAILED EXPENSE MODELING): consumed by
#     granular_nonhousing_annual() / CURRENT_ANNUAL_EXPENSES /
#     BASE_RETIREMENT_EXPENSES_NO_MORTGAGE to add partner's spending into the
#     household expense totals the engine actually simulates against.
# If you intend to change "how much the partner spends," you likely need to
# update BOTH constants to keep them consistent.
PARTNER_MONTHLY_SPENDING = 1_500
PARTNER_ANNUAL_SPENDING = PARTNER_MONTHLY_SPENDING * 12

def calculate_partner_total_savings(salary: float, years_from_now: int, married: bool = False) -> float:
    """
    Calculate partner's TOTAL annual savings including 401k (standalone helper;
    the engine uses account_simulation.working_year_cashflow).

    Taxes come from working_year_taxes on the partner's pay alone (a joint
    return when ``married``, else Single). The direct Roth is limited by the
    Roth income phase-out for that return, not dropped at marriage.
    """
    # 401k is always contributed (pre-tax), but never more than the pay itself
    savings_401k = min(float(PARTNER_401K_CONTRIBUTION), max(0.0, float(salary)))

    status = _FILING_MFJ if married else _FILING_SINGLE
    taxes = working_year_taxes(partner_wages=salary, partner_401k=savings_401k,
                               status=status, partner=True, children_under_17=0)
    after_tax = taxes["partner"]["take_home"]

    roth = max(0.0, min(float(PARTNER_ROTH_CONTRIBUTION), salary - savings_401k))

    # What goes to brokerage after spending
    to_brokerage = max(0, after_tax - roth - PARTNER_ANNUAL_SPENDING)

    # Total savings = 401k + Roth + brokerage
    return savings_401k + roth + to_brokerage

# -----------------------------------------------------------------------------
# DETAILED EXPENSE MODELING
# -----------------------------------------------------------------------------

# Current monthly expenses (defaults: median 25-year-old renter household)
# Median asking rent for a 1-bedroom in the US: ~$1,500/mo. Split between two
# earners in shared living. No mortgage at simulation start (most 25yos rent).
# MORTGAGE_MONTHLY is today's ALL-IN payment (principal + interest + property
# tax + insurance). The engine works in today's dollars: the escrow part
# (HOME_VALUE x HOME_CARRYING_COST_PCT) stays flat, while the fixed-rate
# principal and interest stays the same in dollars and so costs a little less
# each year after EXPECTED_INFLATION (mortgage_real_annual). The loan balance
# amortizes in dollars of the day and is deflated the same way.
MORTGAGE_MONTHLY = 0
MORTGAGE_ANNUAL = MORTGAGE_MONTHLY * 12
MORTGAGE_YEARS_REMAINING = 0  # No mortgage at start

UTILITIES_MONTHLY = 150
UTILITIES_ANNUAL = UTILITIES_MONTHLY * 12

# Monthly rent for RENTERS (no home, no mortgage). Layered into living expenses
# by ``rent_annual()`` / ``calculate_annual_expenses`` so a renter's housing cost
# is not silently dropped. Owners (HOME_VALUE > 0 or MORTGAGE_MONTHLY > 0) use the
# mortgage term instead and this is ignored. Real cfg attribute (finding #6) so
# the UI's "Monthly rent" slider reaches the engine instead of being dropped by
# the hasattr() gate in sim_runner._apply_overrides.
SPEND_RENT_MONTHLY = 0

# Property tax + homeowners insurance, as an annual fraction of the CURRENT
# home's value (HOME_VALUE; NEW_HOME_VALUE after a house move). MORTGAGE_MONTHLY
# and NEW_MORTGAGE_MONTHLY are ALL-IN payments that already bundle this escrow,
# so it is charged ONLY in years the household owns a home but makes no mortgage
# payment (loan paid off, or never had one). Left out, housing fell to $0 at
# payoff although tax + insurance continue for life. Flat in real (today's)
# dollars: it tracks prices. The same rate splits an all-in payment into this
# escrow part and the fixed-rate principal and interest (mortgage_escrow_annual). Same 1.35% default as the UI's
# NEW_HOME_ESCROW_PCT, which config_builder translates onto this key so one
# input drives both. Renters are unaffected (home value 0).
# Set MODEL_HOME_CARRYING_COST_AFTER_PAYOFF False to reproduce the pre-fix
# behaviour.
HOME_CARRYING_COST_PCT = 0.0135
MODEL_HOME_CARRYING_COST_AFTER_PAYOFF = True

# Primary user's share of household living expenses (rent, food, lifestyle).
# ~$900 half-share of rent + ~$500 food + ~$600 other = ~$2,000/mo.
YOUR_OTHER_MONTHLY = 2_000
YOUR_OTHER_ANNUAL = YOUR_OTHER_MONTHLY * 12

# FOOTGUN: this is the OTHER independent partner-spend knob (see
# PARTNER_MONTHLY_SPENDING above for the full explanation). This one - not
# PARTNER_MONTHLY_SPENDING - is what actually feeds CURRENT_ANNUAL_EXPENSES,
# BASE_RETIREMENT_EXPENSES_NO_MORTGAGE, and granular_nonhousing_annual(), i.e.
# the household expense totals the simulation engine consumes.
PARTNER_OTHER_MONTHLY = 1_500
# Note: Partner's personal spending is already captured in the partner savings
# calculation above, so it contributes to CURRENT_ANNUAL_EXPENSES only once.

# -----------------------------------------------------------------------------
# GRANULAR NON-HOUSING SPENDING CATEGORIES (preferred source of truth)
# -----------------------------------------------------------------------------
# These six monthly categories are what the UI's Expenses section lets the user
# edit directly. When ANY of them is set (non-None), the engine derives BOTH the
# current and retirement non-housing living-expense totals from their sum
# (x12) + partner spending, superseding the legacy YOUR_OTHER_MONTHLY /
# UTILITIES_MONTHLY bundle. When they are all left at None the engine falls back
# to the legacy keys so nothing else breaks.
#
# Housing (mortgage / rent) is handled separately and is NOT part of this base.
SPEND_UTILITIES_MONTHLY = None
SPEND_FOOD_MONTHLY = None
SPEND_TRANSPORT_MONTHLY = None
SPEND_HEALTH_MONTHLY = None
SPEND_DISCRETIONARY_MONTHLY = None
SPEND_OTHER_MONTHLY = None

# Order matters only for readability; membership drives the "present" check.
_GRANULAR_SPEND_KEYS = (
    "SPEND_UTILITIES_MONTHLY",
    "SPEND_FOOD_MONTHLY",
    "SPEND_TRANSPORT_MONTHLY",
    "SPEND_HEALTH_MONTHLY",
    "SPEND_DISCRETIONARY_MONTHLY",
    "SPEND_OTHER_MONTHLY",
)


def granular_nonhousing_annual():
    """Return the annual non-housing living-expense base from the granular
    SPEND_* categories, or ``None`` when no granular category is present.

    Base = sum(six SPEND_* monthly categories) * 12 + partner spending * 12.

    Housing (mortgage/rent) is intentionally excluded; it is layered on
    separately by ``calculate_annual_expenses`` and CURRENT_ANNUAL_EXPENSES.
    Partner spending mirrors the legacy formula's PARTNER_OTHER_MONTHLY term so
    the household total stays complete. Returns ``None`` when every granular
    category is unset (None) so callers can fall back to the legacy keys.
    """
    present = [globals().get(k) for k in _GRANULAR_SPEND_KEYS]
    if all(v is None for v in present):
        return None
    monthly = sum(float(v) for v in present if v is not None)
    return monthly * 12 + PARTNER_OTHER_MONTHLY * 12


# CURRENT_ANNUAL_EXPENSES (today's living + housing, ex-children) is set below,
# right after housing_annual() it is built from.

# -----------------------------------------------------------------------------
# LIFE EVENTS - CHILDREN
# -----------------------------------------------------------------------------
# One entry per child; an empty list is a child-free household. Each child:
#   years_until_birth    years from now until the child is born; negative =
#                        already born (-5 is a 5-year-old today)
#   monthly_cost         what the child costs each month while living at home
#                        (today's dollars; grows with the childcare factor)
#   childcare_monthly    paid childcare each month in the child's first
#                        CHILDCARE_END_AGE years, on top of monthly_cost (today's
#                        dollars; grows with the childcare factor). 0 = none.
#   leaves_home_age      the child's age when those costs stop
#   college_annual_cost  one year of college (today's dollars)
#   college_years        years of college, starting at COLLEGE_START_AGE
#   college_funding_pct  share of college you pay (0-1), saved in the child's own
#                        529 from birth and then spent from it. 0 = none.
# A field left out takes its CHILD_DEFAULTS value. Defaults: two children, born
# in 3 and 6 years (median age at first birth in the US is ~27-28), $2,100/mo
# for the first and $1,400/mo more for the second, no college funding.
CHILD_DEFAULTS = {
    "years_until_birth": 0,
    "monthly_cost": 0,
    "childcare_monthly": 0,
    "leaves_home_age": 18,
    "college_annual_cost": 40_000,
    "college_years": 4,
    "college_funding_pct": 0.0,
}
CHILDREN = [
    {"years_until_birth": 3, "monthly_cost": 2_100, "leaves_home_age": 18,
     "college_annual_cost": 40_000, "college_years": 4, "college_funding_pct": 0.0},
    {"years_until_birth": 6, "monthly_cost": 1_400, "leaves_home_age": 18,
     "college_annual_cost": 40_000, "college_years": 4, "college_funding_pct": 0.0},
]

# Paid childcare (a child's childcare_monthly) runs from birth up to this age.
# Infant, toddler and preschool care; school-age care is not modeled.
CHILDCARE_END_AGE = 5

# College starts at this age for every child; 529 saving runs from birth to it.
COLLEGE_START_AGE = 18


def _child(child: dict, field: str):
    """One field of a child entry, CHILD_DEFAULTS filling any gap."""
    value = child.get(field)
    return CHILD_DEFAULTS[field] if value is None else value


def child_birth_ages() -> list:
    """Each child's birth age, in the PRIMARY's age terms (CHILDREN order)."""
    return [YOUR_AGE + _child(c, "years_until_birth") for c in CHILDREN]


def children_at_home_ages(your_age: int) -> list:
    """Ages of the children living at home when the primary is ``your_age``.

    Same rule calculate_child_expenses encodes: each child is in the household
    from birth until their leaves_home_age. Empty for a child-free household
    and after every child has left.
    """
    years = your_age - YOUR_AGE
    ages = []
    for c in CHILDREN:
        age = years - _child(c, "years_until_birth")
        if 0 <= age < _child(c, "leaves_home_age"):
            ages.append(age)
    return ages


def calculate_child_expenses(your_age: int) -> float:
    """Annual cost of the children living at home when the primary is
    ``your_age``: each child's monthly_cost x 12, from birth until they leave, plus
    their childcare_monthly x 12 while under CHILDCARE_END_AGE."""
    years = your_age - YOUR_AGE
    total = 0.0
    for c in CHILDREN:
        age = years - _child(c, "years_until_birth")
        if 0 <= age < _child(c, "leaves_home_age"):
            total += _child(c, "monthly_cost") * 12
            if age < CHILDCARE_END_AGE:
                total += _child(c, "childcare_monthly") * 12
    return total


def normalize_children(raw) -> list:
    """A clean copy of a children list: dict entries only, every field present."""
    if not isinstance(raw, (list, tuple)):
        return []
    return [{k: _child(c, k) for k in CHILD_DEFAULTS} for c in raw if isinstance(c, dict)]


# Older profiles described at most two children with the keys below (values =
# what the old config defaulted to). legacy_children() turns them into the
# equivalent CHILDREN list -- the second child costs what "both children" added
# over the first -- so an old profile gives the same results as before.
LEGACY_CHILD_KEYS = {
    "YEARS_UNTIL_FIRST_CHILD": 3,
    "YEARS_BETWEEN_CHILDREN": 3,
    "FIRST_CHILD_MONTHLY_COST": 2_100,
    "BOTH_CHILDREN_MONTHLY_COST": 3_500,
    "CHILD_LEAVES_HOME_AGE": 18,
    "COLLEGE_FUNDING_PCT": 0.0,
    "COLLEGE_ANNUAL_COST": 40_000,
    "COLLEGE_YEARS": 4,
}
# Old keys that were derived from the ones above (always recomputed, so a stored
# value never mattered), and the old "years until first child" that meant none.
_LEGACY_CHILD_DERIVED = ("FIRST_CHILD_ANNUAL_COST", "BOTH_CHILDREN_ANNUAL_COST",
                         "COLLEGE_TARGET_PER_CHILD", "SAVINGS_529_PER_CHILD_ANNUAL")
_LEGACY_NO_CHILDREN = 99


def legacy_children(values: dict) -> list:
    """The CHILDREN list equivalent to the old two-child keys in ``values``."""
    v = {k: (d if values.get(k) is None else values[k]) for k, d in LEGACY_CHILD_KEYS.items()}
    first = v["YEARS_UNTIL_FIRST_CHILD"]
    if first >= _LEGACY_NO_CHILDREN:
        return []
    shared = {"leaves_home_age": v["CHILD_LEAVES_HOME_AGE"],
              "college_annual_cost": v["COLLEGE_ANNUAL_COST"],
              "college_years": v["COLLEGE_YEARS"],
              "college_funding_pct": v["COLLEGE_FUNDING_PCT"]}
    one, both = v["FIRST_CHILD_MONTHLY_COST"], v["BOTH_CHILDREN_MONTHLY_COST"]
    return [
        {"years_until_birth": first, "monthly_cost": one, **shared},
        {"years_until_birth": first + v["YEARS_BETWEEN_CHILDREN"],
         "monthly_cost": max(0, both - one), **shared},
    ]


def children_in(values: dict) -> list:
    """The children an overrides dict describes: its CHILDREN, else its old
    two-child keys, else this config's CHILDREN. Always a fresh, clean list."""
    if values.get("CHILDREN") is not None:
        return normalize_children(values["CHILDREN"])
    if any(k in values for k in LEGACY_CHILD_KEYS):
        return normalize_children(legacy_children(values))
    return normalize_children(CHILDREN)


def migrate_legacy_overrides(values: dict) -> dict:
    """``values`` updated to today's keys, so an old saved profile still loads
    and gives the same results: the two-child keys become CHILDREN (a CHILDREN
    entry already there wins) and the retired wedding flag is dropped. Returns
    ``values`` itself when there is nothing to change."""
    stale = [k for k in (*LEGACY_CHILD_KEYS, *_LEGACY_CHILD_DERIVED, "YEARS_UNTIL_WEDDING")
             if k in values]
    if not stale:
        return values
    out = {k: v for k, v in values.items() if k not in stale}
    if "CHILDREN" not in out and any(k in values for k in (*LEGACY_CHILD_KEYS,
                                                           *_LEGACY_CHILD_DERIVED)):
        out["CHILDREN"] = legacy_children(values)
    return out

# -----------------------------------------------------------------------------
# 529 COLLEGE SAVINGS
# -----------------------------------------------------------------------------
# Per child, opt-in through college_funding_pct: the household saves that share
# of college_annual_cost x college_years into the child's own 529, spread evenly
# from birth to COLLEGE_START_AGE, then pays that share of each college year from
# it (the household budget covers anything the 529 can't).


def college_target(child: dict) -> float:
    """The part of this child's college the household pays (today's dollars)."""
    return (_child(child, "college_annual_cost") * _child(child, "college_years")
            * _child(child, "college_funding_pct"))


def child_529_contributions(your_age: int) -> list:
    """This year's 529 saving for each child (CHILDREN order): the child's
    college_target spread evenly from birth until COLLEGE_START_AGE."""
    years = your_age - YOUR_AGE
    return [college_target(c) / COLLEGE_START_AGE
            if 0 <= years - _child(c, "years_until_birth") < COLLEGE_START_AGE else 0.0
            for c in CHILDREN]


def calculate_529_contribution(your_age: int) -> float:
    """Total 529 saving this year, across all children."""
    return sum(child_529_contributions(your_age))


def calculate_college_expenses(your_age: int) -> dict:
    """This year's college bill the household pays, per child.

    Returns ``{'child1': ..., 'child2': ..., 'total': ...}``: one key per child in
    CHILDREN order (matching the engine's ``childN_529`` accounts) plus the sum.
    College runs from COLLEGE_START_AGE for the child's college_years.
    """
    years = your_age - YOUR_AGE
    expenses = {}
    for i, c in enumerate(CHILDREN, 1):
        age = years - _child(c, "years_until_birth")
        cost = 0.0
        if COLLEGE_START_AGE <= age < COLLEGE_START_AGE + _child(c, "college_years"):
            cost = _child(c, "college_annual_cost") * _child(c, "college_funding_pct")
        expenses[f"child{i}"] = cost
    expenses["total"] = sum(expenses.values())
    return expenses

def has_mortgage(your_age: int) -> bool:
    """Check if mortgage is still being paid."""
    mortgage_payoff_age = YOUR_AGE + MORTGAGE_YEARS_REMAINING
    return your_age < mortgage_payoff_age


def is_renter() -> bool:
    """True when the household rents (no home value AND no mortgage payment).

    Renters have no mortgage term in the expense model, so their housing cost
    (SPEND_RENT_MONTHLY) must be layered on separately — otherwise it is
    silently dropped (finding #6). Owners are modeled via the mortgage term.
    """
    home_value = float(globals().get("HOME_VALUE", 0) or 0)
    return home_value == 0 and MORTGAGE_MONTHLY == 0


def rent_annual(your_age: int) -> float:
    """Annual rent for a renter, else 0.

    Rent is a constant (today's-dollars) living cost that runs for the whole
    horizon (renters do not "pay off" housing the way owners retire a mortgage).
    Owners return 0 here because their housing is the mortgage term. A planned
    purchase (HOME_EVENTS) ends it: the engine then swaps this whole housing
    term for its own (``AccountPortfolio.housing_expense_for_age``).
    """
    if is_renter():
        return SPEND_RENT_MONTHLY * 12
    return 0.0


def home_carrying_cost_annual(home_value: float, pct=None) -> float:
    """Annual property tax + insurance on an owned home worth ``home_value``.

    Callers charge this only for years with NO mortgage payment (the all-in
    payment already includes escrow). 0 for renters (value 0) and when
    MODEL_HOME_CARRYING_COST_AFTER_PAYOFF is off. ``pct`` is the home's own
    rate (a HOME_EVENTS purchase may carry one); None = HOME_CARRYING_COST_PCT.
    """
    if not globals().get("MODEL_HOME_CARRYING_COST_AFTER_PAYOFF", False):
        return 0.0
    rate = HOME_CARRYING_COST_PCT if pct is None else max(0.0, float(pct))
    return max(0.0, float(home_value or 0)) * rate


def cpi_index(your_age: float, start_age=None, inflation=None) -> float:
    """General price level at ``your_age``, 1.0 at ``start_age`` (default
    YOUR_AGE), growing by ``inflation`` (default EXPECTED_INFLATION) a year.

    The engine works in today's dollars. A NOMINAL-fixed amount (a fixed-rate
    loan's payment or balance) is worth ``nominal / cpi_index(age)`` of them;
    a today's-dollar amount paid at ``age`` is ``real * cpi_index(age)``
    dollars of the day. The same yearly deflator as the debts
    (debts.real_schedule): plan year y counts at (1 + inflation) ** y.
    """
    start = YOUR_AGE if start_age is None else start_age
    years = float(your_age) - float(start)
    if years <= 0:
        return 1.0
    infl = EXPECTED_INFLATION if inflation is None else inflation
    # Bounded so a damaged input can't overflow or go negative (the app's
    # slider is 0-10%).
    infl = min(max(float(infl or 0.0), -0.5), 1.0)
    return (1.0 + infl) ** years


def mortgage_escrow_annual(all_in_annual: float, home_value: float, pct=None) -> float:
    """The property tax + insurance inside an all-in mortgage payment: the home's
    value times its carrying rate (``pct``; None = HOME_CARRYING_COST_PCT),
    never more than the payment itself. The same figure the home costs once
    the loan is paid off (home_carrying_cost_annual)."""
    rate = HOME_CARRYING_COST_PCT if pct is None else max(0.0, float(pct))
    return min(max(0.0, float(all_in_annual or 0.0)),
               max(0.0, float(home_value or 0.0)) * rate)


def deflate_loan_payment(all_in_annual: float, escrow_annual: float, deflator: float) -> float:
    """An all-in loan payment in today's dollars: the escrow part tracks prices
    (flat in today's dollars), the principal-and-interest rest is fixed in
    nominal dollars and so is scaled by ``deflator`` (cpi at the loan's start
    / cpi now). A deflator of 1 returns the payment unchanged, so with no
    inflation every result is exactly what it was before this conversion."""
    if deflator == 1.0:
        return all_in_annual
    all_in = max(0.0, float(all_in_annual or 0.0))
    escrow = min(all_in, max(0.0, float(escrow_annual or 0.0)))
    return escrow + (all_in - escrow) * deflator


def mortgage_real_annual(all_in_annual: float, home_value: float, your_age: float,
                         origin_age=None, pct=None) -> float:
    """What an all-in annual mortgage payment costs at ``your_age``, in today's
    dollars. Property tax + insurance (mortgage_escrow_annual) stay flat; the
    fixed-rate principal and interest, set in the dollars of ``origin_age``
    (when the loan began; None = today), lose general inflation every year.
    """
    start = YOUR_AGE if origin_age is None else origin_age
    deflator = cpi_index(start) / cpi_index(your_age)
    return deflate_loan_payment(all_in_annual,
                                mortgage_escrow_annual(all_in_annual, home_value, pct), deflator)


def owner_housing_annual(your_age: int) -> float:
    """Config-path owner housing at ``your_age``: the all-in mortgage while it is
    being paid (today's dollars, see mortgage_real_annual), else the carrying
    cost of HOME_VALUE (no rent).
    """
    if has_mortgage(your_age):
        return mortgage_real_annual(MORTGAGE_ANNUAL, globals().get("HOME_VALUE", 0), your_age)
    return home_carrying_cost_annual(globals().get("HOME_VALUE", 0))


def housing_annual(your_age: int) -> float:
    """Config-path housing term ``calculate_annual_expenses`` adds at ``your_age``
    (today's dollars): the all-in mortgage while it is being paid (its fixed
    principal and interest shrinking with inflation, see mortgage_real_annual),
    else rent (renters) plus the owner's post-payoff carrying cost. Single
    source for both the expense total and the guardrails' fixed housing slice.
    It describes today's home for the whole plan; with a housing timeline the
    engine replaces it year by year with ``AccountPortfolio.housing_expense_for_age``.
    """
    if has_mortgage(your_age):
        return mortgage_real_annual(MORTGAGE_ANNUAL, globals().get("HOME_VALUE", 0), your_age)
    return rent_annual(your_age) + home_carrying_cost_annual(globals().get("HOME_VALUE", 0))


def current_annual_expenses() -> float:
    """Today's household spending, excluding children: the non-housing living
    base (granular SPEND_* categories when any are set, else the legacy
    bundle, plus partner spending) plus today's housing -- the mortgage while it
    is being paid, RENT for a renter, else the owner's carrying cost
    (``housing_annual``). Leaving housing out for renters understated this by
    the whole rent and sized the FI-number grid and emergency-fund months too
    small. Consumer debts (DEBTS) are not part of it; the engine adds them."""
    granular = granular_nonhousing_annual()
    if granular is None:
        granular = UTILITIES_ANNUAL + YOUR_OTHER_ANNUAL + PARTNER_OTHER_MONTHLY * 12
    return granular + housing_annual(YOUR_AGE)


# Total current expenses (includes partner's personal spending so the
# household total is complete).
CURRENT_ANNUAL_EXPENSES = current_annual_expenses()


# -----------------------------------------------------------------------------
# RETIREMENT EXPENSE MODELING
# -----------------------------------------------------------------------------

# Base retirement expenses (today's dollars, EXCLUDING mortgage).
# This is combined "other" spending + utilities for the household. Prefers the
# granular SPEND_* categories when present (so editing them in the UI flows into
# retirement spending); falls back to the legacy YOUR_OTHER / UTILITIES bundle.
BASE_RETIREMENT_EXPENSES_NO_MORTGAGE = (
    granular_nonhousing_annual()
    if granular_nonhousing_annual() is not None
    else (
        YOUR_OTHER_ANNUAL +
        UTILITIES_ANNUAL +
        PARTNER_OTHER_MONTHLY * 12
    )
)

# Healthcare increase in retirement (estimate, used by simple expense model).
HEALTHCARE_INCREASE_ANNUAL = 12_000
MEDICARE_AGE = 65
HEALTHCARE_INCREASE_PRE_MEDICARE = 15_000

# Retirement lifestyle: extra travel/hobby spending in the first years of
# retirement ("go-go years"), then lower day-to-day spending in later years.
# The app's Retirement section sets all of these.
#
# Extra $/yr (today's dollars). None = by household size: $10,000 for two
# adults, two-thirds of that for one (shared costs like lodging don't halve).
EARLY_RETIREMENT_LEISURE_INCREASE = None
# The extra lasts from retirement until this age, and at least
# RETIREMENT_LEISURE_MIN_YEARS when you retire late.
EARLY_RETIREMENT_LEISURE_UNTIL_AGE = 70
RETIREMENT_LEISURE_MIN_YEARS = 5
# From this age (at least LATE_RETIREMENT_MIN_YEARS after retiring) living
# spending is LATE_RETIREMENT_LEISURE_DECREASE lower. Housing is not reduced:
# a mortgage or rent doesn't shrink because you travel less.
LATE_RETIREMENT_LEISURE_DECREASE = 0.15
LATE_RETIREMENT_START_AGE = 75
LATE_RETIREMENT_MIN_YEARS = 10
_LEISURE_TWO_ADULTS = 10_000
_LEISURE_ONE_ADULT_SHARE = 2.0 / 3.0

# Legacy name for notebook compatibility
LATE_RETIREMENT_EXPENSE_REDUCTION = LATE_RETIREMENT_LEISURE_DECREASE


def default_retirement_leisure(adults: int) -> float:
    """The go-go extra used when none is set, for a household of ``adults``."""
    return _LEISURE_TWO_ADULTS * (1.0 if adults >= 2 else _LEISURE_ONE_ADULT_SHARE)


def retirement_leisure_increase() -> float:
    """Extra early-retirement spending per year (today's dollars)."""
    if EARLY_RETIREMENT_LEISURE_INCREASE is not None:
        return float(EARLY_RETIREMENT_LEISURE_INCREASE)
    return default_retirement_leisure(2 if has_partner() else 1)


def retirement_leisure_end_age(retirement_age=None) -> int:
    """First age WITHOUT the go-go extra. ``None`` = the plain age rule."""
    end = int(EARLY_RETIREMENT_LEISURE_UNTIL_AGE)
    if retirement_age is not None:
        end = max(end, int(retirement_age) + int(RETIREMENT_LEISURE_MIN_YEARS))
    return end


def late_retirement_start_age(retirement_age=None) -> int:
    """First age with the later-years spending reduction."""
    start = int(LATE_RETIREMENT_START_AGE)
    if retirement_age is not None:
        start = max(start, int(retirement_age) + int(LATE_RETIREMENT_MIN_YEARS))
    return start


def late_retirement_factor(your_age: int, retirement_age=None) -> float:
    """What the later-years reduction leaves of non-housing living spending at
    ``your_age``: 1 - LATE_RETIREMENT_LEISURE_DECREASE from
    late_retirement_start_age, else 1. The engine
    (account_simulation.calculate_retirement_expenses) and the spending chart
    both apply it."""
    if your_age >= late_retirement_start_age(retirement_age):
        return 1 - LATE_RETIREMENT_LEISURE_DECREASE
    return 1.0


def expected_cost_growth(category: str, years: float) -> float:
    """Expected real growth of a category that outpaces general prices
    ('healthcare', 'childcare') after ``years`` plan years:
    (1 + INFLATION_REAL_EXCESS[category]) ** years. The engine draws the yearly
    rate around this mean (account_simulation.update_inflation_factors); a
    deterministic chart uses the mean."""
    return (1.0 + INFLATION_REAL_EXCESS.get(category, 0.0)) ** max(0.0, float(years))

# -----------------------------------------------------------------------------
# DYNAMIC SPENDING ADJUSTMENT (Guardrails)
# -----------------------------------------------------------------------------
# In reality, people adjust spending based on portfolio performance.
# This models "guardrails" - reducing discretionary spending when portfolio
# drops, optionally increasing it when the portfolio is well above target.

DYNAMIC_SPENDING_ENABLED = True

# Spending adjustment thresholds (based on portfolio performance vs target).
# Target = initial retirement portfolio adjusted for inflation.
# CONSERVATIVE DEFAULT: Cut when down, NO increase when up.
SPENDING_GUARDRAILS = {
    'floor_trigger': 0.70,      # If portfolio < 70% of target, cut spending
    'floor_reduction': 0.15,    # Cut discretionary by 15%
    'ceiling_trigger': 1.30,    # If portfolio > 130% of target, could spend more
    'ceiling_increase': 0.00,   # NO increase - stay at baseline (conservative)
}

# What portion of NON-HOUSING spending is "discretionary" (can be cut).
# Non-discretionary: utilities, healthcare, basic food (and all housing, below).
# Discretionary: travel, entertainment, dining out, hobbies.
DISCRETIONARY_EXPENSE_RATIO = 0.30

# Housing (mortgage while owed, post-payoff property tax + insurance, or rent)
# can't be cut in a downturn, so it is always in the FIXED part of spending and
# the guardrails only flex DISCRETIONARY_EXPENSE_RATIO x (expenses - housing).
# A single ratio of TOTAL spending over-states the cuttable slice in big-mortgage
# years and under-states it after payoff. Set False to reproduce the pre-fix
# behaviour (ratio applied to total expenses, housing included).
MODEL_GUARDRAILS_EXCLUDE_HOUSING = True

# Bounds on the combined (portfolio x return-based) multiplier applied to the
# discretionary slice: it never falls below MIN or rises above MAX of baseline
# discretionary spending.
GUARDRAIL_MIN_DISCRETIONARY_FACTOR = 0.60
GUARDRAIL_MAX_DISCRETIONARY_FACTOR = 1.40

# -----------------------------------------------------------------------------
# RETURN-BASED SPENDING ADJUSTMENT
# -----------------------------------------------------------------------------
# Adjust discretionary spending based on current year's market returns.
# Good years = spend more on travel/entertainment.
# Bad years = cut back on discretionary spending.
# Applied IN ADDITION to the portfolio-based guardrails above.

RETURN_BASED_SPENDING_ENABLED = True

# Return thresholds and spending adjustments.
# CONSERVATIVE DEFAULT: Cut in down years, NO increase in up years.
RETURN_BASED_SPENDING_RULES = {
    'excellent_return_threshold': 0.15,   # Returns >= 15%
    'excellent_spending_boost': 0.00,     # NO boost - stay at baseline

    'good_return_threshold': 0.08,        # Returns >= 8%
    'good_spending_boost': 0.00,          # NO boost - stay at baseline

    'poor_return_threshold': 0.00,        # Returns < 0%
    'poor_spending_cut': 0.10,            # Cut discretionary by 10%

    'bad_return_threshold': -0.10,        # Returns < -10%
    'bad_spending_cut': 0.20,             # Cut discretionary by 20%
}

def calculate_return_based_spending_adjustment(annual_return: float) -> float:
    """
    Calculate spending adjustment based on current year's market return.

    This allows for lifestyle flexibility:
    - Great market year? Take that extra vacation.
    - Bad market year? Stay home, cook more, skip the big trip.

    Args:
        annual_return: This year's portfolio return (e.g., 0.12 for 12%)

    Returns:
        Multiplier for discretionary expenses (e.g., 1.20 for +20%, 0.80 for -20%)
    """
    if not RETURN_BASED_SPENDING_ENABLED:
        return 1.0

    rules = RETURN_BASED_SPENDING_RULES

    # Check thresholds from best to worst
    if annual_return >= rules['excellent_return_threshold']:
        adjustment = 1.0 + rules['excellent_spending_boost']
    elif annual_return >= rules['good_return_threshold']:
        adjustment = 1.0 + rules['good_spending_boost']
    elif annual_return < rules['bad_return_threshold']:
        adjustment = 1.0 - rules['bad_spending_cut']
    elif annual_return < rules['poor_return_threshold']:
        adjustment = 1.0 - rules['poor_spending_cut']
    else:
        # Normal year - no adjustment
        adjustment = 1.0

    return adjustment

def calculate_spending_adjustment(current_portfolio: float, target_portfolio: float) -> float:
    """
    Calculate spending adjustment factor based on portfolio performance.

    Returns a multiplier (e.g., 0.95 = reduce spending by 5%).

    """
    if not DYNAMIC_SPENDING_ENABLED or target_portfolio <= 0:
        return 1.0

    ratio = current_portfolio / target_portfolio

    if ratio < SPENDING_GUARDRAILS['floor_trigger']:
        # Portfolio is down significantly - cut discretionary spending
        # Pure discretionary multiplier — the caller (_apply_spending_guardrails)
        # applies this to the DISCRETIONARY SLICE only, so scaling by
        # DISCRETIONARY_EXPENSE_RATIO here applied it twice (a configured 15% cut
        # landed as 1.35% of total spending instead of 4.5%).
        reduction = SPENDING_GUARDRAILS['floor_reduction']
        return 1.0 - reduction

    elif ratio > SPENDING_GUARDRAILS['ceiling_trigger']:
        # Portfolio is up significantly - can spend a bit more
        increase = SPENDING_GUARDRAILS['ceiling_increase']
        return 1.0 + increase

    return 1.0  # No adjustment needed

# Simplified retirement expense constant for basic notebook (uses detailed calc in account_simulation)
RETIREMENT_ANNUAL_EXPENSES = BASE_RETIREMENT_EXPENSES_NO_MORTGAGE

# -----------------------------------------------------------------------------
# RETIREMENT SPENDING MODE (finding #7)
# -----------------------------------------------------------------------------
# How the retirement living base is derived from today's living base:
#   "Same as today's expenses"  -> base unchanged (default; prior behavior)
#   "% of today's expenses"     -> base * RETIREMENT_SPENDING_PCT
#   "Absolute amount ($/yr)"    -> RETIREMENT_SPENDING_ABSOLUTE (overrides base)
# Only the non-housing, non-child LIVING base is affected — mortgage/rent,
# child costs, healthcare and the go-go-years vacation are layered on top as
# before. Real cfg attributes so the UI radio reaches the engine (was dropped
# by the hasattr() gate in sim_runner._apply_overrides).
RETIREMENT_SPENDING_MODE = "Same as today's expenses"
RETIREMENT_SPENDING_PCT = 0.80          # used when mode == "% of today's expenses"
RETIREMENT_SPENDING_ABSOLUTE = 0        # used when mode == "Absolute amount ($/yr)"


def retirement_living_base() -> float:
    """Return the retirement non-housing living base under RETIREMENT_SPENDING_MODE.

    Starts from BASE_RETIREMENT_EXPENSES_NO_MORTGAGE (today's living base) and:
      * "% of today's expenses"  -> scales it by RETIREMENT_SPENDING_PCT
      * "Absolute amount ($/yr)" -> replaces it with RETIREMENT_SPENDING_ABSOLUTE
      * anything else            -> leaves it unchanged ("same as today").
    Housing / child / healthcare / vacation are NOT part of this base; they are
    added separately by ``calculate_annual_expenses`` / the retirement path.
    """
    base = BASE_RETIREMENT_EXPENSES_NO_MORTGAGE
    mode = str(RETIREMENT_SPENDING_MODE)
    if mode.startswith("%"):
        return base * float(RETIREMENT_SPENDING_PCT)
    if mode.startswith("Absolute"):
        return float(RETIREMENT_SPENDING_ABSOLUTE)
    return base


# -----------------------------------------------------------------------------
# SPENDING LIFECYCLE PRESET (finding #11)
# -----------------------------------------------------------------------------
# The UI "lifecycle pattern" preset moves food / discretionary spending by age:
#   travel boom      discretionary +50% from retirement until the go-go years
#                    end (retirement_leisure_end_age), -20% from the later-years
#                    age (late_retirement_start_age);
#   conservative     discretionary -30% from the later-years age;
#   empty-nest       food + discretionary +30% while any child is at home, -25%
#                    once the last one has left (SPEND_EMPTY_NEST_AGE).
# The engine reads the preset NAME and computes the multiplier per year
# (lifecycle_multiplier), because the retirement-relative ages depend on the
# retirement age being simulated. The spending chart uses the same function.
# SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE ({category: {age: multiplier}}) is an
# explicit override for direct engine use; when non-empty it replaces the
# preset. sim_runner clears it so a stale dict in an old profile can't win.
SPEND_LIFECYCLE_PRESET = "Flat (no change)"
SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE = {}

LIFECYCLE_TRAVEL_BOOM = "Early-retirement travel boom, quieter later"
LIFECYCLE_SENIOR = "Conservative senior years"
LIFECYCLE_EMPTY_NEST = "Children then empty-nest"
_LIFECYCLE_CATEGORIES = ("SPEND_FOOD_MONTHLY", "SPEND_DISCRETIONARY_MONTHLY")


def empty_nest_age(start_age=None, end_age=None):
    """First age (yours) after the last child has left home, or None without
    children. Children who left before today count, so a household whose kids
    are grown is an empty nest from the start."""
    start = int(YOUR_AGE if start_age is None else start_age)
    end = int(PLAN_UNTIL_AGE if end_age is None else end_age)
    last = None
    for age in range(start - 60, end + 1):
        if children_at_home_ages(age):
            last = age
    return None if last is None else last + 1


# Derived from the children inputs (sim_runner._recompute_derived recomputes it).
SPEND_EMPTY_NEST_AGE = empty_nest_age()


def lifecycle_multiplier(category: str, your_age: int, retirement_age=None,
                         preset=None, retired: bool = True, kids_at_home=None,
                         empty_nest_from=...) -> float:
    """Multiplier the lifecycle ``preset`` applies to ``category`` at ``your_age``.

    ``retirement_age`` None = unknown: the go-go window then needs ``retired``
    and the later-years age falls back to the plain age rule. ``kids_at_home``
    and ``empty_nest_from`` default to children_at_home_ages / SPEND_EMPTY_NEST_AGE.
    """
    preset = SPEND_LIFECYCLE_PRESET if preset is None else preset
    if preset == LIFECYCLE_EMPTY_NEST:
        if category not in _LIFECYCLE_CATEGORIES:
            return 1.0
        if kids_at_home is None:
            kids_at_home = bool(children_at_home_ages(your_age))
        if kids_at_home:
            return 1.30
        nest = SPEND_EMPTY_NEST_AGE if empty_nest_from is ... else empty_nest_from
        return 0.75 if nest is not None and your_age >= nest else 1.0
    if category != "SPEND_DISCRETIONARY_MONTHLY":
        return 1.0
    later = your_age >= late_retirement_start_age(retirement_age)
    if preset == LIFECYCLE_TRAVEL_BOOM:
        go_go = (retired and your_age < retirement_leisure_end_age(retirement_age)
                 and (retirement_age is None or your_age >= retirement_age))
        return 1.50 if go_go else (0.80 if later else 1.0)
    if preset == LIFECYCLE_SENIOR:
        return 0.70 if later else 1.0
    return 1.0


def lifecycle_spend_delta_annual(your_age: int, inflation_factor: float = 1.0,
                                 retirement_age=None, retired: bool = True) -> float:
    """Annual living-expense delta from the lifecycle preset at ``your_age``.

    For each category the preset touches (food / discretionary), the dollar
    change relative to today's spending:
        sum over categories of  monthly*12 * (multiplier(age) - 1.0)
    A non-empty SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE supplies the multipliers
    instead (missing ages = 1.0). Every other category and the partner base are
    untouched. Scaled by ``inflation_factor`` so it grows in step with the base
    it adjusts.
    """
    mults = SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE
    delta = 0.0
    if mults:
        for category, by_age in mults.items():
            if not by_age:
                continue
            monthly = globals().get(category)
            if monthly is None:
                continue
            multiplier = by_age.get(your_age, by_age.get(int(your_age), 1.0))
            delta += float(monthly) * 12.0 * (float(multiplier) - 1.0)
        return delta * inflation_factor
    preset = SPEND_LIFECYCLE_PRESET
    if preset not in (LIFECYCLE_TRAVEL_BOOM, LIFECYCLE_SENIOR, LIFECYCLE_EMPTY_NEST):
        return 0.0
    kids = bool(children_at_home_ages(your_age)) if preset == LIFECYCLE_EMPTY_NEST else None
    for category in _LIFECYCLE_CATEGORIES:
        monthly = globals().get(category)
        if monthly is None:
            continue
        multiplier = lifecycle_multiplier(category, your_age, retirement_age, preset,
                                          retired, kids_at_home=kids)
        if multiplier != 1.0:
            delta += float(monthly) * 12.0 * (multiplier - 1.0)
    return delta * inflation_factor


def calculate_annual_expenses(
    your_age: int,
    inflation_factor: float = 1.0,
    childcare_factor: float = None,
    retirement: bool = False,
    retirement_age: int = None,
) -> float:
    """
    Calculate total annual expenses for a given age, accounting for:
    - Mortgage (until paid off) or rent (renters)
    - Children (while they're home)
    - Retirement spending mode (retirement years only)
    - Spending lifecycle preset (food/discretionary multipliers by age)
    - Healthcare increases (handled by the simulator, not here)
    - Lifestyle changes in retirement (handled by the simulator)

    General (non-child) expenses are adjusted by ``inflation_factor``. Child-related
    expenses are adjusted by ``childcare_factor`` instead, because childcare outpaces
    general CPI (see INFLATION_RATES / the all-real real-excess convention). When
    ``childcare_factor`` is None it defaults to ``inflation_factor`` so callers that
    only pass one factor keep their previous behavior.

    ``retirement`` selects the retirement living base (RETIREMENT_SPENDING_MODE:
    same / % of today / absolute). Working years pass retirement=False and keep
    today's living base unchanged. ``retirement_age`` places the lifecycle
    preset's retirement-relative ages (None = the plain age rule).
    """
    if childcare_factor is None:
        childcare_factor = inflation_factor

    # Base living expenses (household spending + utilities). In retirement the
    # base is transformed by RETIREMENT_SPENDING_MODE (% / absolute / same).
    base = retirement_living_base() if retirement else BASE_RETIREMENT_EXPENSES_NO_MORTGAGE

    # Housing: mortgage while owning-and-paying, else rent for renters, else
    # (owner, no payment) property tax + insurance. All are today's-dollars
    # terms grown by the general factor alongside ``base``.
    base += housing_annual(your_age)

    # General (non-child) expenses grow with the general factor; child expenses grow
    # with the childcare factor (real-excess over general CPI in the all-real frame).
    total = base * inflation_factor + calculate_child_expenses(your_age) * childcare_factor

    # Spending lifecycle preset: food/discretionary +/- by age (finding #11).
    # Applied as a real dollar delta on the general (inflation-adjusted) side so
    # the engine matches the pattern the spending chart already shows.
    total += lifecycle_spend_delta_annual(your_age, inflation_factor, retirement_age, retirement)

    return total


# -----------------------------------------------------------------------------
# INVESTMENT ASSUMPTIONS
# -----------------------------------------------------------------------------

# Asset allocation - age-appropriate default for a mid-career couple with
# a long accumulation horizon ahead.
STOCK_ALLOCATION = 0.80
BOND_ALLOCATION = 0.20

# -----------------------------------------------------------------------------
# RETURN SCENARIOS
# -----------------------------------------------------------------------------
# Pre-built return scenarios. Switch between them by setting
# ACTIVE_RETURN_SCENARIO or pass a scenario name into get_return_parameters().

RETURN_SCENARIOS = {
    'conservative': {
        'name': 'Conservative',
        'description': 'Below-historical returns for prudent planning',
        'stock_return': 0.07,   # 7% real
        'bond_return': 0.02,    # 2% real
        'stock_volatility': 0.19,
        'bond_volatility': 0.08,
    },
    'historical': {
        'name': 'Historical Average',
        'description': 'Based on 1926-2025 actual market data',
        'stock_return': 0.087,  # 8.7% real (historical mean)
        'bond_return': 0.031,   # 3.1% real (historical mean)
        'stock_volatility': 0.20,
        'bond_volatility': 0.087,
    },
    'pessimistic': {
        'name': 'Pessimistic',
        'description': 'Lower returns for stress testing',
        'stock_return': 0.05,   # 5% real
        'bond_return': 0.01,    # 1% real
        'stock_volatility': 0.22,
        'bond_volatility': 0.10,
    },
    # Forward-looking: the base case of a Nov 2026 survey of firms' 10-15 year
    # capital-market forecasts (an all-stock 60% US / 40% international mix:
    # 3.9% real geometric, 15.5% volatility; US aggregate bonds: 2.2% real,
    # 6%; stock-bond correlation +0.10). Forecasts are geometric (median)
    # rates; the engine draws ARITHMETIC returns, so each mean here is the
    # geometric rate + volatility^2/2. Lower than history because today's
    # stock prices are high relative to earnings.
    'forward': {
        'name': 'Forward-looking (2026 forecasts)',
        'description': "Firms' 10-15 year forecasts, base case (Nov 2026)",
        'stock_return': 0.051,  # 3.9% geometric + 0.155^2/2
        'bond_return': 0.024,   # 2.2% geometric + 0.06^2/2
        'stock_volatility': 0.155,
        'bond_volatility': 0.06,
        'stock_bond_correlation': 0.10,
    },
}

# Default scenario for the simulation
ACTIVE_RETURN_SCENARIO = 'historical'

def get_return_parameters(scenario: str = None) -> dict:
    """
    Get return parameters for a given scenario.

    Args:
        scenario: One of 'conservative', 'historical', 'pessimistic', 'forward'.
                  If None, uses ACTIVE_RETURN_SCENARIO.

    Returns:
        Dict with stock_return, bond_return, stock_volatility, bond_volatility,
        and optionally stock_bond_correlation (else STOCK_BOND_CORRELATION).
    """
    if scenario is None:
        scenario = ACTIVE_RETURN_SCENARIO
    if scenario not in RETURN_SCENARIOS:
        # No silent fallback: a typo used to run every path under the
        # conservative parameters and only fail (or not) at result assembly.
        raise ValueError(
            f"unknown return scenario {scenario!r}; "
            f"expected one of {sorted(RETURN_SCENARIOS)}")
    return RETURN_SCENARIOS[scenario]


def geometric_portfolio_return(stock_alloc: float, stock_return: float, bond_return: float,
                               stock_vol: float, bond_vol: float, rho: float,
                               fee: float = 0.0) -> float:
    """The portfolio's expected GEOMETRIC (median, compounded) real return.

    Blends the ARITHMETIC stock/bond means at ``stock_alloc`` (bonds get the
    rest), less ``fee``, less half the blended portfolio variance:

        var_p = w_s^2*sd_s^2 + w_b^2*sd_b^2 + 2*w_s*w_b*rho*sd_s*sd_b

    This is the one place the volatility drag is netted. The Monte Carlo draws
    arithmetic returns and lets compounding supply the drag, so its median
    growth matches this rate. Deterministic projections use this rate.
    """
    w_s = max(0.0, min(1.0, float(stock_alloc)))
    w_b = 1.0 - w_s
    mean = w_s * (stock_return - fee) + w_b * (bond_return - fee)
    var_p = (w_s ** 2 * stock_vol ** 2 + w_b ** 2 * bond_vol ** 2
             + 2 * w_s * w_b * rho * stock_vol * bond_vol)
    return mean - var_p / 2


# Expected returns (real, after inflation).
# Using HISTORICAL averages (1926-2025): Stocks 8.7%, Bonds 3.1%.
# These are ARITHMETIC means. The simulation draws arithmetic returns around
# them and compounds them, which produces the volatility drag on its own
# (median growth ~= mean - variance/2). See geometric_portfolio_return.
EXPECTED_STOCK_RETURN = 0.087  # 8.7% real (historical arithmetic mean)
EXPECTED_BOND_RETURN = 0.031   # 3.1% real (historical arithmetic mean)

# Volatility (standard deviation of annual returns).
# Historical (1926-2025): Stocks ~20%, Bonds ~8.7%. These defaults match the
# ACTIVE_RETURN_SCENARIO ('historical') entry above, as the expected returns
# already did: the planner copies the active scenario into these globals, but
# direct engine/API runs read them as-is, and they used to disagree (19%/8%),
# so the same 'historical' plan had different volatility in the app and in
# the library. Planner results are unchanged (it overwrites these either way).
STOCK_VOLATILITY = 0.20
BOND_VOLATILITY = 0.087

# Stock-Bond Correlation.
# Historically ranges from -0.2 to +0.3, averaging around 0.0 to +0.1.
# During crises, correlation often goes negative (flight to safety).
# The modern era (2000-present) has averaged around -0.20 to -0.30.
STOCK_BOND_CORRELATION = -0.20

# Investment fees (annual expense ratio).
# Typical range: 0.03% (broad-index funds) to 0.50% (active 401k funds).
# Default 0% (no fee drag); adjust via the assumptions panel if desired.
INVESTMENT_FEE_RATE = 0.0

# Volatility drag: DEPRECATED, no effect. It used to subtract variance/2 from
# the Monte Carlo draws, which counted the drag twice (compounding already
# applies it). Kept only so saved profiles and overrides that carry the key
# still load. Deterministic projections always use geometric_portfolio_return.
APPLY_VOLATILITY_DRAG = True

# Inflation - category-specific rates.
EXPECTED_INFLATION = 0.0275
INFLATION_VOLATILITY = 0.015

# Category-specific inflation rates (moderate assumptions).
# Split the difference between conservative (3%/5%) and recent (2.5%/4%).
# Slider semantics: 'general' is the single source of truth for general CPI and is
# derived from EXPECTED_INFLATION (the UI slider), so moving the slider moves it.
# The engine is all-real: the general inflation factor is pinned to 1.0 for liability
# growth, so the slider does NOT rescale liabilities directly. It drives only
# (a) the historical-path single-year deflation and (b) the NOMINAL-frozen tax
# thresholds (real_frozen_threshold). healthcare/childcare are written as nominal
# rates AT THE DEFAULT general rate, i.e. a fixed premium over CPI
# (INFLATION_REAL_EXCESS, computed once below): their real growth does NOT move
# with the slider. (They used to be nominal literals measured against whatever
# the slider said, so 10% "inflation" turned healthcare and childcare into 5%/yr
# REAL DEFLATION and made a plan look better the more inflation you assumed.)
INFLATION_RATES = {
    'general': EXPECTED_INFLATION,  # Slider-driven general CPI (single source of truth)
    'healthcare': 0.045,  # Healthcare-specific inflation
    'childcare': 0.04,    # Childcare costs
    # (INFLATION_REAL_EXCESS is derived just below.)
    # NOTE: 'housing' was removed. Its nominal rate equaled 'general' (2.75%), so its
    # real-excess rate is 0 and it never grows a liability in the all-real frame. It
    # was never wired into the engine's inflation_factors dicts either. If housing is
    # ever meant to outpace general CPI, add it back here AND thread a housing_factor
    # through calculate_annual_expenses to the base/mortgage component.
}

# Real-excess growth per year of each non-general category: its premium over general
# CPI at this file's own rates (healthcare 4.5% - 2.75% = 1.75%, childcare 1.25%).
# Fixed at import: the Expected inflation slider changes INFLATION_RATES['general']
# but must not change these premiums. Edit INFLATION_RATES above to change them.
INFLATION_REAL_EXCESS = {k: v - INFLATION_RATES['general']
                         for k, v in INFLATION_RATES.items() if k != 'general'}

# -----------------------------------------------------------------------------
# SOCIAL SECURITY
# -----------------------------------------------------------------------------
# Estimated benefits are in TODAY'S dollars (Social Security is inflation-
# adjusted via the COLA, so real benefits remain roughly constant).

SOCIAL_SECURITY_START_AGE = 67      # Full retirement age for those born 1960+
EARLY_SS_AGE = 62                   # Can claim early with ~30% reduction
DELAYED_SS_AGE = 70                 # Maximum delay with ~24% increase

# Estimated monthly benefits at full retirement age (67).
# Defaults: median US career-earner benefits at FRA. The SSA average monthly
# retired-worker benefit is ~$1,900 (2024). Replace with YOUR estimates from
# https://ssa.gov (create a "my Social Security" account for a personalized
# projection based on your actual earnings history).
YOUR_SS_MONTHLY_FRA = 2_000         # Median earner lifetime projection
PARTNER_SS_MONTHLY_FRA = 1_800      # Slightly lower for partner

# If claiming early (age 62): ~70% of FRA amount.
# If claiming late (age 70): ~124% of FRA amount.

def ss_fra_for_birth_year(birth_year, survivor: bool = False) -> float:
    """Full retirement age (years, fractional) for a birth year (SSA tables).

    Retirement FRA is 66 for 1943-1954, rises two months a year for
    1955-1959, and is 67 for 1960+. The survivor (widow(er)) table lags by
    two birth years: 66 for 1945-1956, rising to 67 for 1962+. A January 1
    birthday follows the previous year in law; the engine only knows ages,
    so that one-day edge is not modeled."""
    try:
        year = int(birth_year)
    except (TypeError, ValueError):
        return float(SOCIAL_SECURITY_START_AGE)
    if survivor:
        if year <= 1939:
            return 65.0
        if year <= 1944:
            return 65.0 + (year - 1939) * 2.0 / 12.0
        if year <= 1956:
            return 66.0
        if year >= 1962:
            return 67.0
        return 66.0 + (year - 1956) * 2.0 / 12.0
    if year <= 1937:
        return 65.0
    if year <= 1942:
        return 65.0 + (year - 1937) * 2.0 / 12.0
    if year <= 1954:
        return 66.0
    if year >= 1960:
        return 67.0
    return 66.0 + (year - 1954) * 2.0 / 12.0


def ss_fra(person: str = "you", survivor: bool = False) -> float:
    """``person``'s full retirement age from their birth year on file
    (YOUR_BIRTH_YEAR / PARTNER_BIRTH_YEAR, kept in step with the ages by
    the UI; falling back to CURRENT_YEAR - age)."""
    if person == "partner":
        year = globals().get("PARTNER_BIRTH_YEAR")
        if year is None:
            year = CURRENT_YEAR - PARTNER_AGE
    else:
        year = globals().get("YOUR_BIRTH_YEAR")
        if year is None:
            year = CURRENT_YEAR - YOUR_AGE
    return ss_fra_for_birth_year(year, survivor=survivor)


def _clamp_claim_age(claim_age) -> float:
    """A retirement/spousal claim age inside the legal 62-70 window.
    Out-of-window values (a saved profile, an API config) are clamped
    rather than paid: claiming at 60 used to pay 60% of PIA, and a claim
    past 70 must not earn more delayed credit."""
    try:
        age = float(claim_age)
    except (TypeError, ValueError):
        age = float(SOCIAL_SECURITY_START_AGE)
    return max(float(EARLY_SS_AGE), min(float(DELAYED_SS_AGE), age))


def ss_claim_factor(claim_age: float, fra: float = None) -> float:
    """Share of the full-retirement-age benefit (PIA) paid when claiming at
    ``claim_age`` (per SSA rules; ``fra`` defaults to 67, the 1960+ FRA).

    Early: 5/9 of 1% per month for the first 36 months before FRA, then
    5/12 of 1% per month earlier still (62 with FRA 67 = 60 months early
    = 20% + 10% = 30% reduction, 70% of PIA; 62 with FRA 66y10m = 58
    months = 70.83% of PIA). Delayed: 2/3 of 1% per month (8%/yr) from
    FRA to 70, so FRA 66 claiming at 70 pays 132% of PIA, FRA 67 pays
    124%. Claim ages are clamped to 62-70."""
    fra = float(SOCIAL_SECURITY_START_AGE if fra is None else fra)
    claim_age = _clamp_claim_age(claim_age)
    if claim_age < fra:
        months_early = (fra - claim_age) * 12
        return (1 - min(months_early, 36) * (5 / 9) * 0.01
                - max(0.0, months_early - 36) * (5 / 12) * 0.01)
    if claim_age > fra:
        return 1 + (2 / 3) * 0.01 * (min(claim_age, float(DELAYED_SS_AGE)) - fra) * 12
    return 1.0


def ss_spousal_factor(start_age: float, fra: float = None) -> float:
    """Share of the full spousal benefit paid when it starts at ``start_age``:
    25/36 of 1% less per month early for 36 months, 5/12 of 1% beyond, and
    no credit for waiting past full retirement age (``fra`` defaults to
    67). A spousal benefit cannot start before 62, so earlier starts are
    clamped there (65% of the full spousal amount at 62 with FRA 67)."""
    fra = float(SOCIAL_SECURITY_START_AGE if fra is None else fra)
    start_age = max(float(EARLY_SS_AGE), float(start_age))
    months_early = max(0.0, (fra - start_age) * 12)
    return (1 - min(months_early, 36) * (25 / 36) * 0.01
            - max(0.0, months_early - 36) * (5 / 12) * 0.01)


def ss_survivor_factor(claim_age: float, survivor_fra: float = None) -> float:
    """Share of the survivor benefit paid when it starts at ``claim_age``:
    reduced by up to 28.5% at 60, spread evenly over the months from 60
    to the survivor full retirement age (71.5% at 60 with survivor FRA
    67), and unreduced at/after that age. 0 before 60 (the disability
    survivor benefit from 50 is not modeled)."""
    fra = float(SOCIAL_SECURITY_START_AGE if survivor_fra is None else survivor_fra)
    claim_age = float(claim_age)
    if claim_age < 60:
        return 0.0
    if claim_age >= fra:
        return 1.0
    months_early = (fra - claim_age) * 12
    total_months = max(1.0, (fra - 60) * 12)
    return 1 - 0.285 * months_early / total_months


def social_security_components_by_person(your_age: int, claim_age: int = 67,
                                         you_alive: bool = True,
                                         partner_alive: bool = True) -> dict:
    """Each person's Social Security this year by component, in today's
    dollars, before the earnings test:
    ``{"you": {"own", "spousal", "survivor", "total"}, "partner": {...}}``.

    Own benefits use each person's own FRA (birth year) and claim age
    (clamped 62-70, PIA floored at $0). The spousal top-up (married
    couples, MODEL_SPOUSAL_SS_BENEFIT) is the excess of half the other
    spouse's PIA over the recipient's own PIA, reduced from the age it
    starts -- when the second of the two files -- with no delayed credit;
    it is counted with the spouse who receives it.

    Survivor: with one spouse dead (and a married couple), the survivor
    is paid the larger of their own benefit and a survivor benefit on
    the deceased's record, as if the survivor claim starts this year
    (age 60+, reduced before the survivor FRA). The deceased's base is
    what they were paid if they had claimed -- but at least 82.5% of
    their PIA when they claimed early (SSA's RIB-LIM) -- or their PIA
    plus delayed credits to their would-be age if they had not claimed.
    ``survivor`` holds only the excess over the survivor's own benefit.
    This is a snapshot rule, like pension_by_person's survivor share:
    the engine has no mortality model and always passes both alive, so
    no simulated year triggers it (see calculate_social_security).

    Every component is scaled by ss_payable_factor."""
    out = {person: {"own": 0.0, "spousal": 0.0, "survivor": 0.0, "total": 0.0}
           for person in ("you", "partner")}
    claim = _clamp_claim_age(claim_age)
    partner_claim = _clamp_claim_age(
        globals().get("PARTNER_SS_CLAIM_AGE") or claim_age)
    age_gap = YOUR_AGE - PARTNER_AGE
    partner_age = your_age - age_gap
    pia = {"you": max(0.0, float(YOUR_SS_MONTHLY_FRA or 0)),
           "partner": max(0.0, float(globals().get("PARTNER_SS_MONTHLY_FRA", 0) or 0))}
    ages = {"you": float(your_age), "partner": float(partner_age)}
    claims = {"you": claim, "partner": partner_claim}
    alive = {"you": bool(you_alive), "partner": bool(partner_alive)}
    if not has_partner():
        alive["partner"] = False
        pia["partner"] = 0.0

    for person in ("you", "partner"):
        if alive[person] and pia[person] > 0 and ages[person] >= claims[person]:
            out[person]["own"] = (pia[person]
                                  * ss_claim_factor(claims[person], ss_fra(person)) * 12)

    married = normalize_filing_status() == _FILING_MFJ
    if alive["you"] and alive["partner"] and has_partner():
        # Spousal top-up: married couples only, once BOTH have claimed.
        if (globals().get("MODEL_SPOUSAL_SS_BENEFIT", False) and married
                and your_age >= claim and partner_age >= partner_claim):
            starts = {"you": max(claim, partner_claim + age_gap),
                      "partner": max(partner_claim, claim - age_gap)}
            for person, other in (("you", "partner"), ("partner", "you")):
                excess = max(0.0, 0.5 * pia[other] - pia[person])
                out[person]["spousal"] = (12 * excess * ss_spousal_factor(
                    starts[person], ss_fra(person)))
    elif has_partner() and married and alive["you"] != alive["partner"]:
        survivor = "you" if alive["you"] else "partner"
        deceased = "partner" if survivor == "you" else "you"
        if pia[deceased] > 0 and ages[survivor] >= 60:
            fra_d = ss_fra(deceased)
            if ages[deceased] >= claims[deceased]:
                base = pia[deceased] * ss_claim_factor(claims[deceased], fra_d)
                if claims[deceased] < fra_d:
                    base = max(base, 0.825 * pia[deceased])   # RIB-LIM floor
            else:
                # Died before claiming: PIA, plus delayed credits earned
                # by the would-be age if that is past FRA (capped at 70).
                base = pia[deceased] * ss_claim_factor(
                    max(float(EARLY_SS_AGE), min(ages[deceased],
                                                 float(DELAYED_SS_AGE))), fra_d) \
                    if ages[deceased] > fra_d else pia[deceased]
            survivor_annual = (base * 12 * ss_survivor_factor(
                ages[survivor], ss_fra(survivor, survivor=True)))
            out[survivor]["survivor"] = max(
                0.0, survivor_annual - out[survivor]["own"])

    cut = ss_payable_factor(your_age)
    for person in out:
        for key in out[person]:
            out[person][key] *= cut
        out[person]["total"] = (out[person]["own"] + out[person]["spousal"]
                                + out[person]["survivor"])
    return out


def social_security_by_person(your_age: int, claim_age: int = 67,
                              you_alive: bool = True,
                              partner_alive: bool = True) -> dict:
    """Each person's Social Security this year, in today's dollars, before the
    earnings test: ``{"you": ..., "partner": ...}`` (the totals of
    social_security_components_by_person, which documents the own /
    spousal / survivor rules)."""
    parts = social_security_components_by_person(
        your_age, claim_age, you_alive=you_alive, partner_alive=partner_alive)
    return {person: parts[person]["total"] for person in parts}


def calculate_social_security(your_age: int, claim_age: int = 67) -> float:
    """
    Calculate annual Social Security income in today's dollars.

    Args:
        your_age: Current age of primary user in simulation
        claim_age: Age when the PRIMARY's benefit starts (62-70). The partner
            claims at PARTNER_SS_CLAIM_AGE in their own age (None = claim_age).

    Returns:
        Annual SS income for both the primary user and partner (if eligible):
        each person's own benefit (ss_claim_factor) plus, for a MARRIED couple
        (MODEL_SPOUSAL_SS_BENEFIT), the spousal top-up -- a spouse whose own
        benefit is under half of the other's gets the difference once both
        have claimed (ss_spousal_factor; no delayed credit on it).

    Before the earnings test: the engine pays
    account_simulation.social_security_for_year, which withholds benefits
    from an early claimant who still works and credits them back after full
    retirement age.

    LIMITATION: both spouses are assumed alive for the full planning horizon
    (see PLAN_UNTIL_AGE), so no simulated year pays a survivor benefit or
    steps a pension down, and the filing status never changes at a first
    death: there is no mortality model. The survivor rule itself is
    implemented in social_security_components_by_person (you_alive /
    partner_alive), as pension_by_person implements the pension survivor
    share, but nothing in the engine triggers either yet. Benefits are
    the FRA amounts you enter; they do not change with when you stop work.
    """
    return sum(social_security_by_person(your_age, claim_age).values())


# -----------------------------------------------------------------------------
# RETIREMENT EARNINGS TEST
# -----------------------------------------------------------------------------
# A claimant under full retirement age who still earns wages has benefits
# withheld: $1 for every $2 of wages above SS_EARNINGS_TEST_LIMIT in the years
# before the year they reach full retirement age, and $1 for every $3 above
# SS_EARNINGS_TEST_LIMIT_FRA_YEAR in that year. At full retirement age the
# benefit is recomputed as if it had started later by the months withheld, so
# withheld benefits come back as a higher benefit for life. Limits are SSA's
# 2026 figures ($2,040 / $5,430 a month); they rise with average wages, so they
# stay flat in today's dollars. Each person is tested on their own wages.
# Set SS_EARNINGS_TEST_ENABLED False to pay the full benefit while working.
SS_EARNINGS_TEST_ENABLED = True
SS_EARNINGS_TEST_LIMIT = 24_480
SS_EARNINGS_TEST_LIMIT_FRA_YEAR = 65_160


def ss_earnings_test_withholding(benefit: float, wages: float, person_age: float,
                                 fra: float = None) -> float:
    """Benefits withheld this year from one person (today's dollars).

    ``benefit`` is their benefit for the year, ``wages`` their earnings (wages,
    not investment or other income), ``person_age`` their own age, ``fra``
    their full retirement age (default 67). The year at age ceil(fra) - 1
    counts as the year they reach full retirement age (approximation: the
    higher limit and $1-in-$3 apply to the whole year, not only the months
    before the birthday). Nothing is withheld from the year after that on,
    which for a fractional FRA is the first whole age past it."""
    import math
    fra = float(SOCIAL_SECURITY_START_AGE if fra is None else fra)
    benefit = max(0.0, float(benefit or 0.0))
    if not SS_EARNINGS_TEST_ENABLED or benefit <= 0 or person_age >= math.ceil(fra):
        return 0.0
    wages = max(0.0, float(wages or 0.0))
    if person_age >= math.ceil(fra) - 1:
        excess = max(0.0, wages - SS_EARNINGS_TEST_LIMIT_FRA_YEAR) / 3.0
    else:
        excess = max(0.0, wages - SS_EARNINGS_TEST_LIMIT) / 2.0
    return min(benefit, excess)


# Toggle Social Security on/off for scenario comparison
INCLUDE_SOCIAL_SECURITY = True
SS_CLAIM_AGE = 67  # When you start claiming (62-70)
PARTNER_SS_CLAIM_AGE = None  # When your partner starts, in their own age (None = same as yours)
# Spousal benefit for married couples (calculate_social_security). False
# reproduces the earlier results, which paid each person only their own benefit.
MODEL_SPOUSAL_SS_BENEFIT = True
# Share of scheduled benefits actually paid from SS_PAYABLE_FROM_YEAR on. The
# Social Security trust fund is projected to run short around 2033; with no fix,
# incoming payroll taxes would pay about 77-81% of scheduled benefits (Social
# Security Trustees). 1.0 = full benefits (assumes Congress fixes it).
SS_PAYABLE_FRACTION = 1.0
SS_PAYABLE_FROM_YEAR = 2033


def ss_payable_factor(your_age: int) -> float:
    """SS_PAYABLE_FRACTION in plan years from SS_PAYABLE_FROM_YEAR, else 1."""
    year = CURRENT_YEAR + (int(your_age) - YOUR_AGE)
    frac = globals().get("SS_PAYABLE_FRACTION", 1.0)
    if frac is None or year < globals().get("SS_PAYABLE_FROM_YEAR", 2033):
        return 1.0
    return max(0.0, min(1.0, float(frac)))

# -----------------------------------------------------------------------------
# PENSIONS
# -----------------------------------------------------------------------------
# A defined-benefit pension (or annuity-like monthly payment) for each person.
# The monthly amount is in TODAY'S dollars at the start age: enter what the
# first check would buy today. From the start age it grows at its own COLA;
# in this all-real frame that is a real growth of (1 + COLA) / (1 + general
# inflation) - 1 a year, so a pension with no COLA (0) shrinks in today's
# dollars and one whose COLA matches inflation stays flat. Payments start at
# the owner's own start age whether or not they still work, and are not
# reduced by the Social Security earnings test.
#
# YOUR_PENSION_TAXABLE_PCT is the share taxed as ordinary income (1.0 = all of
# it, the usual case for an employer pension; less when part is a tax-free
# return of your own after-tax contributions). The untaxed share is cash that
# is not income: it does not enter AGI/MAGI. The taxed share is ordinary
# income on the recipient's return, so it counts for federal/state tax (with
# the state's retirement-income exclusion), the Social Security provisional-
# income formula, ACA MAGI and the IRMAA two-year lookback. No FICA.
#
# YOUR_PENSION_SURVIVOR_PCT is the share that continues to the surviving
# partner after the owner's death. LIMITATION, the same as Social Security
# survivor benefits: the engine has no mortality model and assumes both
# people live to the end of the plan, so the survivor share is recorded and
# pension_by_person applies it when told an owner has died, but no simulated
# year currently triggers it. Defaults are $0, so plans without a pension
# project exactly as before.

YOUR_PENSION_MONTHLY = 0            # Your pension at its start age, today's $
YOUR_PENSION_START_AGE = 65         # Your age when payments start
YOUR_PENSION_COLA_PCT = 0.0         # Yearly COLA as a fraction (0.02 = 2%/yr)
YOUR_PENSION_SURVIVOR_PCT = 0.5     # Share continuing to a surviving partner
YOUR_PENSION_TAXABLE_PCT = 1.0      # Share taxed as ordinary income

PARTNER_PENSION_MONTHLY = 0
PARTNER_PENSION_START_AGE = 65
PARTNER_PENSION_COLA_PCT = 0.0
PARTNER_PENSION_SURVIVOR_PCT = 0.5
PARTNER_PENSION_TAXABLE_PCT = 1.0


def _pension_for_owner(prefix: str, owner_age: float) -> dict:
    """One person's pension this year (today's dollars): gross and taxable."""
    monthly = max(0.0, float(globals().get(prefix + "_PENSION_MONTHLY", 0) or 0))
    _start = globals().get(prefix + "_PENSION_START_AGE", 65)
    start_age = 65.0 if _start is None else float(_start)
    if monthly <= 0 or owner_age < start_age:
        return {"gross": 0.0, "taxable": 0.0}
    cola = float(globals().get(prefix + "_PENSION_COLA_PCT", 0.0) or 0.0)
    cola = max(-0.05, min(0.20, cola))
    inflation = float(INFLATION_RATES.get("general", 0.0) or 0.0)
    real_factor = ((1.0 + cola) / (1.0 + inflation)) ** (owner_age - start_age)
    gross = monthly * 12.0 * real_factor
    _taxable = globals().get(prefix + "_PENSION_TAXABLE_PCT", 1.0)
    taxable_pct = 1.0 if _taxable is None else float(_taxable)
    taxable_pct = max(0.0, min(1.0, taxable_pct))
    return {"gross": gross, "taxable": gross * taxable_pct}


def pension_by_person(your_age: int, you_alive: bool = True,
                      partner_alive: bool = True) -> dict:
    """Each person's pension this year, in today's dollars:
    ``{"you": {"gross", "taxable"}, "partner": {...}}``.

    ``gross`` is the cash received; ``taxable`` is the ordinary-income part.
    A dead owner's pension continues at their survivor share to the surviving
    partner (credited to the survivor, whose return it lands on); with no
    surviving partner it stops. A survivor share on a pension whose owner
    died before its start age pays nothing until that would-be start age
    (a plan's pre-retirement survivor annuity, if any, is plan-specific
    and not modeled). The engine passes both alive (no mortality
    model -- see the PENSIONS note above), so in simulation each person simply
    receives their own pension from their own start age.
    """
    out = {"you": {"gross": 0.0, "taxable": 0.0},
           "partner": {"gross": 0.0, "taxable": 0.0}}
    partner_age = your_age - (YOUR_AGE - PARTNER_AGE)
    owners = [("you", "YOUR", your_age, you_alive, partner_alive),
              ("partner", "PARTNER", partner_age, partner_alive, you_alive)]
    for person, prefix, owner_age, alive, spouse_alive in owners:
        if person == "partner" and not has_partner():
            continue
        pension = _pension_for_owner(prefix, owner_age)
        if pension["gross"] <= 0:
            continue
        if alive:
            recipient, share = person, 1.0
        elif spouse_alive and has_partner():
            recipient = "partner" if person == "you" else "you"
            _share = globals().get(prefix + "_PENSION_SURVIVOR_PCT", 0.5)
            share = 0.5 if _share is None else float(_share)
            share = max(0.0, min(1.0, share))
        else:
            continue
        out[recipient]["gross"] += pension["gross"] * share
        out[recipient]["taxable"] += pension["taxable"] * share
    return out


def calculate_pension(your_age: int) -> float:
    """Household pension cash this year (today's dollars, gross)."""
    return sum(p["gross"] for p in pension_by_person(your_age).values())

# -----------------------------------------------------------------------------
# SOCIAL SECURITY TAXATION
# -----------------------------------------------------------------------------
# Up to 85% of Social Security benefits are taxable based on "provisional income"
# Provisional Income = AGI + 50% of SS benefits + tax-exempt interest
#
# Thresholds (statutory, unchanged for 2026): MFJ $32,000 / $44,000; Single and head of household
# $25,000 / $34,000. Below the first: 0% taxable; between: up to 50%; above the
# second: up to 85%.

# Model the REAL-TERMS DECAY of tax thresholds that Congress never indexed.
#
# This engine runs in an ALL-REAL (today's-dollars) frame — see
# update_inflation_factors. Holding a NOMINAL threshold constant inside a real
# frame is arithmetically identical to assuming it IS inflation-indexed. Two of
# them are not, by statute:
#   * NIIT $250k MFJ — fixed since 2013, never indexed
#   * Social Security taxability $32k/$44k — fixed since 1993, never indexed
# (Medicare IRMAA IS indexed, since 2020, so holding it flat in real terms is
# already correct and it is deliberately NOT decayed here.)
#
# Left un-decayed, the model under-taxes later life badly: over a 60-year plan at
# 2.75% inflation the NIIT threshold is really worth ~$49k in today's dollars, and
# the SS 85% tier ~$8.6k — i.e. essentially every retiree crosses both.
# Set False to reproduce the pre-2026-08-23 behaviour.
MODEL_UNINDEXED_THRESHOLD_DECAY = True


def real_frozen_threshold(nominal_threshold: float, years_from_start: float) -> float:
    """Today's-dollars value of a threshold frozen in NOMINAL terms.

    A statute-fixed dollar threshold loses real value at general CPI every year.
    Returns the threshold unchanged when the decay model is switched off, or when
    ``years_from_start`` is non-positive.
    """
    if not MODEL_UNINDEXED_THRESHOLD_DECAY:
        return nominal_threshold
    try:
        yrs = float(years_from_start or 0.0)
    except (TypeError, ValueError):
        return nominal_threshold
    if yrs <= 0:
        return nominal_threshold
    return nominal_threshold / ((1.0 + EXPECTED_INFLATION) ** yrs)


# Honor the state's Social Security rule (state_tax_data.py "social_security":
# most states exempt benefits; MT and UT tax them; a few exempt them below an
# income limit). Federal taxability is unaffected either way. The historical
# name dates from when California was the only modeled state. Left False, the
# model reproduces the old behaviour: taxable SS runs through the state
# brackets like any other ordinary income in every state.
MODEL_CA_EXEMPTS_SOCIAL_SECURITY = True


# Provisional-income thresholds (26 U.S.C. 86(c), never indexed; confirmed for
# 2026): 50% of benefits become
# taxable above the first, up to 85% above the second.
SS_TAX_THRESHOLD_1_MFJ = 32_000     # Below this: 0% taxable
SS_TAX_THRESHOLD_2_MFJ = 44_000     # Above this: up to 85% taxable
SS_TAX_THRESHOLD_1_SINGLE = 25_000  # Single and head of household
SS_TAX_THRESHOLD_2_SINGLE = 34_000
SS_TAX_RATE_TIER_1 = 0.50           # Max 50% taxable in middle tier
SS_TAX_RATE_TIER_2 = 0.85           # Max 85% taxable in top tier

def calculate_taxable_social_security(ss_benefits: float, other_agi: float,
                                      years_from_start: float = 0.0,
                                      status=None) -> float:
    """
    Calculate the taxable portion of Social Security benefits.

    Uses IRS provisional income formula:
    Provisional Income = AGI (excluding SS) + 50% of SS benefits + tax-exempt interest

    Thresholds by filing status (``status``; default the active one):
    MFJ $32,000 / $44,000; Single and head of household $25,000 / $34,000.
    - Provisional < first: 0% taxable
    - first <= Provisional <= second: 50% of (Provisional - first) is taxable
    - Provisional > second: up to 85% taxable (with formula adjustment)

    Args:
        ss_benefits: Social Security benefits on this return
        other_agi: AGI excluding Social Security, on this return
        status: "MFJ" / "S" / "HOH" (or a UI label)

    Returns:
        Taxable portion of Social Security benefits
    """
    if ss_benefits <= 0:
        return 0

    # Calculate provisional income
    provisional_income = other_agi + (0.5 * ss_benefits)

    # These two thresholds have been frozen in NOMINAL dollars since 1993, so in
    # this real-dollar frame they lose value every year (see
    # real_frozen_threshold). Holding them constant would model them as indexed.
    if normalize_filing_status(status) == _FILING_MFJ:
        nominal_1, nominal_2 = SS_TAX_THRESHOLD_1_MFJ, SS_TAX_THRESHOLD_2_MFJ
    else:
        nominal_1, nominal_2 = SS_TAX_THRESHOLD_1_SINGLE, SS_TAX_THRESHOLD_2_SINGLE
    thresh_1 = real_frozen_threshold(nominal_1, years_from_start)
    thresh_2 = real_frozen_threshold(nominal_2, years_from_start)

    if provisional_income <= thresh_1:
        # Below first threshold: nothing taxable
        return 0

    elif provisional_income <= thresh_2:
        # Between thresholds: up to 50% taxable
        taxable = 0.5 * (provisional_income - thresh_1)
        return min(taxable, ss_benefits * SS_TAX_RATE_TIER_1)

    else:
        # Above second threshold: up to 85% taxable
        # Formula: Lesser of:
        #   1) 85% of SS benefits
        #   2) Sum of:
        #      a) 85% of (provisional - threshold 2)
        #      b) Lesser of the tier-1 span or 50% of SS benefits
        amount_above_threshold_2 = provisional_income - thresh_2
        tier_1_amount = min(
            0.5 * (thresh_2 - thresh_1),
            ss_benefits * 0.50
        )
        tier_2_amount = 0.85 * amount_above_threshold_2

        combined = tier_1_amount + tier_2_amount
        max_taxable = ss_benefits * SS_TAX_RATE_TIER_2

        return min(combined, max_taxable)

# -----------------------------------------------------------------------------
# FEDERAL TAX CONFIGURATION (2026, by filing status)
# -----------------------------------------------------------------------------
# Federal ordinary and capital-gains brackets, standard deductions, NIIT,
# IRMAA, FICA and the Roth phase-out live below, each keyed by filing status.
# State tables (all 50 states + DC) live in state_tax_data.py and are read by
# state_tax_rules().

# -----------------------------------------------------------------------------
# FILING STATUS (finding #8)
# -----------------------------------------------------------------------------
# The UI filing-status selector (Married filing jointly / Single / Head of
# household) must actually select the federal bracket table + standard
# deduction the engine uses — otherwise every non-MFJ user is taxed as MFJ,
# understating tax and inflating success. Real cfg attribute so the selector
# reaches the engine (was dropped by the hasattr() gate in
# sim_runner._apply_overrides).
#
# Every filing-status-dependent table follows it: federal and state brackets
# and standard deductions, LTCG brackets, Social Security taxability, NIIT,
# IRMAA, the Additional Medicare Tax, the Roth IRA phase-out and the Roth
# conversion target.
#
# An unmarried couple (a partner in the plan, cfg.has_partner(), with a status
# other than MFJ) files TWO returns: you on FILING_STATUS (Single or head of
# household) and your partner as Single, each taxed on their own income
# (files_two_returns / return_status).
FILING_STATUS = "Married filing jointly"

# Canonical short codes -> the strings the UI emits, so callers can compare
# loosely. normalize_filing_status() collapses either form to "MFJ"/"S"/"HOH".
_FILING_MFJ = "MFJ"
_FILING_SINGLE = "S"
_FILING_HOH = "HOH"


_FILING_FAST = {
    _FILING_MFJ: _FILING_MFJ, _FILING_SINGLE: _FILING_SINGLE, _FILING_HOH: _FILING_HOH,
    "Married filing jointly": _FILING_MFJ, "Single": _FILING_SINGLE,
    "Head of household": _FILING_HOH,
}


def has_partner() -> bool:
    """Is there a second adult in the plan? (PARTNER_AGE 0 = single household.)
    The one place this rule lives: partner accounts, income, contributions,
    spending, Social Security and healthcare all key off it."""
    try:
        return int(globals().get("PARTNER_AGE", 0) or 0) > 0
    except (TypeError, ValueError):
        return False


def plan_end_age(values: dict = None) -> int:
    """The primary's age when the plan ends: the later of you reaching
    PLAN_UNTIL_AGE and your partner reaching PARTNER_PLAN_UNTIL_AGE (None = the
    same age), so a younger partner is covered to their own plan-until age.
    Simulations run the years before this age. ``values`` (a UI overrides
    dict) supplies any of the four ages in place of this config's."""
    def get(key):
        if values is not None and values.get(key) is not None:
            return values[key]
        return globals().get(key)
    end = int(get("PLAN_UNTIL_AGE"))
    partner_age = int(get("PARTNER_AGE") or 0)
    if partner_age > 0:                     # has_partner(), for these values
        partner_until = int(get("PARTNER_PLAN_UNTIL_AGE") or end)
        end = max(end, partner_until + int(get("YOUR_AGE")) - partner_age)
    return end


def normalize_filing_status(status=None) -> str:
    """Collapse a filing-status string to one of "MFJ", "S", "HOH".

    Accepts either the UI label ("Married filing jointly" / "Single" /
    "Head of household") or the short code. Unknown values fall back to MFJ so
    existing results are unchanged -- except married filing separately, which
    is NOT modeled (its brackets, premium-tax-credit bar and special IRMAA
    tiers differ from every supported status) and raises instead of silently
    becoming MFJ.
    """
    if status is None:
        status = FILING_STATUS
    fast = _FILING_FAST.get(status) if isinstance(status, str) else None
    if fast is not None:   # the canonical codes and UI labels (hot path)
        return fast
    s = str(status).strip().lower()
    if s in ("mfs", "married filing separately", "married-filing-separately",
             "married filing separate", "married separate", "separate"):
        raise ValueError(
            "Married filing separately is not modeled: its tax brackets, "
            "premium-tax-credit ineligibility and IRMAA tiers differ from "
            "MFJ/Single/Head of household. Choose one of those statuses.")
    if s in ("mfj", "married filing jointly", "married", "m"):
        return _FILING_MFJ
    if s in ("s", "single"):
        return _FILING_SINGLE
    if s in ("hoh", "head of household", "head-of-household"):
        return _FILING_HOH
    # First-letter heuristic keeps "married..." -> MFJ etc. for odd variants.
    if s.startswith("m"):
        return _FILING_MFJ
    if s.startswith("h"):
        return _FILING_HOH
    if s.startswith("s"):
        return _FILING_SINGLE
    return _FILING_MFJ


def files_two_returns(status=None, partner=None) -> bool:
    """An unmarried couple: a partner in the plan and a status other than MFJ.

    Each person then files their own return (you on the chosen status, your
    partner as Single) and is taxed on their own income.
    """
    if partner is None:
        partner = has_partner()
    return bool(partner) and normalize_filing_status(status) != _FILING_MFJ


def return_status(owner: str = "you", status=None, partner=None) -> str:
    """Filing status of the return ``owner``'s income is taxed on."""
    status = normalize_filing_status(status)
    if owner == "partner" and files_two_returns(status, partner):
        return _FILING_SINGLE
    return status


# 2026 federal ordinary-income brackets as (upper_threshold, marginal_rate).
# Source: Rev. Proc. 2025-32 section 4.01, Tables 1-3 (IR-2025-103). HOH is
# its own schedule: its 24% band ends at 201,750 and its 32% band at 256,200,
# not the single figures. Indexed in law, so held flat in today's dollars.
FEDERAL_BRACKETS_BY_STATUS = {
    _FILING_MFJ: [
        (24_800, 0.10), (100_800, 0.12), (211_400, 0.22),
        (403_550, 0.24), (512_450, 0.32), (768_700, 0.35),
        (float('inf'), 0.37),
    ],
    _FILING_SINGLE: [
        (12_400, 0.10), (50_400, 0.12), (105_700, 0.22),
        (201_775, 0.24), (256_225, 0.32), (640_600, 0.35),
        (float('inf'), 0.37),
    ],
    _FILING_HOH: [
        (17_700, 0.10), (67_450, 0.12), (105_700, 0.22),
        (201_750, 0.24), (256_200, 0.32), (640_600, 0.35),
        (float('inf'), 0.37),
    ],
}


def get_federal_brackets(status=None):
    """Return the 2026 federal bracket list for the given (or active) filing status."""
    return FEDERAL_BRACKETS_BY_STATUS[normalize_filing_status(status)]


# 2026 federal standard deduction (Rev. Proc. 2025-32 section 4.14; the OBBBA
# 2025 base, indexed). Indexed in law, so held flat in today's dollars.
STANDARD_DEDUCTION_MFJ = 32_200
STANDARD_DEDUCTION_SINGLE = 16_100
STANDARD_DEDUCTION_HOH = 24_150
# The old *_2024 names, kept so nothing that imports them breaks. They now hold
# the 2026 figures.
STANDARD_DEDUCTION_MFJ_2024 = STANDARD_DEDUCTION_MFJ
STANDARD_DEDUCTION_SINGLE_2024 = STANDARD_DEDUCTION_SINGLE
STANDARD_DEDUCTION_HOH_2024 = STANDARD_DEDUCTION_HOH

STANDARD_DEDUCTION_BY_STATUS = {
    _FILING_MFJ: STANDARD_DEDUCTION_MFJ,
    _FILING_SINGLE: STANDARD_DEDUCTION_SINGLE,
    _FILING_HOH: STANDARD_DEDUCTION_HOH,
}

# Additional standard deduction for age 65+ (2026, Rev. Proc. 2025-32 section
# 4.14): $1,650 per spouse 65+ on a joint return, $2,050 for a Single/HOH filer.
# Indexed, so flat in today's dollars. (These two figures are not in the
# verification report; they come from the Rev. Proc. itself.)
ADDITIONAL_STD_DEDUCTION_65_PLUS = 1_650
ADDITIONAL_STD_DEDUCTION_65_PLUS_SINGLE = 2_050

# OBBBA senior deduction (26 U.S.C. 151(d)(5)(C)): $6,000 for each person on the
# return who is 65+ by year end, on top of the 65+ standard deduction and
# whether or not the return itemizes. Each person's $6,000 shrinks by 6% of
# MAGI above $75,000 (single / HOH) or $150,000 (joint), so it is gone at
# $175,000 / $250,000. Tax years 2025-2028 only; married couples must file
# jointly (an unmarried couple's two Single returns each qualify on their own).
# The amounts are NOT indexed, so in this real-dollar frame they shrink like the
# other frozen-nominal thresholds (real_frozen_threshold). Plan year 0 is
# CURRENT_YEAR; the deduction applies while CURRENT_YEAR + years_from_start <=
# SENIOR_DEDUCTION_LAST_YEAR. Set MODEL_SENIOR_DEDUCTION False to leave it out.
MODEL_SENIOR_DEDUCTION = True
SENIOR_DEDUCTION_PER_PERSON = 6_000
SENIOR_DEDUCTION_PHASEOUT_RATE = 0.06
SENIOR_DEDUCTION_PHASEOUT_START = {_FILING_MFJ: 150_000, _FILING_SINGLE: 75_000,
                                   _FILING_HOH: 75_000}
SENIOR_DEDUCTION_FIRST_YEAR = 2025
SENIOR_DEDUCTION_LAST_YEAR = 2028

# California standard deduction for Married Filing Jointly (2026 tax year, FTB
# Tax News October 2026). The full CA table (every filing status) is
# state_tax_data.STATES["CA"]; this constant is kept for callers that quote the
# joint figure (and as the engine's fallback for a state model without one).
CA_STANDARD_DEDUCTION_MFJ = 11_800
CA_STANDARD_DEDUCTION_MFJ_2024 = CA_STANDARD_DEDUCTION_MFJ   # old name, 2026 value


def senior_deduction(status, ages, magi=None, years_from_start: float = 0.0) -> float:
    """OBBBA senior deduction of one return (see SENIOR_DEDUCTION_PER_PERSON).

    ``ages`` are the people on the return; ``magi`` is the return's modified
    AGI (None = no phase-out). Zero outside tax years 2025-2028.
    """
    if not MODEL_SENIOR_DEDUCTION:
        return 0.0
    try:
        yrs = float(years_from_start or 0.0)
    except (TypeError, ValueError):
        yrs = 0.0
    year = int(CURRENT_YEAR) + int(yrs)
    if not SENIOR_DEDUCTION_FIRST_YEAR <= year <= SENIOR_DEDUCTION_LAST_YEAR:
        return 0.0
    qualified = sum(1 for age in ages if age is not None and age >= 65)
    if not qualified:
        return 0.0
    amount = real_frozen_threshold(SENIOR_DEDUCTION_PER_PERSON, yrs)
    if magi is not None:
        start = real_frozen_threshold(
            SENIOR_DEDUCTION_PHASEOUT_START[normalize_filing_status(status)], yrs)
        amount = max(0.0, amount - SENIOR_DEDUCTION_PHASEOUT_RATE * max(0.0, float(magi) - start))
    return qualified * amount


def standard_deduction_for_return(status, ages, magi=None,
                                  years_from_start: float = 0.0) -> float:
    """FEDERAL deduction of one return (the engine never itemizes).

    ``ages`` are the people on it (both spouses on a joint return). 2026 base
    deduction by status, plus the age-65+ add-on ($1,650 per spouse 65+ on a
    joint return, $2,050 for a 65+ Single/HOH filer), plus the OBBBA senior
    deduction (senior_deduction: $6,000 per person 65+, phased out by ``magi``,
    tax years 2025-2028 only).
    """
    status = normalize_filing_status(status)
    deduction = STANDARD_DEDUCTION_BY_STATUS[status]
    add_on = (ADDITIONAL_STD_DEDUCTION_65_PLUS if status == _FILING_MFJ
              else ADDITIONAL_STD_DEDUCTION_65_PLUS_SINGLE)
    for age in ages:
        if age is not None and age >= 65:
            deduction += add_on
    return deduction + senior_deduction(status, ages, magi, years_from_start)


def get_standard_deduction(your_age: int, partner_age: int, magi=None,
                           years_from_start: float = 0.0) -> float:
    """
    Calculate the FEDERAL deduction based on ages and FILING_STATUS.

    2026 base deduction: MFJ $32,200 / Single $16,100 / HOH $24,150.
    Age-65+ add-on: $1,650 per spouse for MFJ; $2,050 for Single/HOH (per filer).
    Plus the OBBBA senior deduction (senior_deduction) through tax year 2028.
    For non-MFJ filers only the primary filer's age is considered (there is no
    second filer on the return), matching the single-return schedule.
    """
    status = normalize_filing_status()
    ages = [your_age, partner_age] if status == _FILING_MFJ else [your_age]
    return standard_deduction_for_return(status, ages, magi, years_from_start)


def progressive_tax(brackets, taxable_income: float) -> float:
    """Tax on ``taxable_income`` under an ascending [(upper_limit, rate), ...]
    schedule whose last limit is inf. The one implementation every federal and
    state calculation shares (account_simulation._progressive_tax delegates)."""
    if taxable_income <= 0:
        return 0
    tax = 0
    prev_bracket = 0
    for bracket_limit, rate in brackets:
        if taxable_income <= bracket_limit:
            tax += (taxable_income - prev_bracket) * rate
            break
        tax += (bracket_limit - prev_bracket) * rate
        prev_bracket = bracket_limit
    return tax


# 2026 federal long-term capital gains brackets by filing status, as
# (upper limit of taxable income, rate) -- Rev. Proc. 2025-32 section 4.03.
# Gains stack on top of ordinary taxable income
# (account_simulation.calculate_ltcg_tax). Indexed, so flat in today's dollars.
LTCG_BRACKETS_BY_STATUS = {
    _FILING_MFJ: [(98_900, 0.0), (613_700, 0.15), (float('inf'), 0.20)],
    _FILING_SINGLE: [(49_450, 0.0), (545_500, 0.15), (float('inf'), 0.20)],
    _FILING_HOH: [(66_200, 0.0), (579_600, 0.15), (float('inf'), 0.20)],
}

# -----------------------------------------------------------------------------
# PAYROLL (FICA) TAXES ON WAGES (2026 wage base)
# -----------------------------------------------------------------------------
# Per earner: Social Security 6.2% up to the wage base (2026: $184,500, SSA's
# October 2025 announcement; indexed, so flat in real terms), Medicare 1.45% on all
# wages. The 0.9% Additional Medicare Tax applies per RETURN above $250k (joint)
# / $200k (others); that threshold is not indexed, so like NIIT it decays in
# this real-dollar frame (real_frozen_threshold). 401(k) deferrals are FICA
# wages; HSA contributions made through payroll are not.
SS_WAGE_BASE = 184_500
SOCIAL_SECURITY_TAX_RATE = 0.062
MEDICARE_TAX_RATE = 0.0145
ADDITIONAL_MEDICARE_TAX_RATE = 0.009
ADDITIONAL_MEDICARE_THRESHOLD_BY_STATUS = {
    _FILING_MFJ: 250_000, _FILING_SINGLE: 200_000, _FILING_HOH: 200_000,
}

# -----------------------------------------------------------------------------
# ROTH IRA INCOME PHASE-OUT (2026 MAGI ranges, IRS Notice 2025-67; indexed ->
# flat in real terms). The Money check-up reads this same table
# (ui/utils/simple_finance.roth_phaseout).
# -----------------------------------------------------------------------------
ROTH_IRA_PHASEOUT_BY_STATUS = {
    _FILING_MFJ: (242_000, 252_000),
    _FILING_SINGLE: (153_000, 168_000),
    _FILING_HOH: (153_000, 168_000),
}


def roth_ira_allowed(desired: float, magi: float, status=None) -> float:
    """Direct Roth IRA contribution allowed at ``magi`` (the return's income):
    the full amount below the phase-out range, nothing above it, linear in
    between."""
    desired = max(0.0, float(desired or 0.0))
    lo, hi = ROTH_IRA_PHASEOUT_BY_STATUS[normalize_filing_status(status)]
    if magi <= lo:
        return desired
    if magi >= hi:
        return 0.0
    return desired * (hi - magi) / (hi - lo)


# -----------------------------------------------------------------------------
# STATE INCOME TAX (all 50 states + DC; data in state_tax_data.py)
# -----------------------------------------------------------------------------
def _state_data():
    """The state_tax_data module, imported on first use and cached in a
    lowercase global (config otherwise holds plain data; a snapshot that drops
    the cache just causes a re-import)."""
    mod = globals().get("_state_data_cache")
    if mod is not None:
        return mod
    try:
        from . import state_tax_data as mod
    except ImportError:  # config.py loaded by file path (examples/*.py)
        import importlib.util
        import os
        import sys
        mod = sys.modules.get("state_tax_data")
        if mod is None:
            spec = importlib.util.spec_from_file_location(
                "state_tax_data", os.path.join(os.path.dirname(__file__), "state_tax_data.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sys.modules["state_tax_data"] = mod
    globals()["_state_data_cache"] = mod
    return mod

STATE_NONE = "No state tax"   # legacy choice: no state income tax
STATE_FLAT = "Other"          # a flat rate, YOUR_MARGINAL_TAX_RATE


def resolve_state_code(choice=None) -> str:
    """Canonical STATE_CHOICE: a two-letter code, STATE_NONE or STATE_FLAT.

    Accepts codes in any case, full state names, and the legacy UI strings.
    Unknown values fall back to "CA" (the historical default)."""
    if choice is None:
        choice = STATE_CHOICE
    s = str(choice).strip()
    if s in (STATE_NONE, STATE_FLAT):
        return s
    low = s.lower()
    if low in ("none", "no state income tax", "no state tax"):
        return STATE_NONE
    if low.startswith("other") or low.startswith("another state"):
        return STATE_FLAT
    if s.upper() in _state_data().STATES:
        return s.upper()
    for code, row in _state_data().STATES.items():
        if row["name"].lower() == low:
            return code
    return "CA"


def state_display_name(choice=None) -> str:
    code = resolve_state_code(choice)
    if code == STATE_NONE:
        return "No state income tax"
    if code == STATE_FLAT:
        return "Flat-rate state"
    return _state_data().STATES[code]["name"]


def state_tax_rules(choice=None, status=None, people=None, flat_rate=None) -> dict:
    """Plain parameters of one STATE return: brackets, deduction and rules.

    ``people`` is how many personal exemptions the return claims (default 2 on
    a joint return, else 1). ``flat_rate`` overrides YOUR_MARGINAL_TAX_RATE for
    the flat "Other" choice.
    """
    code = resolve_state_code(choice)
    status = normalize_filing_status(status)
    if people is None:
        people = 2 if status == _FILING_MFJ else 1
    rules = {
        "code": code, "name": state_display_name(code), "status": status,
        "year": _state_data().TAX_YEAR, "confidence": "high", "note": "",
        "brackets": [(float('inf'), 0.0)], "deduction": 0.0,
        "social_security": "exempt", "retirement_exclusion": None,
        "ltcg_exclusion": 0.0, "pretax_401k_taxed": False, "hsa_taxed": False,
        "payroll": None, "people": int(people), "exemption_credits": None,
        "surtax": None,
    }
    if code == STATE_NONE:
        return rules
    if code == STATE_FLAT:
        rate = YOUR_MARGINAL_TAX_RATE if flat_rate is None else flat_rate
        rules.update(brackets=[(float('inf'), max(0.0, float(rate or 0.0)))],
                     deduction=float(STANDARD_DEDUCTION_BY_STATUS[status]),
                     confidence="approx",
                     note="A flat rate you entered, on income above the federal "
                          "standard deduction.")
        return rules
    row = _state_data().STATES[code]
    std = row["std_deduction"]
    std = STANDARD_DEDUCTION_BY_STATUS[status] if std == "federal" else std[status]
    exemption = row.get("exemption", 0) or 0
    exemption = exemption[status] if isinstance(exemption, dict) else exemption * people
    rules.update(
        year=row["year"], confidence=row["confidence"], note=row.get("note", ""),
        brackets=row["brackets"][status], deduction=float(std + exemption),
        social_security=row.get("social_security", "exempt"),
        retirement_exclusion=row.get("retirement_exclusion"),
        ltcg_exclusion=float(row.get("ltcg_exclusion", 0.0) or 0.0),
        pretax_401k_taxed=bool(row.get("pretax_401k_taxed", False)),
        hsa_taxed=bool(row.get("hsa_taxed", False)),
        payroll=row.get("payroll"),
        exemption_credits=row.get("exemption_credits"),
        surtax=row.get("surtax"),
    )
    return rules


def state_income_tax(rules: dict, taxable_income: float, seniors: int = 0,
                     dependents: int = 0, agi=None) -> float:
    """State income tax of one return on ``taxable_income`` (after the
    deduction): the bracket tax, less the state's nonrefundable exemption
    credits (one personal credit per person on the return, one per
    ``seniors`` person 65+, one per ``dependents`` child), plus any surtax.

    Each credit is cut by ``phaseout_per_step`` per ``phaseout_step`` (or part)
    of ``agi`` above the threshold; ``agi`` None = taxable income + deduction.
    """
    tax = progressive_tax(rules["brackets"], taxable_income)
    credits = rules.get("exemption_credits")
    if credits and tax > 0:
        amounts = ([credits["personal"]] * int(rules.get("people", 1))
                   + [credits["senior"]] * int(seniors)
                   + [credits["dependent"]] * int(dependents))
        if agi is None:
            agi = max(0.0, taxable_income) + float(rules["deduction"])
        over = agi - credits["phaseout_agi"][rules["status"]]
        # No module imports here: config's module globals are snapshotted as plain data.
        cut = (credits["phaseout_per_step"] * int(-(-round(over, 6) // credits["phaseout_step"]))
               if over > 0 else 0)
        tax = max(0.0, tax - sum(max(0, a - cut) for a in amounts))
    surtax = rules.get("surtax")
    if surtax:
        tax += surtax["rate"] * max(0.0, taxable_income - surtax["threshold"])
    return tax


def state_exempts_social_security(rules: dict, return_income: float) -> bool:
    """Does this state return exempt Social Security at ``return_income``?"""
    if not MODEL_CA_EXEMPTS_SOCIAL_SECURITY:
        return False
    rule = rules.get("social_security", "exempt")
    if rule == "exempt":
        return True
    if rule == "taxed":
        return False
    limit = rule.get("exempt_below_agi", {}).get(rules["status"], 0)
    return return_income < limit


def state_retirement_exclusion(rules: dict, age) -> float:
    """Yearly per-person traditional 401(k)/IRA amount the state exempts at ``age``."""
    best = 0.0
    for tier in rules.get("retirement_exclusion") or ():
        if age is not None and age >= tier["min_age"]:
            best = max(best, float(tier["per_person"]))
    return best


# -----------------------------------------------------------------------------
# WORKING-YEAR TAKE-HOME (one function for the engine and the UI)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# CHILD TAX CREDIT (working years)
# -----------------------------------------------------------------------------
# Federal credit per qualifying child under 17 (One Big Beautiful Bill Act: $2,200
# from tax year 2025, indexed after that; the $1,700 refundable part is the
# "additional" credit, limited to 15% of earned income over $2,500). It phases out
# by $50 per $1,000 of MAGI over $200,000 (single / head of household) or $400,000
# (joint) -- thresholds that are NOT indexed, so they decay in this real frame like
# the other frozen-nominal thresholds. The credit amounts are indexed, hence flat
# in real terms (IRC 24; 2026 Schedule 8812).
#
# Utilization is PER RETURN, and the children are assigned to the return(s)
# where they are worth most (allocate_child_tax_credit): an unmarried couple
# may split qualifying children between their two returns (each child whole,
# claimed by one parent only -- IRC 152(c)(4) tie-breakers apply only when
# both claim the same child), so fixing every child on the primary's return
# discarded the whole credit whenever the primary had no/low tax or earned
# income and the partner did. Filing statuses are taken as configured (a
# head-of-household return keeps at least one child, which its status needs;
# the partner's Single status is not re-optimized to HOH). Married filing
# separately is not modeled anywhere and raises (normalize_filing_status).
#
# The same allocation runs over the WHOLE year's tax: working_year_taxes
# claims the credit against wage tax, and the portfolio tax then books only
# the INCREMENTAL credit as withdrawal/conversion/gain income arrives
# (account_simulation._household_federal_tax), so a remainder the wage tax
# could not absorb (past the refundable cap) still offsets portfolio tax on
# the same return -- and the phase-out MAGI includes that income. Earned
# income for the refundable part is Box-1 wages (pay minus pre-tax 401(k)
# and payroll HSA, per the Schedule 8812 earned-income worksheet), never
# pensions, Social Security, withdrawals or gains.
# Set MODEL_CHILD_TAX_CREDIT False to leave it out.
MODEL_CHILD_TAX_CREDIT = True
CHILD_TAX_CREDIT_PER_CHILD = 2_200
CHILD_TAX_CREDIT_REFUNDABLE_MAX = 1_700
CHILD_TAX_CREDIT_AGE_LIMIT = 17          # a child must be younger than this
CHILD_TAX_CREDIT_EARNED_INCOME_FLOOR = 2_500
CHILD_TAX_CREDIT_REFUNDABLE_RATE = 0.15
CHILD_TAX_CREDIT_PHASEOUT_PER_1000 = 50
CHILD_TAX_CREDIT_PHASEOUT_START = {_FILING_MFJ: 400_000, _FILING_SINGLE: 200_000,
                                   _FILING_HOH: 200_000}


def children_under_17(years_from_start: float = 0.0, children=None) -> int:
    """Children who count for the child tax credit ``years_from_start`` years from
    now: born by then and still under 17. ``children`` is a CHILDREN-shaped list
    (None = this config's)."""
    kids = normalize_children(CHILDREN if children is None else children)
    return sum(1 for c in kids
               if 0 <= years_from_start - c["years_until_birth"] < CHILD_TAX_CREDIT_AGE_LIMIT)


_count_children_under_17 = children_under_17      # working_year_taxes has a parameter of that name


def child_tax_credit(n_children: int, income_tax: float, magi: float, earned_income: float,
                     status=None, years_from_start: float = 0.0,
                     payroll_taxes: float = None, eitc: float = 0.0) -> float:
    """Dollars the child tax credit takes off the federal income tax of ONE
    return (Schedule 8812 Parts I-II): the credit (phased out by $50 per
    $1,000 or part thereof of MAGI above $400k joint / $200k other) first
    reduces the tax to zero, then the refundable additional credit pays out
    the rest, up to $1,700 a child and 15% of earned income over $2,500.
    Can exceed ``income_tax`` (a refund).

    ``payroll_taxes`` (Social Security + Medicare + Additional Medicare
    withheld, W-2 boxes 4+6) enables the Part II-B alternative for three or
    more qualifying children: the refundable limit is the LARGER of the 15%
    formula and payroll taxes minus the earned income credit (``eitc``).
    The household flows do not pass it: the EITC itself is not modeled, and
    at the low earned incomes where Part II-B could win the EITC it must be
    reduced by is usually larger, so passing payroll taxes with eitc=0
    would overstate the refundable part. The primitive supports it so the
    formula is pinned and ready if the EITC is ever modeled."""
    if not MODEL_CHILD_TAX_CREDIT or n_children <= 0:
        return 0.0
    start = real_frozen_threshold(
        CHILD_TAX_CREDIT_PHASEOUT_START[normalize_filing_status(status)], years_from_start)
    over = max(0.0, magi - start)
    # No module imports here: config's module globals are snapshotted as plain data.
    reduction = CHILD_TAX_CREDIT_PHASEOUT_PER_1000 * int(-(-round(over, 6) // 1_000))
    credit = max(0.0, n_children * CHILD_TAX_CREDIT_PER_CHILD - reduction)
    used = min(credit, max(0.0, income_tax))
    refundable_limit = (CHILD_TAX_CREDIT_REFUNDABLE_RATE
                        * max(0.0, earned_income - CHILD_TAX_CREDIT_EARNED_INCOME_FLOOR))
    if payroll_taxes is not None and n_children >= 3:
        refundable_limit = max(refundable_limit,
                               max(0.0, payroll_taxes - max(0.0, eitc or 0.0)))
    refundable = min(credit - used, n_children * CHILD_TAX_CREDIT_REFUNDABLE_MAX,
                     refundable_limit)
    return used + max(0.0, refundable)


def child_credit_allocations(n_children: int, statuses) -> list:
    """Every way to split ``n_children`` whole children across the returns
    with filing ``statuses`` (one or two returns), as tuples in return
    order. A head-of-household return keeps at least one child when there
    are enough children to go round: its status needs a qualifying person,
    and statuses are taken as configured, not re-optimized."""
    n = max(0, int(n_children))
    if len(statuses) <= 1:
        return [(n,)]
    hoh = [normalize_filing_status(s) == _FILING_HOH for s in statuses[:2]]
    out = []
    for first in range(n + 1):
        alloc = (first, n - first)
        if n >= sum(hoh) and any(h and a == 0 for h, a in zip(hoh, alloc)):
            continue
        out.append(alloc)
    return out or [(n, 0)]


def allocate_child_tax_credit(n_children: int, returns, years_from_start: float = 0.0):
    """Assign the children to the one or two returns where the federal
    credit is worth most in total. ``returns`` is a list of dicts with
    ``tax`` (pre-credit federal income tax), ``magi``, ``earned_income``
    and ``status``. Returns ``(allocation, credits)`` tuples in return
    order; ties keep as many children as possible on the first return, so
    a household the old fixed assignment already served is unchanged."""
    best = None
    for alloc in child_credit_allocations(
            n_children, [r.get("status") for r in returns]):
        credits = tuple(
            child_tax_credit(k, r["tax"], r["magi"], r["earned_income"],
                             r.get("status"), years_from_start)
            for k, r in zip(alloc, returns))
        score = (round(sum(credits), 6), alloc[0])
        if best is None or score > best[0]:
            best = (score, alloc, credits)
    return best[1], best[2]


def working_year_taxes(your_wages: float = 0.0, partner_wages: float = 0.0, *,
                       your_other: float = 0.0, partner_other: float = 0.0,
                       your_401k: float = 0.0, partner_401k: float = 0.0,
                       your_hsa: float = 0.0, partner_hsa: float = 0.0,
                       your_hsa_employer: float = 0.0,
                       your_age=None, partner_age=None, status=None,
                       partner=None, state=None, flat_rate=None,
                       years_from_start: float = 0.0, children_under_17=None,
                       your_deduction: float = 0.0,
                       your_pension: float = 0.0, partner_pension: float = 0.0,
                       your_ss_taxable: float = 0.0,
                       partner_ss_taxable: float = 0.0) -> dict:
    """Income and payroll taxes on a working year's pay, and the take-home.

    The single source of the working-year tax: simulate_accumulation_year (via
    account_simulation.working_year_cashflow) and the sidebar's Taxes panel
    (ui/utils/derived.compute_taxes) both call it, so the tax shown is the tax
    simulated.

    Wages are base + bonus + RSU (FICA applies); "other" income is ordinary
    income without FICA. 401(k) and HSA amounts are pre-tax payroll deferrals:
    they lower federal and (unless the state says otherwise) state taxable
    income; 401(k) deferrals still pay FICA, HSA payroll contributions don't.

    ``your_hsa_employer`` is your employer's HSA deposit. It is not in ``your_wages``
    and not paid from take-home: federally it is not income and not FICA wages, but
    a state that taxes HSA contributions (rules["hsa_taxed"], California) taxes it
    as it taxes your own.

    ``your_pension`` / ``partner_pension`` are the TAXABLE part of each
    person's pension: ordinary income without FICA, with the state's
    retirement-income exclusion applied to it (by that person's age). The
    untaxed part of a pension is not income and is not passed here.

    ``your_ss_taxable`` / ``partner_ss_taxable`` are the federally taxable
    part of each person's Social Security (the provisional-income rule,
    computed by the caller): ordinary income for federal tax and AGI, no
    FICA, and state-taxed only where the state's Social Security rule
    taxes it -- most states exempt it, as the retirement path already
    applied. Passing it inside ``your_other`` (the old route) state-taxed
    it everywhere.

    ``your_deduction`` is an above-the-line deduction on your return (the
    student loan interest deduction): it lowers your AGI, federal and state
    taxable income, but not FICA.

    ``children_under_17`` is the number of children the child tax credit counts
    (None = this config's CHILDREN at ``years_from_start``). The children are
    assigned to the return(s) where the federal credit plus the state
    dependent credit is worth most (an unmarried couple may split them; a
    joint return takes them all), and the credit may push a return's federal
    tax below zero (the refundable part is paid out). Earned income for the
    refundable part is Box-1 wages: pay minus pre-tax 401(k) and payroll HSA.
    The result carries ``child_credit`` (total dollars) and
    ``child_credit_allocation`` ({"you": n, "partner": n} children claimed
    per return; on one return they are all under "you").

    Returns a married couple's joint return (or a single person's return) as
    one return; an unmarried couple (files_two_returns) as two, you on
    ``status`` and your partner as Single. Defaults come from the active config
    (FILING_STATUS, has_partner(), STATE_CHOICE, YOUR_MARGINAL_TAX_RATE, ages).

    Returns {"federal", "state", "state_payroll", "fica", "total", "take_home",
    "two_returns", "you": {...}, "partner": {...}}, each person carrying
    gross / deferrals / agi / federal / state / fica / total / take_home. On a
    joint return each person's share of the income tax is pro-rata to their
    taxable income.
    """
    status = normalize_filing_status(status)
    if partner is None:
        partner = has_partner()
    if your_age is None:
        your_age = YOUR_AGE
    if partner_age is None:
        partner_age = PARTNER_AGE
    two = files_two_returns(status, partner)

    def _person(wages, other, k401, hsa, age, hsa_employer=0.0, pension=0.0,
                ss_taxable=0.0):
        wages = max(0.0, float(wages or 0.0))
        other = max(0.0, float(other or 0.0))
        pension = max(0.0, float(pension or 0.0))
        ss_taxable = max(0.0, float(ss_taxable or 0.0))
        k401 = min(max(0.0, float(k401 or 0.0)), wages)
        hsa = min(max(0.0, float(hsa or 0.0)), wages - k401)
        return {"wages": wages, "other": other, "k401": k401, "hsa": hsa, "age": age,
                "pension": pension, "ss_taxable": ss_taxable,
                "hsa_employer": max(0.0, float(hsa_employer or 0.0)),
                "agi": wages - k401 - hsa + other + pension + ss_taxable,
                "federal": 0.0, "state": 0.0, "state_payroll": 0.0, "fica": 0.0}

    you = _person(your_wages, your_other, your_401k, your_hsa, your_age, your_hsa_employer,
                  pension=your_pension, ss_taxable=your_ss_taxable)
    them = _person(partner_wages, partner_other, partner_401k, partner_hsa, partner_age,
                   pension=partner_pension, ss_taxable=partner_ss_taxable)
    adj = min(max(0.0, float(your_deduction or 0.0)), max(0.0, you["agi"]))
    you["agi"] -= adj
    you["adj"] = adj

    if two:
        returns = [(status, [you], [your_age]), (_FILING_SINGLE, [them], [partner_age])]
    else:
        ages = [your_age, partner_age] if (status == _FILING_MFJ and partner) else [your_age]
        returns = [(status, [you, them], ages)]

    kids = (_count_children_under_17(years_from_start) if children_under_17 is None
            else int(children_under_17))
    # Each return's pre-credit figures first: the children go where the
    # federal credit plus the state dependent credit is worth most, which
    # needs every return's tax, MAGI and earned income before any is claimed.
    infos = []
    for ret_status, people, ages in returns:
        agi = sum(p["agi"] for p in people)
        fed_taxable = max(0.0, agi - standard_deduction_for_return(ret_status, ages, agi,
                                                                   years_from_start))
        rules = state_tax_rules(state, ret_status, people=len(ages), flat_rate=flat_rate)
        ss_state_exempt = state_exempts_social_security(rules, agi)
        state_income = {id(p): (p["wages"] + p["other"] + p["pension"]
                                + (0.0 if ss_state_exempt else p["ss_taxable"])
                                - min(p["pension"],
                                      state_retirement_exclusion(rules, p["age"]))
                                - (0.0 if rules["pretax_401k_taxed"] else p["k401"])
                                - (0.0 if rules["hsa_taxed"] else p["hsa"])
                                + (p["hsa_employer"] if rules["hsa_taxed"] else 0.0)
                                - p.get("adj", 0.0))
                        for p in people}
        infos.append({
            "status": ret_status, "people": people, "ages": ages, "agi": agi,
            "federal_gross": progressive_tax(get_federal_brackets(ret_status), fed_taxable),
            # Box-1 wages: the Schedule 8812 earned-income worksheet starts
            # from Form 1040 line 1z, so pre-tax deferrals do not count.
            "earned_income": sum(p["wages"] - p["k401"] - p["hsa"] for p in people),
            "rules": rules, "state_income": state_income,
            "st_total": sum(state_income.values()),
            "seniors": sum(1 for a in ages if a is not None and a >= 65),
        })

    def _state_tax(info, dependents):
        return state_income_tax(
            info["rules"], max(0.0, info["st_total"] - info["rules"]["deduction"]),
            seniors=info["seniors"], dependents=dependents, agi=info["agi"])

    best = None
    for alloc in child_credit_allocations(kids, [i["status"] for i in infos]):
        credits = [child_tax_credit(k, i["federal_gross"], i["agi"],
                                    i["earned_income"], i["status"],
                                    years_from_start)
                   for k, i in zip(alloc, infos)]
        state_taxes = [_state_tax(i, k) for k, i in zip(alloc, infos)]
        # Maximize federal credit minus state tax; ties keep children on
        # the first return (the historical assignment).
        score = (round(sum(credits) - sum(state_taxes), 6), alloc[0])
        if best is None or score > best[0]:
            best = (score, alloc, credits, state_taxes)
    _score, allocation, credits, state_taxes = best

    for info, credit, state_tax in zip(infos, credits, state_taxes):
        ret_status, people = info["status"], info["people"]
        agi, rules = info["agi"], info["rules"]
        state_income, st_total = info["state_income"], info["st_total"]
        federal = info["federal_gross"] - credit
        # Additional Medicare Tax is a per-return amount on combined wages.
        med_wages = sum(p["wages"] - p["hsa"] for p in people)
        threshold = real_frozen_threshold(
            ADDITIONAL_MEDICARE_THRESHOLD_BY_STATUS[ret_status], years_from_start)
        extra_medicare = ADDITIONAL_MEDICARE_TAX_RATE * max(0.0, med_wages - threshold)
        for p in people:
            fica_wages = p["wages"] - p["hsa"]
            p["fica"] = (SOCIAL_SECURITY_TAX_RATE * min(fica_wages, SS_WAGE_BASE)
                         + MEDICARE_TAX_RATE * fica_wages
                         + (extra_medicare * fica_wages / med_wages if med_wages > 0 else 0.0))
            # Pro-rata to AGI; a refundable credit can make the return's tax
            # negative at zero AGI, and that refund must still land on
            # somebody (the first person on the return), not vanish.
            p["federal"] = (federal * p["agi"] / agi if agi > 0
                            else (federal if p is people[0] else 0.0))
            p["state"] = (state_tax * state_income[id(p)] / st_total if st_total > 0
                          else (state_tax if p is people[0] else 0.0))
            pay = rules.get("payroll")
            if pay:
                cap = pay.get("wage_cap")
                p["state_payroll"] = pay["rate"] * (p["wages"] if cap is None else min(p["wages"], cap))

    out = {"two_returns": two, "child_credit": sum(credits),
           "child_credit_allocation": {
               "you": allocation[0],
               "partner": allocation[1] if len(allocation) > 1 else 0}}
    for key, p in (("you", you), ("partner", them)):
        state_total = p["state"] + p["state_payroll"]
        total = p["federal"] + state_total + p["fica"]
        gross = p["wages"] + p["other"] + p["pension"] + p["ss_taxable"]
        out[key] = {
            "gross": gross, "wages": p["wages"], "other": p["other"],
            "earned_income": p["wages"] - p["k401"] - p["hsa"],
            "pension": p["pension"], "ss_taxable": p["ss_taxable"],
            "deferrals": p["k401"] + p["hsa"], "agi": p["agi"],
            "federal": p["federal"], "state": state_total,
            "state_payroll": p["state_payroll"], "fica": p["fica"], "total": total,
            "take_home": gross - p["k401"] - p["hsa"] - total,
        }
    for k in ("federal", "state", "state_payroll", "fica", "total", "take_home"):
        out[k] = out["you"][k] + out["partner"][k]
    return out

# -----------------------------------------------------------------------------
# EARLY WITHDRAWAL PENALTIES
# -----------------------------------------------------------------------------
# IRS penalties for withdrawing from retirement accounts before qualified age.

EARLY_WITHDRAWAL_AGE_401K_IRA = 59.5  # Age for penalty-free 401k/IRA withdrawals
EARLY_WITHDRAWAL_AGE_HSA = 65         # Age for penalty-free HSA non-medical withdrawals

EARLY_WITHDRAWAL_PENALTY_401K_IRA = 0.10  # 10% penalty
EARLY_WITHDRAWAL_PENALTY_HSA = 0.20       # 20% penalty for non-medical

# Note: Roth contributions can be withdrawn tax/penalty-free anytime.
# Roth EARNINGS face 10% penalty before 59.5 (and 5-year rule).
# For simplicity, the simulator assumes Roth is withdrawn last when age >= 59.5.

def calculate_early_withdrawal_penalty(amount: float, account_type: str,
                                       age: float, is_medical: bool = False,
                                       separation_age: float = None,
                                       sepp_covered: bool = False) -> float:
    """
    Calculate early withdrawal penalty for retirement account withdrawals.

    Args:
        amount: Withdrawal amount
        account_type: One of 'traditional_401k', 'traditional_ira', 'hsa', 'roth'
        age: Current age of account owner
        is_medical: Whether HSA withdrawal is for qualified medical expenses
        separation_age: Age the owner left their employer. With
            RULE_OF_55_ENABLED, separating at/after 55 makes the CURRENT
            EMPLOYER's 401(k) penalty-free — IRAs never qualify.
        sepp_covered: True when this withdrawal is part of an active 72(t)
            SEPP schedule, which is a statutory penalty exception.

    Returns:
        Penalty amount (0 if no penalty applies)
    """
    if amount <= 0:
        return 0

    if account_type in ['traditional_401k', 'traditional_ira']:
        if age < EARLY_WITHDRAWAL_AGE_401K_IRA:
            # 72(t) SEPP: penalty-free regardless of account type.
            if sepp_covered:
                return 0
            # Rule of 55: employer plan only, and only if the separation from
            # service happened during/after the year you turned 55.
            if (RULE_OF_55_ENABLED
                    and account_type == 'traditional_401k'
                    and separation_age is not None
                    and separation_age >= RULE_OF_55_MIN_SEPARATION_AGE
                    and age >= separation_age):
                return 0
            return amount * EARLY_WITHDRAWAL_PENALTY_401K_IRA

    elif account_type == 'hsa':
        # HSA: No penalty if for medical expenses, 20% penalty otherwise before 65
        if not is_medical and age < EARLY_WITHDRAWAL_AGE_HSA:
            return amount * EARLY_WITHDRAWAL_PENALTY_HSA

    # Roth contributions: no penalty (simplification - we withdraw contributions first)
    # Cash/Taxable: no penalty

    return 0

# -----------------------------------------------------------------------------
# NET INVESTMENT INCOME TAX (NIIT)
# -----------------------------------------------------------------------------
# 3.8% additional tax on net investment income for high earners.
# Applies to interest, dividends, capital gains, rental income, etc.

NIIT_THRESHOLD_MFJ = 250_000     # MAGI threshold, married filing jointly
NIIT_THRESHOLD_SINGLE = 200_000  # Single and head of household
NIIT_RATE = 0.038                # 3.8% surtax

def calculate_niit(magi: float, net_investment_income: float,
                   years_from_start: float = 0.0, status=None) -> float:
    """
    Calculate Net Investment Income Tax (3.8% surtax).

    Args:
        magi: Modified Adjusted Gross Income of the return
        net_investment_income: Investment income (interest, dividends, capital gains)
        status: filing status of the return (default the active one)

    Returns:
        NIIT tax amount
    """
    # $250k MFJ / $200k others have been frozen in NOMINAL dollars since 2013 ->
    # they decay in real terms (see real_frozen_threshold).
    nominal = (NIIT_THRESHOLD_MFJ if normalize_filing_status(status) == _FILING_MFJ
               else NIIT_THRESHOLD_SINGLE)
    niit_threshold = real_frozen_threshold(nominal, years_from_start)
    if magi <= niit_threshold:
        return 0

    # NIIT applies to the LESSER of:
    # 1) Net investment income
    # 2) Amount by which MAGI exceeds threshold
    excess_magi = magi - niit_threshold
    taxable_amount = min(net_investment_income, excess_magi)

    return taxable_amount * NIIT_RATE

# -----------------------------------------------------------------------------
# MEDICARE IRMAA (Income-Related Monthly Adjustment Amount)
# -----------------------------------------------------------------------------
# Higher-income beneficiaries pay more for Medicare Parts B and D.
#
# 2026 figures, CMS fact sheet "2026 Medicare Parts B Premiums and Deductibles"
# (November 14, 2025): standard Part B premium $202.90 a month per person;
# tier boundaries and the Part B / Part D monthly surcharges below. In law the
# tier is set by MAGI from TWO years earlier (2024 income sets 2026 premiums;
# SSA: MAGI is AGI plus tax-exempt interest, usually from two-year-old IRS
# data). The engine now tracks each return's MAGI by year and prices a
# premium year from the MAGI recorded two years before it, so a Roth
# conversion or home-sale gain at 63-64 sets the premiums at 65-66 and a
# spike at 66 is charged at 68, not at 66. IRMAA IS indexed to inflation, so
# holding its thresholds flat in this all-real frame is consistent (they are
# deliberately not decayed). Tax-exempt interest is not an input anywhere in
# the model, so recorded MAGI is AGI as the engine recognizes it (taxable
# Social Security included, the nontaxable part excluded -- the opposite of
# the ACA add-back below).
# Prior-year MAGI seeding for the two-year IRMAA lookback. A plan that starts
# at 64 or 65+ needs MAGI from before the first simulated year: premiums in
# the first year read IRMAA_PRIOR_MAGI_2Y_AGO and in the second year
# IRMAA_PRIOR_MAGI_1Y_AGO (the partner keys are the partner return's, for an
# unmarried couple; on a joint return the first pair is the joint MAGI).
# None (default) = unknown: the engine then falls back to the current year's
# MAGI for that premium year, the old convention, as an explicit assumption
# rather than a silent one. Set the figures (today's dollars) when the last
# working years were much richer or poorer than the retirement years.
IRMAA_PRIOR_MAGI_2Y_AGO = None
IRMAA_PRIOR_MAGI_1Y_AGO = None
PARTNER_IRMAA_PRIOR_MAGI_2Y_AGO = None
PARTNER_IRMAA_PRIOR_MAGI_1Y_AGO = None

# SSA-44 life-changing-event relief. When work stops or hours are reduced
# (or another listed event: marriage, divorce, widowhood, loss of
# income-producing property, a pension plan ending), SSA can set IRMAA from a
# more recent year's MAGI instead of the two-year-old return. Relief is
# never assumed: it applies only when IRMAA_SSA44_RELIEF is True AND
# IRMAA_SSA44_EVENT_AGE (the primary's age in the event year) is set, and
# then only to premium years whose lookback year is the event year or
# earlier (the event year's return still holds pre-event income), priced
# from the current year's MAGI as the estimate filed with SSA. A Roth
# conversion or capital gain is not a qualifying event; do not switch this
# on for one.
IRMAA_SSA44_RELIEF = False
IRMAA_SSA44_EVENT_AGE = None

MEDICARE_PART_B_STANDARD_MONTHLY = 202.90
# What each Medicare member pays on top of Part B: a Part D drug plan and a
# Medigap (supplement) policy. An ESTIMATE, not a CMS figure and not from the
# verification report: about $40 for Part D (the 2026 base beneficiary premium
# is $38.99) plus about $160 for a Medigap Plan G at 65. Both vary a lot by
# plan, state and age. The Part D IRMAA surcharge is added on top.
MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON = 200
# Format: (MAGI above which the tier starts, monthly Part B premium,
# monthly Part D surcharge), per person. Tier 0 starts at 0; the top tier
# starts AT its boundary ($750k joint / $500k single), every other tier just
# above it.
MEDICARE_IRMAA_BRACKETS_MFJ = [
    (0,        202.90,  0.00),      # Standard premium (no surcharge)
    (218_000,  284.10,  14.50),     # First surcharge tier
    (274_000,  405.80,  37.50),
    (342_000,  527.50,  60.40),
    (410_000,  649.20,  83.30),
    (750_000,  689.90,  91.00),     # Maximum tier
]
# Single, head of household (and any other individual return).
MEDICARE_IRMAA_BRACKETS_SINGLE = [
    (0,        202.90,  0.00),
    (109_000,  284.10,  14.50),
    (137_000,  405.80,  37.50),
    (171_000,  527.50,  60.40),
    (205_000,  649.20,  83.30),
    (500_000,  689.90,  91.00),
]


def medicare_irmaa_tier(magi: float, status=None) -> int:
    """IRMAA tier (0 = standard premium .. 5 = top) for ``magi`` on a return of
    ``status``: above a boundary for tiers 1-4, at or above it for the top."""
    brackets = (MEDICARE_IRMAA_BRACKETS_MFJ if normalize_filing_status(status) == _FILING_MFJ
                else MEDICARE_IRMAA_BRACKETS_SINGLE)
    top = len(brackets) - 1
    tier = 0
    for i, (threshold, _b, _d) in enumerate(brackets[1:], start=1):
        if magi > threshold or (i == top and magi >= threshold):
            tier = i
        else:
            break
    return tier


def calculate_medicare_irmaa(magi: float, inflation_factor: float = 1.0,
                             enrollees: int = 2, status=None) -> float:
    """
    Calculate annual Medicare premiums including IRMAA surcharges.

    Per enrollee: the Part B premium of the MAGI tier, the Part D surcharge of
    that tier, and MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON (Part D plan +
    Medigap estimate).

    Args:
        magi: Modified AGI of ONE return, from two years before the premium
            year (the engine's lookback supplies it; a direct caller pricing
            a hypothetical passes that return's lookback MAGI). It is never
            a household total to be split: an unmarried couple's two returns
            are priced separately, each on its own MAGI, because halving the
            household total misstates both tiers whenever incomes are uneven.
        inflation_factor: Inflation adjustment for future years
        enrollees: How many people are actually enrolled in Medicare. Defaults to
            2 (a couple, both age 65+) which is the historical behavior. Pass 1
            for a single filer, or for an age-gapped couple in the years when
            only one spouse has reached MEDICARE_AGE -- billing two premiums for
            a household with one eligible person overstated the cost.
        status: filing status of the return ``magi`` came from. Default: the
            active one. For an unmarried couple pass each person's own
            return status (``return_status(owner)``) with their own MAGI.

    Returns:
        Annual Medicare premiums (Part B + Part D + supplement) for ``enrollees`` people
    """
    if status is None:
        status = normalize_filing_status()
    brackets = (MEDICARE_IRMAA_BRACKETS_MFJ if normalize_filing_status(status) == _FILING_MFJ
                else MEDICARE_IRMAA_BRACKETS_SINGLE)
    _threshold, part_b_monthly, part_d_monthly = brackets[medicare_irmaa_tier(magi, status)]
    monthly = part_b_monthly + part_d_monthly + float(MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON or 0)
    annual_premium = monthly * 12 * max(0, int(enrollees))
    return annual_premium * inflation_factor

# -----------------------------------------------------------------------------
# REQUIRED MINIMUM DISTRIBUTIONS (RMDs)
# -----------------------------------------------------------------------------
# SECURE 2.0 Act: RMDs start at age 73 (for those born 1951-1959).
# For those born 1960+: RMDs start at age 75 (effective 2033).

def get_rmd_start_age(birth_year: int) -> int:
    """
    Calculate RMD start age based on SECURE 2.0 Act rules.

    - Born 1950 or earlier: Age 72
    - Born 1951-1959: Age 73
    - Born 1960 or later: Age 75
    """
    if birth_year <= 1950:
        return 72
    elif birth_year <= 1959:
        return 73
    else:
        return 75

# Birth years for the RMD start age, DERIVED from age (age is the input; a
# separate birth year could only disagree with it). Someone right at the
# 1959/1960 cutoff could land a year off, depending on their birthday.
YOUR_BIRTH_YEAR = CURRENT_YEAR - YOUR_AGE
PARTNER_BIRTH_YEAR = CURRENT_YEAR - PARTNER_AGE

RMD_START_AGE = get_rmd_start_age(YOUR_BIRTH_YEAR)  # 75 (for those born 1960+)

# IRS Uniform Lifetime Table (for calculating RMDs).
# Extended to age 120 for edge case handling.
RMD_TABLE = {
    72: 27.4,  # For those born 1950 or earlier (backward compatibility)
    73: 26.5,  74: 25.5,  75: 24.6,  76: 23.7,  77: 22.9,
    78: 22.0,  79: 21.1,  80: 20.2,  81: 19.4,  82: 18.5,
    83: 17.7,  84: 16.8,  85: 16.0,  86: 15.2,  87: 14.4,
    88: 13.7,  89: 12.9,  90: 12.2,  91: 11.5,  92: 10.8,
    93: 10.1,  94: 9.5,   95: 8.9,   96: 8.4,   97: 7.8,
    98: 7.3,   99: 6.8,   100: 6.4,  101: 6.0,  102: 5.6,
    103: 5.2,  104: 4.9,  105: 4.6,  106: 4.3,  107: 4.1,
    108: 3.9,  109: 3.7,  110: 3.5,  111: 3.4,  112: 3.3,
    113: 3.1,  114: 3.0,  115: 2.9,  116: 2.8,  117: 2.7,
    118: 2.5,  119: 2.3,  120: 2.0,
}

# Default distribution period for ages beyond the table
DEFAULT_RMD_DISTRIBUTION_PERIOD = 2.0

def calculate_rmd(account_balance: float, age: int, start_age: int = RMD_START_AGE) -> float:
    """
    Calculate Required Minimum Distribution for a traditional account.

    Args:
        account_balance: Balance as of Dec 31 of prior year
        age: Account owner's age
        start_age: Owner's RMD start age (from their birth year). Defaults to the
            module-global RMD_START_AGE for backward compatibility.

    Returns:
        Required minimum distribution amount
    """
    if age < start_age or account_balance <= 0:
        return 0

    # Get distribution period from table, use default for ages beyond table
    distribution_period = RMD_TABLE.get(age, DEFAULT_RMD_DISTRIBUTION_PERIOD)

    # Guard against division by zero (should never happen with valid table)
    if distribution_period <= 0:
        distribution_period = DEFAULT_RMD_DISTRIBUTION_PERIOD

    return account_balance / distribution_period

# -----------------------------------------------------------------------------
# ROTH CONVERSION STRATEGY
# -----------------------------------------------------------------------------
# Convert Traditional 401k/IRA to Roth during low-income early retirement years
# (before Social Security kicks in at 67). The optimal strategy is to "fill up"
# lower tax brackets with conversions.

ENABLE_ROTH_CONVERSION = True  # Toggle Roth conversion strategy on/off

# Fill each year's ordinary income up to this amount with conversions. None
# (default) = the top of the 12% bracket for the return's filing status (2026:
# $100,800 joint, $50,400 single, $67,450 head of household -- read from
# FEDERAL_BRACKETS_BY_STATUS); a number applies to every return. Compared
# against the year's ordinary income (before the standard deduction), so the
# fill stops short of the bracket top by the deduction -- a deliberately
# conservative reading. Taxable Social Security counts in that ordinary
# income: conversions are sized AFTER it, including the extra benefits the
# conversion itself makes taxable (the provisional-income formula), so a
# year claiming Social Security converts less than the bare bracket room.
ROTH_CONVERSION_TARGET_BRACKET = None
ROTH_CONVERSION_TARGET_BY_STATUS = {
    status: brackets[1][0] for status, brackets in FEDERAL_BRACKETS_BY_STATUS.items()
}


def roth_conversion_target(status=None) -> float:
    """Ordinary-income level Roth conversions fill up to on a return."""
    if ROTH_CONVERSION_TARGET_BRACKET is not None:
        return float(ROTH_CONVERSION_TARGET_BRACKET)
    return float(ROTH_CONVERSION_TARGET_BY_STATUS[normalize_filing_status(status)])


# Maximum conversion per year (can set lower if desired).
ROTH_CONVERSION_MAX_ANNUAL = 100_000

# Stop conversions once SS starts (income becomes higher).
ROTH_CONVERSION_STOP_AGE = 67

# -----------------------------------------------------------------------------
# ACA HEALTH INSURANCE (Before Medicare at 65)
# -----------------------------------------------------------------------------
# Marketplace insurance costs for early retirees (before Medicare eligibility).

ACA_ENABLED = True  # Enable ACA health insurance modeling

# Base unsubsidized premium (family coverage, mid-tier Silver plan).
# RAISED 2026-09-21 from $1,500/mo ($18k/yr), which was well below market: an
# unsubsidized Silver plan for a family of four runs roughly $25k-$30k/yr in
# 2026 (CA on the higher end). $2,000/mo ($24k/yr) is the conservative end of
# that range and is deliberately consistent with
# HEALTHCARE_COSTS_BY_AGE['early_retirement']. This is the CEILING the subsidy
# calculation caps against, so it only bites once MAGI clears the 400%-FPL
# cliff -- which a household running large Roth conversions does immediately.
# Raise toward $2,500/mo for a less optimistic plan.
ACA_BASE_MONTHLY_PREMIUM = 2_000
ACA_BASE_ANNUAL_PREMIUM = ACA_BASE_MONTHLY_PREMIUM * 12

# Federal Poverty Level (FPL) for a family of 4, legacy flat-band path only:
# the 2025 HHS guideline ($15,650 + 3 x $5,500), which sets 2026 marketplace
# credits (the age-rated path sizes it by household with aca_fpl).
FPL_FAMILY_OF_4 = 32_150

# ACA subsidy cliff: no premium tax credit ABOVE 400% FPL (IRS: household
# income "at least 100 percent but not more than 400 percent" of FPL), so at
# exactly 400% the credit still applies. The American
# Rescue Plan / Inflation Reduction Act enhanced credits (no cliff, lower
# percentages) expired December 31, 2025. Legislative watch (November 2026):
# the House passed a 3-year extension in January 2026; the Senate has not, so
# current law (expired) is modeled. Recheck before relying on 2027 figures.
ACA_SUBSIDY_CLIFF_PCT = 4.0
ACA_SUBSIDY_CLIFF = FPL_FAMILY_OF_4 * ACA_SUBSIDY_CLIFF_PCT

# Below 100% FPL the premium tax credit generally does not apply either:
# Medicaid covers the household in expansion states (no marketplace premium,
# little or no out-of-pocket), while a non-expansion coverage-gap household
# faces the full benchmark price. Medicaid/CHIP and cost-sharing reductions
# are not modeled by state, so this is an explicit assumption, not law:
#   "subsidized" (default, historical): the 2.10% applicable-percentage band
#       runs down to zero MAGI -- read it as "Medicaid-like coverage at a
#       small income share", plus the modeled out-of-pocket.
#   "full_price": no credit below 100% FPL (the coverage-gap reading).
ACA_BELOW_100_FPL_POLICY = "subsidized"

# 2026 applicable percentage table (Rev. Proc. 2025-25 section 3.01): the share
# of MAGI a household is expected to pay toward the benchmark Silver plan. Each
# row is (FPL ratio low, FPL ratio high, initial %, final %); the percentage
# rises linearly from initial to final across the band. Note the step at 133%:
# 2.10% just below it, 3.14% at it. Above 400% FPL there is no credit (cliff).
# Below 100% FPL there is generally no credit either (Medicaid territory);
# ACA_BELOW_100_FPL_POLICY states the convention used there.
ACA_APPLICABLE_PCT_BANDS = (
    (0.00, 1.33, 0.0210, 0.0210),
    (1.33, 1.50, 0.0314, 0.0419),
    (1.50, 2.00, 0.0419, 0.0660),
    (2.00, 2.50, 0.0660, 0.0844),
    (2.50, 3.00, 0.0844, 0.0996),
    (3.00, 4.00, 0.0996, 0.0996),
)


def aca_applicable_pct(fpl_ratio: float, bands=None) -> float:
    """Applicable percentage at ``fpl_ratio`` (1.5 = 150% FPL), linear inside
    each band of ACA_APPLICABLE_PCT_BANDS (the 2026 table; a plan with an area
    set holds the 2027 table there). Callers apply the 400% cliff; at or above
    it this returns the last band's final percentage. ``bands`` reads another
    table (a saved plan's)."""
    bands = ACA_APPLICABLE_PCT_BANDS if bands is None else bands
    for lo, hi, initial, final in bands:
        if fpl_ratio < hi:
            if fpl_ratio <= lo:
                return initial
            return initial + (fpl_ratio - lo) / (hi - lo) * (final - initial)
    return bands[-1][3]


# Medicare (age 65+), for a couple at the standard (no-IRMAA) tier: two Part B
# premiums plus two Part D + Medigap estimates, $805.80 a month in 2026 (it was
# a flat $400, below even two Part B premiums). Reference figure only: the
# engine prices Medicare per person with calculate_medicare_irmaa.
MEDICARE_MONTHLY_PREMIUM = 2 * (MEDICARE_PART_B_STANDARD_MONTHLY
                                + MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON)
MEDICARE_ANNUAL_PREMIUM = MEDICARE_MONTHLY_PREMIUM * 12


# =============================================================================
# HEALTHCARE COST MODEL BY AGE
# =============================================================================
# Age-based healthcare cost model for more realistic modeling.
# All values in today's dollars for a couple (HEALTHCARE_BAND_ADULTS people);
# the engine charges each covered adult their share by their OWN age
# (healthcare_cost_per_adult), so one person pays half a band.

HEALTHCARE_COSTS_BY_AGE = {
    'pre_retirement': 6_000,      # Employer-subsidized (pre-retirement)
    'early_retirement': 24_000,   # ACA marketplace (retired, pre-65) - big jump
    'medicare_base': 8_000,       # Medicare base (ages 65-74)
    'medicare_mid': 12_000,       # Medicare (ages 75-84)
    'medicare_late': 18_000,      # Medicare + more care (ages 85+)
}
HEALTHCARE_BAND_ADULTS = 2

# WIRED 2026-09-21 (was a DEAD INPUT for the whole life of the project).
#
# Nothing in the engine ever called calculate_healthcare_cost(), so the UI's
# healthcare editor changed the displayed assumptions and nothing else. It
# escaped the inert-control audit because the attribute DOES exist on cfg; it
# was simply never read.
#
# The two bands mean DIFFERENT things, so they are wired differently:
#
#   * 'early_retirement' describes a FULL-PRICE ACA premium -- the same quantity
#     as the unsubsidized ceiling. It therefore drives that ceiling
#     (calculate_aca_premium caps against it) rather than acting as a floor.
#     Flooring here would be wrong: it would force the full $24k onto a
#     low-income early retiree whose subsidy correctly puts them at ~$1.6k.
#
#   * 'medicare_*' describe premium PLUS care ("Medicare + more care" at 85+),
#     i.e. out-of-pocket on top of premiums -- deductibles, copays, dental,
#     vision, drugs, rising utilisation. Out-of-pocket is charged nowhere else
#     in the engine, so for 65+ the band acts as an ALL-IN FLOOR. Taking the max
#     (not the sum) keeps it from double-counting the premium portion, and the
#     richer MAGI-driven model still wins where IRMAA pushes premiums above the
#     band.
#
# Set MODEL_HEALTHCARE_COST_FLOOR False to reproduce the pre-fix behaviour.
#
# NOTE: the 'pre_retirement' band is deliberately NOT charged. Working-year
# healthcare is employer-payroll-deducted and is already reflected inside
# YOUR_COMPENSATION_BY_AGE[...]['after_tax']; charging it again would
# double-count. Only retirement years are affected.
MODEL_HEALTHCARE_COST_FLOOR = True


def full_price_aca_annual() -> float:
    """Unsubsidized ACA premium ceiling (today's dollars, whole household).

    Prefers HEALTHCARE_COSTS_BY_AGE['early_retirement'] so the UI's healthcare
    editor actually reaches the engine; falls back to ACA_BASE_ANNUAL_PREMIUM.
    Legacy flat-band path only: with MODEL_ACA_AGE_RATED on, the engine prices
    the marketplace per member by age instead (calculate_aca_premium_age_rated).
    """
    band = (HEALTHCARE_COSTS_BY_AGE or {}).get('early_retirement')
    try:
        band = float(band)
    except (TypeError, ValueError):
        band = 0.0
    return band if band > 0 else float(ACA_BASE_ANNUAL_PREMIUM)

def calculate_healthcare_cost(your_age: int, is_retired: bool, inflation_factor: float = 1.0) -> float:
    """
    Calculate healthcare costs based on age and retirement status.

    Healthcare costs rise significantly in early retirement (ACA) and again in
    late life as medical needs increase with age.

    Args:
        your_age: Current age
        is_retired: Whether person is retired
        inflation_factor: Inflation adjustment factor

    Returns:
        Annual healthcare cost in inflated dollars
    """
    if not is_retired:
        # Pre-retirement: employer-subsidized
        base_cost = HEALTHCARE_COSTS_BY_AGE['pre_retirement']
    elif your_age < 65:
        # Early retirement: ACA marketplace, no subsidies if high income
        base_cost = HEALTHCARE_COSTS_BY_AGE['early_retirement']
    elif your_age < 75:
        # Medicare ages 65-74: base Medicare + supplemental
        base_cost = HEALTHCARE_COSTS_BY_AGE['medicare_base']
    elif your_age < 85:
        # Ages 75-84: higher healthcare utilization
        base_cost = HEALTHCARE_COSTS_BY_AGE['medicare_mid']
    else:
        # Ages 85+: significant medical needs
        base_cost = HEALTHCARE_COSTS_BY_AGE['medicare_late']

    return base_cost * inflation_factor


def healthcare_cost_per_adult(age: int, inflation_factor: float = 1.0) -> float:
    """One retired adult's share of the couple band for their own ``age``."""
    return calculate_healthcare_cost(age, True, inflation_factor) / HEALTHCARE_BAND_ADULTS


def _getter(source=None):
    """``get(key, default)`` over this module's globals, reading ``source`` (a mapping)
    first when one is given, so a plan can be priced after its overrides are gone."""
    if source is None:
        return globals().get

    def get(key, default=None):
        value = source.get(key)
        return globals().get(key, default) if value is None else value
    return get


def pre_medicare_health_quote(modified_agi: float, adult_ages, kid_ages=(),
                              inflation_factor: float = 1.0, price_scale: float = 1.0,
                              source=None, years: int = 0,
                              two_returns: bool = False) -> float:
    """Marketplace cost of the pre-Medicare members in one retirement year: the
    marketplace branch of AccountPortfolio.quote_health_insurance_cost (premium
    after subsidy, plus out-of-pocket when MODEL_ACA_AGE_RATED), side-effect free.
    Same formulas as the engine (aca_marketplace_premium, aca_oop_annual).

    ``price_scale`` multiplies the marketplace prices (ACA_BENCHMARK_MONTHLY_AT_40,
    ACA_CHILD_MONTHLY, the area's prices, the 'early_retirement' band), as a place's
    health price level does in the Freedom milestones check; the subsidy cap does
    not scale. ``years`` is how far the year is from today (premium growth when an
    area is set). ``source`` is an optional mapping read before this module's
    globals, so a caller can price a plan after its overrides are gone. A working
    partner's employer plan (no marketplace premium) is the caller's to apply.
    ``two_returns`` (an unmarried couple, age-rated model only) prices two tax
    households like the engine -- children on the primary's return -- splitting
    the proxy MAGI evenly, the explicit assumption for a caller that only knows
    the total (pricing them as one household overstates the share: one FPL
    household of two instead of two of one). The legacy flat band stays one
    combined household, as in the engine.
    """
    get = _getter(source)
    if not get("ACA_ENABLED", True):
        return 0.0
    adult_ages = list(adult_ages)
    kids = list(kid_ages or ())
    medicare_age = get("MEDICARE_AGE", 65)
    pre = [a for a in adult_ages if a < medicare_age]
    magi = float(modified_agi)
    if get("MODEL_ACA_AGE_RATED", False):
        members = pre + kids
        if not members:
            return 0.0
        household = len(adult_ages) + len(kids)
        if two_returns and len(adult_ages) >= 2:
            # Two tax households; a Medicare adult stays in their own
            # household's FPL size but is not a marketplace member.
            premium = 0.0
            for i, age in enumerate(adult_ages[:2]):
                hh_kids = kids if i == 0 else []
                hh_pre = [age] if age < medicare_age else []
                if hh_pre or hh_kids:
                    premium += aca_marketplace_premium(
                        magi / 2.0, hh_pre, hh_kids, 1 + len(hh_kids),
                        inflation_factor, years, price_scale, get)
        else:
            premium = aca_marketplace_premium(magi, pre, kids, household, inflation_factor,
                                              years, price_scale, get)
        oop = aca_oop_annual(len(members), len(members) / household, inflation_factor,
                             members, get)
        return premium + oop
    if not pre:
        return 0.0
    # Legacy flat band (calculate_aca_premium): family-of-4 FPL, band ceiling.
    band = (get("HEALTHCARE_COSTS_BY_AGE", None) or {}).get('early_retirement')
    try:
        band = float(band)
    except (TypeError, ValueError):
        band = 0.0
    full = (band if band > 0 else float(get("ACA_BASE_ANNUAL_PREMIUM"))) * price_scale
    fpl_pct = magi / FPL_FAMILY_OF_4
    if fpl_pct > ACA_SUBSIDY_CLIFF_PCT or (
            fpl_pct < 1.0 and str(get("ACA_BELOW_100_FPL_POLICY", "subsidized"))
            == "full_price"):
        household_aca = full
    else:
        household_aca = min(max(0.0, magi) * aca_applicable_pct(fpl_pct), full)
    return household_aca * inflation_factor * len(pre) / len(adult_ages)

# =============================================================================
# LONG-TERM CARE (LTC) MODELING
# =============================================================================
# Long-term care is a major, commonly-underplanned retirement risk. Enabled by
# default with reasonable, conservative estimates; turn it off (or lower the
# probability) if you have LTC insurance or expect family care.
#
# Cost basis: LTC_ANNUAL_COST is in TODAY'S dollars; the engine inflates it by
# the healthcare-cost factor to the year care is actually incurred, so the
# modeled FUTURE cost reflects real (higher) future prices. $120k/yr ≈ the 2024
# national median for a private nursing-home room (Genworth Cost of Care ~$116k
# in 2023), nudged to current dollars; assisted living / in-home care run less,
# a dedicated memory-care facility more, so this is a reasonable middle-high.

LTC_ENABLED = True  # On by default (a major retirement risk worth planning for)
LTC_START_AGE = 83  # Care typically begins early-to-mid 80s (avg NH entry ~83)
# Per-YEAR probability of incurring care from the start age (drawn independently
# each year in the Monte Carlo). 20%/yr over ~83-95 ≈ 2-3 expected care-years,
# matching typical paid-LTC duration. (Prior 50%/yr was the high end.)
LTC_PROBABILITY = 0.20
LTC_DURATION_YEARS = 3  # Average duration of LTC need (reference; draw is per-year)
LTC_ANNUAL_COST = 120_000  # $/year in today's dollars (facility + care); inflated to future cost by the engine

def calculate_ltc_cost(your_age: int, inflation_factor: float, needs_ltc: bool) -> float:
    """
    Calculate annual long-term care cost if needed at this age.

    LTC becomes a consideration starting at age 85. This function calculates
    the annual cost based on:
    - Whether the person actually needs LTC (stochastic draw)
    - Their age (affects intensity of care needed)
    - Inflation adjustments

    Args:
        your_age: Current age
        inflation_factor: Inflation adjustment factor for healthcare
        needs_ltc: Whether the person needs LTC this year (pre-determined draw)

    Returns:
        Annual LTC cost in inflated dollars (0 if no LTC needed)
    """
    if not LTC_ENABLED or your_age < LTC_START_AGE or not needs_ltc:
        return 0.0

    # Adjust for age (higher care intensity at older ages)
    age_factor = 1.0
    if your_age >= 90:
        age_factor = 1.25  # 25% higher costs at 90+
    elif your_age >= 87:
        age_factor = 1.15  # 15% higher at 87-89

    return LTC_ANNUAL_COST * inflation_factor * age_factor


def calculate_aca_premium(modified_agi: float, family_size: int = 4) -> float:
    """
    Calculate ACA health insurance premium based on Modified AGI.

    Args:
        modified_agi: Modified Adjusted Gross Income for ACA purposes
        family_size: Number of people in household (default 4)

    Returns:
        Annual health insurance premium after subsidies
    """
    if not ACA_ENABLED:
        return 0

    # Calculate FPL percentage
    fpl = FPL_FAMILY_OF_4  # Simplified for family of 4
    fpl_pct = modified_agi / fpl

    # Above 400% FPL, no subsidy - pay full premium (at exactly 400% the
    # credit still applies). Below 100% follows ACA_BELOW_100_FPL_POLICY.
    if fpl_pct > ACA_SUBSIDY_CLIFF_PCT or (
            fpl_pct < 1.0
            and str(ACA_BELOW_100_FPL_POLICY) == "full_price"):
        return full_price_aca_annual()

    # Below 400% FPL, premium is capped at a percentage of income (the 2026
    # applicable percentage table).
    max_premium = max(0.0, modified_agi) * aca_applicable_pct(fpl_pct)

    # Return the lesser of subsidized premium or base premium
    return min(max_premium, full_price_aca_annual())


# -----------------------------------------------------------------------------
# AGE-RATED MARKETPLACE ("fair marketplace assumptions", Covered California,
# San Diego, plan year 2026)
# -----------------------------------------------------------------------------
# The legacy model above prices every pre-65 year at ONE flat household figure
# (HEALTHCARE_COSTS_BY_AGE['early_retirement'], $24k) against a fixed
# family-of-4 FPL, regardless of ages or who is actually in the household. Real
# marketplace premiums are rated per member by age (3:1 band, 64-year-old pays
# 3x a 21-year-old), subsidies are sized by household size, and marketplace
# members also carry out-of-pocket costs (deductibles/copays).
#
# MODEL_ACA_AGE_RATED = True (used by AccountPortfolio.quote_health_insurance_cost):
#   * Full price = sum over marketplace members of their own benchmark-silver
#     rate: adults ACA_BENCHMARK_MONTHLY_AT_40 x curve(age)/curve(40) x 12;
#     members under ACA_CHILD_RATE_UNDER_AGE at ACA_CHILD_MONTHLY x 12. Members
#     = pre-Medicare adults + children at home (children_at_home_ages).
#     An unmarried couple is TWO tax households (separate marketplace
#     applications): each return is priced on its own MAGI and FPL household
#     size, children on the primary's return. A married couple is one.
#     HEALTHCARE_COSTS_BY_AGE['early_retirement'] is NOT used as the ceiling in
#     this mode -- the age-rated figure replaces the flat band (the band, and
#     ACA_BASE_MONTHLY_PREMIUM, only drive the legacy path).
#   * Subsidy: FPL by household size (2025 HHS guideline, which sets 2026
#     credits); household = adults in the tax household + children at home.
#     Cliff above 400% FPL (enhanced credits expired end-2025). Premium =
#     min(MAGI x applicable %, full price), applicable % per the 2026 table.
#   * Out-of-pocket: ACA_OOP_PER_PERSON_ANNUAL per marketplace member, net of
#     the living base's SPEND_HEALTH_MONTHLY line for the marketplace share so
#     the same dollars are not charged twice.
# False -> the legacy flat-band path above, byte-identical to before.
MODEL_ACA_AGE_RATED = True

# Benchmark (second-lowest-cost Silver) premiums before subsidy, today's $/mo.
# The app's Assumptions panel sets both. 625 is the 2026 US average for a
# 40-year-old (KFF analysis of CMS plan data -- a secondary source; CMS
# publishes no national figure). It was 650, the San Diego figure. Prices vary
# a lot by region, so look yours up by ZIP code at healthcare.gov.
ACA_BENCHMARK_MONTHLY_AT_40 = 625   # one 40-year-old; other ages via ACA_AGE_CURVE
ACA_CHILD_MONTHLY = 390             # per child under ACA_CHILD_RATE_UNDER_AGE
ACA_CHILD_RATE_UNDER_AGE = 21       # federal curve rates members under 21 at the child rate
ACA_OOP_PER_PERSON_ANNUAL = 1_500   # deductibles/copays per marketplace member, today's $

# 2025 HHS poverty guideline (48 states + DC); used for 2026 coverage.
ACA_FPL_FIRST_PERSON = 15_650
ACA_FPL_PER_ADDITIONAL_PERSON = 5_500

# Federal default ACA age-rating curve (CMS). Ages below 21 never reach this
# table (child rate); 64+ is capped at 3.000.
ACA_AGE_CURVE = {
    21: 1.000, 22: 1.000, 23: 1.000, 24: 1.000, 25: 1.004, 26: 1.024,
    27: 1.048, 28: 1.087, 29: 1.119, 30: 1.135, 31: 1.159, 32: 1.183,
    33: 1.198, 34: 1.214, 35: 1.222, 36: 1.230, 37: 1.238, 38: 1.246,
    39: 1.262, 40: 1.278, 41: 1.302, 42: 1.325, 43: 1.357, 44: 1.397,
    45: 1.444, 46: 1.500, 47: 1.563, 48: 1.635, 49: 1.706, 50: 1.786,
    51: 1.865, 52: 1.952, 53: 2.040, 54: 2.135, 55: 2.230, 56: 2.333,
    57: 2.437, 58: 2.548, 59: 2.603, 60: 2.714, 61: 2.810, 62: 2.873,
    63: 2.952, 64: 3.000,
}

# -----------------------------------------------------------------------------
# HEALTHCARE BY AREA (plan year 2027)
# -----------------------------------------------------------------------------
# With the side panel's area set, config_builder fills the ACA_AREA_* values from
# retirement_sim/healthcare_data.py (resolved to plain values, so the engine, and
# the browser's copy of it, never read a data file). None / default = the flat
# two-input model above.
#
#   ACA_AREA_SILVER_MONTHLY  benchmark Silver price a month at each age 0-64 (children's
#                            rates below 21, adults' from 21); replaces the two price
#                            inputs above and the 3:1 curve
#   ACA_AREA_TIERS           New York / Vermont: {"single", "spk", "fam"}, one community
#                            rate times a family-tier multiple, in place of the table
#   ACA_AREA_PLAN_RATIO      the plan bought / Silver: 1.0, or the bronze-to-silver ratio.
#                            The credit always follows Silver
#   ACA_AREA_OOP_ANNUAL      out-of-pocket a year by age (bronze x1.30 already in it)
#   ACA_APPLICABLE_PCT_BANDS, ACA_FPL_*  the 2027 credit table and 2026 poverty guidelines
#                            (set with an area)
#
# ACA_PREMIUM_GROWTH_NOMINAL (all plans, area or not): marketplace premiums before 65 grow
# 6.0% a year nominal (the owner's validated assumptions file, pre65_premiums base case).
# That is 3.25% above inflation in this all-real frame, against healthcare's 1.75%. The FULL
# price grows before the credit; the credit's income share does not. Medicare, long-term care
# and out-of-pocket costs keep INFLATION_RATES['healthcare']. None: premiums grow with healthcare.
ACA_AREA_KEY = None
ACA_AREA_SILVER_MONTHLY = None
ACA_AREA_TIERS = None
ACA_AREA_PLAN_RATIO = 1.0
ACA_AREA_OOP_ANNUAL = None
ACA_PREMIUM_GROWTH_NOMINAL = 0.06

# The general CPI that INFLATION_REAL_EXCESS was measured against: a premium's real
# growth is its nominal rate less this, fixed, however the inflation slider moves.
_GENERAL_INFLATION_AT_IMPORT = INFLATION_RATES['general']


def aca_member_full_price_annual(age: int, get=None) -> float:
    """Unsubsidized benchmark-silver premium for ONE member (today's $/yr), from the
    two price inputs and the federal age curve. (With an area set the engine prices
    households through aca_household_prices_annual instead.)"""
    get = get or globals().get
    if age < ACA_CHILD_RATE_UNDER_AGE:
        return float(get("ACA_CHILD_MONTHLY")) * 12.0
    factor = ACA_AGE_CURVE[min(int(age), 64)]
    return float(get("ACA_BENCHMARK_MONTHLY_AT_40")) * factor / ACA_AGE_CURVE[40] * 12.0


def aca_fpl(household_size: int, get=None) -> float:
    """Federal poverty level for a household of ``household_size`` people."""
    get = get or globals().get
    n = max(1, int(household_size))
    return float(get("ACA_FPL_FIRST_PERSON") + get("ACA_FPL_PER_ADDITIONAL_PERSON") * (n - 1))


def aca_area_active(get=None) -> bool:
    """True when the plan prices the marketplace by area."""
    get = get or globals().get
    return bool(get("ACA_AREA_SILVER_MONTHLY") or get("ACA_AREA_TIERS"))


def aca_premium_extra(years: float, get=None) -> float:
    """How much faster pre-Medicare premiums grow than the healthcare factor, after
    ``years``: 1.0 when ACA_PREMIUM_GROWTH_NOMINAL is None. The engine is all-real, so a
    premium's growth is its nominal rate less CPI (6.0% - 2.75% = 3.25% a year, against
    healthcare's 1.75%), applied on top of the healthcare factor. Worked out from the
    year, so it draws no random numbers and the healthcare factor's noise is shared."""
    get = get or globals().get
    growth = get("ACA_PREMIUM_GROWTH_NOMINAL")
    if growth is None or years <= 0:
        return 1.0
    premium = float(growth) - _GENERAL_INFLATION_AT_IMPORT
    healthcare = float((get("INFLATION_REAL_EXCESS") or {}).get("healthcare", 0.0))
    return ((1.0 + premium) / (1.0 + healthcare)) ** years


def aca_household_prices_annual(adult_ages, kid_ages=(), get=None):
    """(benchmark Silver, plan bought) a year for the marketplace household, before any
    credit, in today's prices. ``adult_ages`` are the pre-Medicare adults, ``kid_ages``
    the children on the plan. They differ only for a bronze plan, whose price is the
    Silver price times ACA_AREA_PLAN_RATIO; the credit follows the benchmark.

    By area: adults at their own age's price, the three oldest children under 21 at
    their child prices (45 CFR 147.102(c)), children 21 and over at adult prices. New
    York and Vermont price the household as a tier of one community rate. Without an
    area: the two price inputs and the 3:1 curve, with the same three-oldest-under-21
    cap (it is a rating rule, not an area feature; out-of-pocket still counts every
    member)."""
    get = get or globals().get
    adults = list(adult_ages)
    kids = list(kid_ages or ())
    table = get("ACA_AREA_SILVER_MONTHLY")
    tiers = get("ACA_AREA_TIERS")
    if table or tiers:
        if tiers:
            n = len(adults)
            any_kids = any(k < 26 for k in kids)
            multiple = ((tiers["fam"] if any_kids else 2.0) if n >= 2
                        else (tiers["spk"] if any_kids else 1.0) if n == 1
                        else (tiers["spk"] if any_kids else 0.0))
            bench = 12.0 * float(tiers["single"]) * multiple
        else:
            under21 = sorted((k for k in kids if k < 21), reverse=True)[:3]
            ages = adults + under21 + [k for k in kids if k >= 21]
            bench = 12.0 * sum(table[min(max(int(a), 0), 64)] for a in ages)
        return bench, bench * float(get("ACA_AREA_PLAN_RATIO") or 1.0)
    under21 = sorted((k for k in kids if k < 21), reverse=True)[:3]
    bench = sum(aca_member_full_price_annual(a, get)
                for a in adults + under21 + [k for k in kids if k >= 21])
    return bench, bench


def _aca_net_premium(magi: float, bench: float, plan: float, household_size: int, get) -> float:
    """What the household pays a year for ``plan`` after the credit. The credit is the
    benchmark less ``MAGI x applicable %`` (so a household that buys the benchmark pays
    that share of income, never more than the price), capped at the plan's price. None
    above ACA_SUBSIDY_CLIFF_PCT of FPL (at exactly the cliff the credit remains, per
    the IRS "not more than 400 percent" rule), and none below 100% FPL under the
    "full_price" ACA_BELOW_100_FPL_POLICY."""
    ratio = magi / aca_fpl(household_size, get)
    if ratio > get("ACA_SUBSIDY_CLIFF_PCT", ACA_SUBSIDY_CLIFF_PCT):
        return plan
    if ratio < 1.0 and str(get("ACA_BELOW_100_FPL_POLICY", "subsidized")) == "full_price":
        return plan
    share = max(0.0, magi) * aca_applicable_pct(ratio, get("ACA_APPLICABLE_PCT_BANDS"))
    if plan == bench:
        return min(share, plan)
    return max(0.0, plan - max(0.0, bench - share))


def aca_marketplace_premium(modified_agi: float, adult_ages, kid_ages, household_size: int,
                            factor: float = 1.0, years: float = 0, price_scale: float = 1.0,
                            get=None) -> float:
    """Annual marketplace premium after the credit, in the caller's healthcare-factor dollars.
    The ONE price formula: the engine (AccountPortfolio.quote_marketplace_cost) and the
    Freedom-milestones quote (pre_medicare_health_quote) both call it.

    ``adult_ages`` are the pre-Medicare adults and ``kid_ages`` the children on the plan;
    ``household_size`` is the tax household that sets the FPL (a Medicare spouse stays in it).
    ``factor`` is the healthcare factor and ``years`` how far the year is from today.

    Prices grow by ``factor`` x aca_premium_extra(years) BEFORE the credit, while the income share
    does not: the credit rises as prices rise, which is how the law works. (Before area pricing,
    the net premium was multiplied by ``factor`` instead.)"""
    get = get or globals().get
    bench, plan = aca_household_prices_annual(adult_ages, kid_ages, get)
    growth = factor * aca_premium_extra(years, get) * price_scale
    return _aca_net_premium(modified_agi, bench * growth, plan * growth, household_size, get)


def aca_marketplace_cliff(modified_agi: float, adult_ages, kid_ages, household_size: int,
                          factor: float = 1.0, years: float = 0, price_scale: float = 1.0,
                          get=None):
    """(over the cliff?, credit lost). ``over`` is True when MAGI is above
    ACA_SUBSIDY_CLIFF_PCT of FPL, where the credit stops dead (at exactly the
    cliff it remains). ``lost`` is the credit the
    household would get at the edge of the cliff (benchmark less 400% of FPL x the top
    applicable %, at most the price of the plan bought), in the same dollars as the premium:
    what crossing costs that year."""
    get = get or globals().get
    cliff = get("ACA_SUBSIDY_CLIFF_PCT", ACA_SUBSIDY_CLIFF_PCT)
    fpl = aca_fpl(household_size, get)
    if modified_agi / fpl <= cliff:
        return False, 0.0
    bench, plan = aca_household_prices_annual(adult_ages, kid_ages, get)
    growth = factor * aca_premium_extra(years, get) * price_scale
    edge_share = cliff * fpl * aca_applicable_pct(cliff, get("ACA_APPLICABLE_PCT_BANDS"))
    credit = max(0.0, bench * growth - edge_share)
    return True, min(credit, plan * growth)       # a credit never exceeds the plan bought


def calculate_aca_premium_age_rated(modified_agi: float, member_ages,
                                    household_size: int) -> float:
    """Annual marketplace premium after subsidy for the given members (today's $).

    ``member_ages`` are the people actually ON the marketplace (pre-Medicare
    adults + children at home); ``household_size`` is the tax household that
    sets the FPL. Above ACA_SUBSIDY_CLIFF_PCT (400%) FPL there is no credit and
    the full age-rated price is due; at or below it the household pays
    min(MAGI x applicable %, full price). Members under ACA_CHILD_RATE_UNDER_AGE
    are children. (The engine calls aca_marketplace_premium, which is told who
    the children are.)
    """
    if not ACA_ENABLED or not member_ages:
        return 0.0
    members = list(member_ages)
    adults = [a for a in members if a >= ACA_CHILD_RATE_UNDER_AGE]
    kids = [a for a in members if a < ACA_CHILD_RATE_UNDER_AGE]
    return aca_marketplace_premium(modified_agi, adults, kids, household_size)


def aca_oop_annual(n_members: int, marketplace_share: float,
                   healthcare_factor: float = 1.0, member_ages=None, get=None) -> float:
    """Marketplace out-of-pocket NOT already in the living base.

    ACA_OOP_PER_PERSON_ANNUAL x members (grown by the healthcare factor, like
    premiums), or with an area set the sum of its by-age table over ``member_ages``,
    minus the marketplace share of the living base's real-flat
    SPEND_HEALTH_MONTHLY x 12 line, floored at 0 -- so health dollars the base
    already funds are not charged twice.
    """
    get = get or globals().get
    table = get("ACA_AREA_OOP_ANNUAL")
    if table and member_ages is not None:
        gross = sum(table[min(max(int(a), 0), 64)] for a in member_ages) * healthcare_factor
    else:
        gross = float(get("ACA_OOP_PER_PERSON_ANNUAL")) * n_members * healthcare_factor
    in_base = float(get("SPEND_HEALTH_MONTHLY") or 0) * 12.0 * marketplace_share
    return max(0.0, gross - in_base)

# -----------------------------------------------------------------------------
# ASSET ALLOCATION GLIDE PATH
# -----------------------------------------------------------------------------
# Instead of a fixed stock/bond split, gradually shift to a more conservative
# allocation as retirement progresses.

GLIDE_PATH_ENABLED = True

# Starting allocation at retirement (must match accumulation-phase
# STOCK_ALLOCATION/BOND_ALLOCATION so the glide path de-risks
# monotonically instead of stepping equity up at the retirement transition)
GLIDE_PATH_START_STOCK_PCT = 0.80  # 80% stocks at retirement
GLIDE_PATH_START_BOND_PCT = 0.20   # 20% bonds at retirement

# Target allocation by age 75
GLIDE_PATH_END_AGE = 75
GLIDE_PATH_END_STOCK_PCT = 0.60    # 60% stocks by age 75
GLIDE_PATH_END_BOND_PCT = 0.40     # 40% bonds by age 75

# Hold steady after target age
GLIDE_PATH_HOLD_AFTER = True

# Shape of the glide path.
#   "down": ease into bonds. Hold STOCK_ALLOCATION while working, jump to
#           GLIDE_PATH_START at retirement, slide to GLIDE_PATH_END by
#           GLIDE_PATH_END_AGE.
#   "tent": bond tent (rising equity glide path). Move from STOCK_ALLOCATION to
#           GLIDE_PATH_START over the GLIDE_PATH_TENT_RAMP_YEARS before
#           retirement, then climb back to GLIDE_PATH_END over the first
#           GLIDE_PATH_TENT_RISE_YEARS of retirement. Bonds are highest when a
#           crash would hurt most (the years around retirement), and stocks
#           grow the money left over later (Kitces & Pfau, 2014).
GLIDE_PATH_SHAPE = "down"
GLIDE_PATH_TENT_RAMP_YEARS = 5
GLIDE_PATH_TENT_RISE_YEARS = 10

def calculate_asset_allocation(age: int, retirement_age: int) -> tuple:
    """
    Calculate stock/bond allocation based on age and glide path.

    Args:
        age: Current age
        retirement_age: Age when retirement started

    Returns:
        (stock_allocation, bond_allocation) as tuple of floats
    """
    if not GLIDE_PATH_ENABLED:
        return (STOCK_ALLOCATION, BOND_ALLOCATION)

    if GLIDE_PATH_SHAPE == "tent":
        ramp = max(0, int(GLIDE_PATH_TENT_RAMP_YEARS))
        rise = max(0, int(GLIDE_PATH_TENT_RISE_YEARS))
        if age < retirement_age:
            # Ramp from the working mix to the retirement mix.
            years_left = retirement_age - age
            if ramp <= 0 or years_left >= ramp:
                stock = STOCK_ALLOCATION
            else:
                stock = GLIDE_PATH_START_STOCK_PCT + (STOCK_ALLOCATION - GLIDE_PATH_START_STOCK_PCT) * years_left / ramp
        else:
            # Climb from the retirement mix to the end mix, then hold.
            progress = 1.0 if rise <= 0 else min(1.0, (age - retirement_age) / rise)
            stock = GLIDE_PATH_START_STOCK_PCT + progress * (GLIDE_PATH_END_STOCK_PCT - GLIDE_PATH_START_STOCK_PCT)
        stock = max(0.0, min(1.0, stock))
        return (stock, 1.0 - stock)

    # Before retirement, use the starting allocation
    if age < retirement_age:
        return (STOCK_ALLOCATION, BOND_ALLOCATION)

    # After target age, use end allocation
    if age >= GLIDE_PATH_END_AGE:
        return (GLIDE_PATH_END_STOCK_PCT, GLIDE_PATH_END_BOND_PCT)

    # Linear interpolation between retirement age and target age
    years_in_retirement = age - retirement_age
    years_to_target = GLIDE_PATH_END_AGE - retirement_age

    if years_to_target <= 0:
        return (GLIDE_PATH_END_STOCK_PCT, GLIDE_PATH_END_BOND_PCT)

    progress = min(1.0, years_in_retirement / years_to_target)

    stock_pct = GLIDE_PATH_START_STOCK_PCT - progress * (GLIDE_PATH_START_STOCK_PCT - GLIDE_PATH_END_STOCK_PCT)
    bond_pct = GLIDE_PATH_START_BOND_PCT + progress * (GLIDE_PATH_END_BOND_PCT - GLIDE_PATH_START_BOND_PCT)

    return (stock_pct, bond_pct)

# -----------------------------------------------------------------------------
# SEQUENCE OF RETURNS RISK ANALYSIS
# -----------------------------------------------------------------------------
# Historical market return sequences for stress testing.

# Historical annual S&P 500 returns (nominal, including dividends).
# Source: various historical data compilations.
HISTORICAL_RETURNS = {
    2000: -0.091,  # Dot-com crash begins
    2001: -0.119,  # Recession
    2002: -0.221,  # Bear market bottom
    2003: 0.287,   # Recovery begins
    2004: 0.109,
    2005: 0.049,
    2006: 0.158,
    2007: 0.055,   # Pre-financial crisis
    2008: -0.370,  # Financial crisis
    2009: 0.265,   # Recovery
    2010: 0.151,
    2011: 0.021,
    2012: 0.160,
    2013: 0.324,
    2014: 0.137,
    2015: 0.014,
    2016: 0.120,
    2017: 0.218,
    2018: -0.044,
    2019: 0.314,
    2020: 0.184,   # COVID crash and recovery
    2021: 0.287,
    2022: -0.182,  # Bear market
    2023: 0.262,
    2024: 0.249,
    2025: 0.177,
}

# Pre-defined stress test sequences.
SEQUENCE_TESTS = {
    'dot_com_crisis': {
        'name': 'Dot-Com + Financial Crisis (2000-2010)',
        'years': list(range(2000, 2011)),
        'description': 'Two major bear markets back-to-back'
    },
    'financial_crisis': {
        'name': 'Financial Crisis (2007-2012)',
        'years': list(range(2007, 2013)),
        'description': 'Worst 5-year period in recent history'
    },
    'lost_decade': {
        'name': 'Lost Decade (2000-2009)',
        'years': list(range(2000, 2010)),
        'description': 'Decade with near-zero returns'
    },
    'covid_recovery': {
        'name': 'COVID Crash & Recovery (2018-2023)',
        'years': list(range(2018, 2024)),
        'description': 'Recent market volatility'
    },
}

def get_historical_returns_for_sequence(sequence_name: str) -> list:
    """
    Get the actual historical returns for a named sequence.

    Args:
        sequence_name: Name of the sequence test

    Returns:
        List of annual returns for the sequence
    """
    if sequence_name not in SEQUENCE_TESTS:
        # No silent empty list: the caller treated [] as "no sequence" and
        # ran a plain parametric Monte Carlo instead of the stress test.
        raise ValueError(
            f"unknown historical sequence {sequence_name!r}; "
            f"expected one of {sorted(SEQUENCE_TESTS)}")

    years = SEQUENCE_TESTS[sequence_name]['years']
    returns = [HISTORICAL_RETURNS.get(year, 0.07) for year in years]
    return returns

# =============================================================================
# LIFECYCLE BIG PURCHASES
# =============================================================================
# Optional big-ticket lifecycle events: a car purchase (one-time and/or
# recurring replacement), a full house move, and extra "go-go years" vacation
# spending in early retirement. ALL DISABLED BY DEFAULT so the baseline
# simulation is unaffected. Stage 2 wires these into the engine; for now
# these are pure config + pure helper functions with no side effects on the
# simulation.

# --- Car purchase(s), paid cash from the portfolio -------------------------
# One-time car purchase at a specific age.
CAR_ONETIME_ENABLED = False
CAR_ONETIME_AGE = 40
CAR_ONETIME_AMOUNT = 40_000

# Recurring car replacement every N years starting at a given age.
CAR_RECURRING_ENABLED = False
CAR_RECURRING_START_AGE = 40
CAR_RECURRING_EVERY_YEARS = 8
CAR_RECURRING_AMOUNT = 40_000

def calculate_car_purchase(age: int) -> float:
    """
    One-time $ cash outlay for car purchase(s) occurring in a given year.

    Combines (if enabled):
    - A single one-time purchase at CAR_ONETIME_AGE.
    - A recurring replacement every CAR_RECURRING_EVERY_YEARS years, starting
      at CAR_RECURRING_START_AGE.

    Args:
        age: Current age (accumulation or retirement).

    Returns:
        Total car-related cash outlay for this year (0 if none / disabled).
    """
    total = 0.0

    if CAR_ONETIME_ENABLED and age == CAR_ONETIME_AGE:
        total += CAR_ONETIME_AMOUNT

    if CAR_RECURRING_ENABLED and age >= CAR_RECURRING_START_AGE:
        years_since_start = age - CAR_RECURRING_START_AGE
        if CAR_RECURRING_EVERY_YEARS > 0 and years_since_start % CAR_RECURRING_EVERY_YEARS == 0:
            total += CAR_RECURRING_AMOUNT

    return total

# --- Consumer debts (credit cards, student / car / personal loans) ----------
# Each debt is plain data (it travels to the browser in the config snapshot):
#   {"name": "Visa", "kind": "credit_card", "balance": 6_500, "apr": 0.24,
#    "min_payment": 160}
# kind: credit_card / student_loan / car / personal / medical / other.
# Balances and payments are nominal (as on a statement); apr is a fraction.
# The mortgage is NOT a debt here (it lives in the housing inputs above).
# Every month the plan pays all the minimums plus DEBT_EXTRA_MONTHLY; the extra
# and any minimum freed by a paid-off debt go to the next debt in
# DEBT_STRATEGY order ("avalanche": highest APR first; "snowball": smallest
# balance first). Once every debt is gone the payments stop, so the money goes
# back to savings. The payments are spending: in working years they come out
# of what would otherwise be saved, in retirement they are withdrawn like any
# other spending (never cut by the spending guardrails). The math, and how the
# nominal payments become today's dollars, is in retirement_sim/debts.py.
# Empty list = no debts (the simulation is exactly as before).
DEBTS = []
DEBT_EXTRA_MONTHLY = 0
DEBT_STRATEGY = "avalanche"


def debt_payment_for_age(age: int) -> float:
    """What the debts cost in the plan year you are ``age``, in today's
    dollars (0 once they are paid off, and 0 with no debts)."""
    if not DEBTS:
        return 0.0
    year = int(age) - int(YOUR_AGE)
    if year < 0:
        return 0.0
    by_year = _debts.real_payments_by_year(DEBTS, DEBT_EXTRA_MONTHLY, DEBT_STRATEGY,
                                           EXPECTED_INFLATION)
    return by_year[year] if year < len(by_year) else 0.0

# Student loan interest deduction (working years): up to $2,500 a year of the
# interest paid on DEBTS of kind "student_loan" comes off income before tax
# ("above the line", no itemizing needed). It phases out by modified AGI over
# the ranges below (2026 values, Rev. Proc. 2025-32; indexed, so flat in today's
# dollars). The $2,500 cap has never been indexed, so it shrinks in today's
# dollars (real_frozen_threshold). The debts belong to the household: on an
# unmarried couple's two returns the deduction goes on yours. Retirement years
# get none (the engine's retirement tax has no above-the-line deductions).
# Set the cap to 0 to turn it off.
STUDENT_LOAN_INTEREST_DEDUCTION_MAX = 2_500
STUDENT_LOAN_INTEREST_PHASEOUT_BY_STATUS = {
    _FILING_MFJ: (175_000, 205_000),
    _FILING_SINGLE: (85_000, 100_000),
    _FILING_HOH: (85_000, 100_000),
}


def student_loan_interest_for_age(age: int) -> float:
    """Student-loan interest paid in the plan year you are ``age``, in today's
    dollars (0 with no student loans or once they are paid off)."""
    if not DEBTS:
        return 0.0
    year = int(age) - int(YOUR_AGE)
    if year < 0:
        return 0.0
    by_year = _debts.student_interest_by_year(DEBTS, DEBT_EXTRA_MONTHLY, DEBT_STRATEGY)
    if year >= len(by_year):
        return 0.0
    return by_year[year] / ((1.0 + EXPECTED_INFLATION) ** year)


def student_loan_interest_deduction(age: int, magi: float, status=None) -> float:
    """The deduction for the plan year you are ``age`` (today's dollars): the
    interest paid, capped at STUDENT_LOAN_INTEREST_DEDUCTION_MAX (worth less
    each year in today's dollars), reduced in a straight line over the return's
    MAGI range (``magi``: AGI before this deduction)."""
    return student_loan_deduction_amount(student_loan_interest_for_age(age), magi, status,
                                         int(age) - int(YOUR_AGE))


def student_loan_deduction_amount(interest: float, magi: float, status=None,
                                  years_from_start: float = 0.0) -> float:
    """The deduction for ``interest`` paid (today's dollars) at ``magi``: the
    rule of student_loan_interest_deduction, for callers that know the interest
    (the sidebar's Taxes panel)."""
    if interest <= 0 or STUDENT_LOAN_INTEREST_DEDUCTION_MAX <= 0:
        return 0.0
    cap = real_frozen_threshold(STUDENT_LOAN_INTEREST_DEDUCTION_MAX, years_from_start)
    amount = min(interest, cap)
    lo, hi = STUDENT_LOAN_INTEREST_PHASEOUT_BY_STATUS[normalize_filing_status(status)]
    if magi >= hi:
        return 0.0
    if magi > lo:
        amount *= (hi - magi) / (hi - lo)
    return max(0.0, amount)


# --- Housing timeline: buy, move, downsize ----------------------------------
# Today's home is described above: HOME_VALUE / MORTGAGE_* for an owner (rate:
# MORTGAGE_RATE_FOR_PAYOFF), SPEND_RENT_MONTHLY for a renter. HOME_EVENTS lists
# what changes later, each at an age of yours. Empty list = stay put. The
# household holds one home at a time.
#   {"age": 30, "action": "buy", "price": 450_000, "down_pct": 0.20,
#    "rate": 0.065, "years": 30, "costs": 10_000}
#       buy a home (sells the current one first if you own then);
#   {"age": 45, "action": "sell_buy", ...same fields as buy...,
#    "selling_cost_pct": 0.06}
#       sell the home you own and buy another (move, upgrade, downsize);
#   {"age": 72, "action": "sell_rent", "rent": 2_500, "costs": 5_000}
#       sell the home and rent from then on (rent is monthly, today's dollars).
# Optional on a purchase: "loan" (instead of down_pct), "carrying_pct" (that
# home's property tax + insurance a year as a fraction of its price, e.g. for a
# home in another state; left out = HOME_CARRYING_COST_PCT) and "monthly" (the
# all-in payment; derived from loan, rate, term and the carrying rate when
# left out). Missing costs / selling_cost_pct use HOUSE_MOVING_COSTS /
# HOME_SELLING_COST_PCT. Normalized by housing_events().
HOME_EVENTS = []

# What you paid for today's home (plus improvements), for tax on its sale, in
# the dollars you paid. None = its current value, i.e. no taxable gain (the
# prior assumption). The gain above the exclusion (home_sale_exclusion) is
# taxed as a long-term gain. A home bought through HOME_EVENTS has its price
# (in dollars of the purchase year) as basis. Home values stay flat in today's
# dollars, but the basis and the exclusion are fixed in nominal dollars (tax
# law indexes neither), so with inflation a later sale shows a nominal gain.
# The purchase loan is likewise set in dollars of its year: the event's price
# and loan are today's dollars x cpi_index at that age.
HOME_COST_BASIS = None
HOME_SALE_EXCLUSION_SINGLE = 250_000   # per owner (IRC 121)
HOME_SALE_EXCLUSION_MFJ = 500_000      # married filing jointly

# Legacy single house move (plans saved before HOME_EVENTS). Still honoured:
# housing_events() turns it into one more event, so old plans keep their results.
HOUSE_MOVE_ENABLED = False
HOUSE_MOVE_AGE = 45
NEW_HOME_VALUE = 1_000_000
NEW_MORTGAGE_BALANCE = 700_000
NEW_MORTGAGE_MONTHLY = 4_500
NEW_MORTGAGE_YEARS = 30
HOME_SELLING_COST_PCT = 0.06  # Realtor fees + closing costs on the sale
HOUSE_MOVING_COSTS = 10_000   # Movers, buy-side closing costs, etc.

# The CURRENT loan's fixed rate (the app's "Mortgage interest rate" input).
# The engine amortizes the balance you entered at this rate, so it drives how
# fast equity builds and what is left to repay when you sell. When paydown
# tracking is off it is also the rate used to rebuild the remaining principal
# from the payment (estimate_remaining_mortgage_principal). 6.5% is a
# reasonable multi-decade average for a 30-year fixed mortgage.
MORTGAGE_RATE_FOR_PAYOFF = 0.065

# Rate on the NEW loan taken out at HOUSE_MOVE_AGE (lifecycle house move);
# None = same as the current loan. The two rarely match, and the engine
# amortizes the new loan at this rate from the move on.
NEW_MORTGAGE_RATE = None


def new_mortgage_rate() -> float:
    """The new loan's rate (falls back to the current loan's)."""
    return MORTGAGE_RATE_FOR_PAYOFF if NEW_MORTGAGE_RATE is None else float(NEW_MORTGAGE_RATE)


HOME_BUY = "buy"
HOME_SELL_BUY = "sell_buy"
HOME_SELL_RENT = "sell_rent"
_HOME_ACTIONS = (HOME_BUY, HOME_SELL_BUY, HOME_SELL_RENT)


def _num(value, default: float) -> float:
    try:
        return default if value is None else float(value)
    except (TypeError, ValueError):
        return default


def level_payment(balance: float, annual_rate: float, years: int) -> float:
    """Level monthly principal + interest retiring ``balance`` over ``years``."""
    balance, years = max(0.0, _num(balance, 0.0)), int(_num(years, 0))
    if balance <= 0 or years <= 0:
        return 0.0
    r = max(0.0, _num(annual_rate, 0.0)) / 12.0
    n = years * 12
    return balance / n if r <= 0 else balance * r / (1.0 - (1.0 + r) ** -n)


def housing_events(source=None) -> list:
    """HOME_EVENTS plus the legacy single house move, normalized and sorted by age.

    Each event comes back with every field resolved: age, action, costs,
    selling_cost_pct, and either rent (sell_rent) or price / loan / rate /
    years / monthly (a purchase; monthly is the all-in payment). Malformed
    entries are skipped. ``source`` is an optional mapping read before this
    module's globals, so the UI can resolve a plan from its overrides without
    touching config.
    """
    if source is None:
        get = globals().get
    else:
        def get(key, default=None):
            value = source.get(key)
            return globals().get(key, default) if value is None else value
    raw = list(get("HOME_EVENTS", None) or [])
    if get("HOUSE_MOVE_ENABLED", False):
        owns = (_num(get("HOME_VALUE", 0), 0.0) > 0
                or _num(get("MORTGAGE_MONTHLY", 0), 0.0) > 0)
        rate = get("NEW_MORTGAGE_RATE", None)
        raw.append({
            "age": get("HOUSE_MOVE_AGE", 45),
            "action": HOME_SELL_BUY if owns else HOME_BUY,
            "price": get("NEW_HOME_VALUE", 0), "loan": get("NEW_MORTGAGE_BALANCE", 0),
            "rate": get("MORTGAGE_RATE_FOR_PAYOFF", 0.065) if rate is None else rate,
            "years": get("NEW_MORTGAGE_YEARS", 30),
            "monthly": get("NEW_MORTGAGE_MONTHLY", 0),
        })
    out = []
    for e in raw:
        if not isinstance(e, dict) or str(e.get("action")) not in _HOME_ACTIONS:
            continue
        try:
            age = int(e["age"])
        except (KeyError, TypeError, ValueError):
            continue
        ev = {
            "age": age, "action": str(e["action"]),
            "costs": max(0.0, _num(e.get("costs"), _num(get("HOUSE_MOVING_COSTS", 0), 0.0))),
            "selling_cost_pct": max(0.0, _num(e.get("selling_cost_pct"),
                                              _num(get("HOME_SELLING_COST_PCT", 0.06), 0.06))),
        }
        if ev["action"] == HOME_SELL_RENT:
            ev["rent"] = max(0.0, _num(e.get("rent"), 0.0))
        else:
            price = max(0.0, _num(e.get("price"), 0.0))
            rate = max(0.0, _num(e.get("rate"), _num(get("MORTGAGE_RATE_FOR_PAYOFF", 0.065), 0.065)))
            years = max(0, int(_num(e.get("years"), 30)))
            if e.get("loan") is None:
                down = min(max(_num(e.get("down_pct"), 0.20), 0.0), 1.0)
                loan = price * (1.0 - down)
            else:
                loan = max(0.0, _num(e.get("loan"), 0.0))
            carrying = e.get("carrying_pct")
            if carrying is not None:
                carrying = max(0.0, _num(carrying, 0.0))
                ev["carrying_pct"] = carrying
            monthly = e.get("monthly")
            if monthly is None:
                pct = (_num(get("HOME_CARRYING_COST_PCT", 0.0135), 0.0135)
                       if carrying is None else carrying)
                escrow = price * max(0.0, pct) / 12.0
                monthly = level_payment(loan, rate, years) + escrow
            ev.update(price=price, loan=loan, rate=rate, years=years,
                      monthly=max(0.0, _num(monthly, 0.0)))
        out.append(ev)
    out.sort(key=lambda ev: ev["age"])
    return out


def home_sale_exclusion() -> float:
    """Gain on selling your main home that escapes tax: $500k married filing
    jointly, $250k for one owner. Unmarried partners are taken to own the home
    together, so each excludes $250k of their half."""
    if not has_partner():
        return float(HOME_SALE_EXCLUSION_SINGLE)
    if normalize_filing_status() == _FILING_MFJ:
        return float(HOME_SALE_EXCLUSION_MFJ)
    return 2.0 * float(HOME_SALE_EXCLUSION_SINGLE)

# -----------------------------------------------------------------------------
# EXTRA MORTGAGE PRINCIPAL (early payoff)
# -----------------------------------------------------------------------------
# Additional principal paid each year on top of the scheduled payment, in
# today's dollars (paid as that amount x cpi_index(age) dollars of the year
# against the nominal loan). 0.0 (the default) is a no-op, so the baseline plan
# is byte-identical.
#
# For a sweep of this to mean anything, all four of these must hold, and the
# engine is wired so they do:
#   1. the extra payment COSTS real cash (it is added to the housing outflow);
#   2. it reduces the tracked principal faster (_amortize_mortgage_year);
#   3. when the loan is retired early the SCHEDULED PAYMENT STOPS -- that freed
#      cash flow is the entire benefit, and without it prepaying would look
#      strictly harmful (all cost, no upside);
#   4. home equity follows, since refresh_home_equity() derives it from the
#      principal.
# Point 3 is the subtle one: mortgage_expense_for_age() otherwise decides "is
# there still a loan?" from the CONFIG schedule (an age), which cannot know the
# balance hit zero early.
EXTRA_MORTGAGE_PAYMENT_ANNUAL = 0.0
# Window for the extra payment. None start -> begin immediately (YOUR_AGE);
# None stop -> keep paying until the loan is gone.
EXTRA_MORTGAGE_PAYMENT_START_AGE = None
EXTRA_MORTGAGE_PAYMENT_STOP_AGE = None


def extra_mortgage_payment_enabled() -> bool:
    """True when a non-zero extra principal payment is configured.

    Reads via ``globals().get`` so deleting the attribute entirely (how the
    tests simulate pre-feature behaviour) degrades to "disabled" instead of
    raising NameError.
    """
    try:
        return float(globals().get("EXTRA_MORTGAGE_PAYMENT_ANNUAL", 0.0) or 0.0) > 0.0
    except (TypeError, ValueError):
        return False


def extra_mortgage_payment_in_window(your_age: float) -> bool:
    """Is ``your_age`` inside the extra payment's window: from
    EXTRA_MORTGAGE_PAYMENT_START_AGE (None = now) up to, not including,
    EXTRA_MORTGAGE_PAYMENT_STOP_AGE (None = until the loan is gone)?"""
    try:
        age = float(your_age)
    except (TypeError, ValueError):
        return False
    start = globals().get("EXTRA_MORTGAGE_PAYMENT_START_AGE")
    start = float(YOUR_AGE) if start is None else float(start)
    if age < start:
        return False
    stop = globals().get("EXTRA_MORTGAGE_PAYMENT_STOP_AGE")
    return not (stop is not None and age >= float(stop))


def extra_mortgage_payment_for_age(your_age: float) -> float:
    """Extra principal owed at ``your_age`` (today's dollars, 0 outside the window)."""
    if not extra_mortgage_payment_enabled() or not extra_mortgage_payment_in_window(your_age):
        return 0.0
    return float(globals().get("EXTRA_MORTGAGE_PAYMENT_ANNUAL", 0.0) or 0.0)


def estimate_remaining_mortgage_principal(
    monthly_payment: float,
    months_remaining: int,
    annual_rate: float = MORTGAGE_RATE_FOR_PAYOFF,
) -> float:
    """
    Approximate the outstanding principal of a fixed-rate mortgage.

    APPROXIMATION: the simulation engine does not track a mortgage amortization
    schedule; it only knows the level monthly payment and the payoff age. We
    therefore reconstruct the remaining principal as the present value of the
    remaining level payments:

        principal = P * (1 - (1 + r)^-n) / r         (r > 0)
        principal = P * n                            (r == 0)

    where P is the monthly payment, r is the monthly rate (annual_rate / 12),
    and n is the number of remaining monthly payments. For a genuine
    fully-amortizing fixed-rate loan this equals the exact outstanding balance;
    for other loan shapes it is a reasonable estimate given only (payment,
    term-remaining).

    Args:
        monthly_payment: Level monthly principal + interest payment.
        months_remaining: Number of payments left before payoff.
        annual_rate: Assumed nominal annual interest rate.

    Returns:
        Estimated remaining principal (0 if no payment or no months remain).
    """
    if monthly_payment <= 0 or months_remaining <= 0:
        return 0.0

    monthly_rate = annual_rate / 12.0
    if monthly_rate <= 0:
        return monthly_payment * months_remaining

    return monthly_payment * (1.0 - (1.0 + monthly_rate) ** (-months_remaining)) / monthly_rate

# --- Retirement vacation ("go-go years") extra spending ---------------------
RETIREMENT_VACATION_ENABLED = False
RETIREMENT_VACATION_ANNUAL = 20_000
RETIREMENT_VACATION_UNTIL_AGE = 75

def calculate_retirement_vacation(age: int, retirement_age: int) -> float:
    """
    Extra annual "go-go years" vacation spending in early retirement.

    Args:
        age: Current age.
        retirement_age: Age at which retirement begins.

    Returns:
        RETIREMENT_VACATION_ANNUAL if enabled and the person is retired and
        younger than RETIREMENT_VACATION_UNTIL_AGE, else 0.
    """
    if not RETIREMENT_VACATION_ENABLED:
        return 0.0

    if retirement_age <= age < RETIREMENT_VACATION_UNTIL_AGE:
        return RETIREMENT_VACATION_ANNUAL

    return 0.0

# -----------------------------------------------------------------------------
# SIMULATION SETTINGS
# -----------------------------------------------------------------------------
NUM_SIMULATIONS = 10_000
EARLIEST_RETIREMENT_AGE = 25
LATEST_RETIREMENT_AGE = 75
TARGET_SUCCESS_RATE = 0.80

# Use home as backup for long-term care / emergency
USE_HOME_AS_BACKUP = True

# Credit mortgage PRINCIPAL REPAYMENT to home equity as the loan amortizes.
#
# The engine charges the full mortgage payment as an expense every year, but the
# accessible-equity reserve used to be frozen at its starting value forever — so
# 15-30 years of principal repayment (real net-worth accumulation) simply
# vanished. On a real profile the reserve stayed at its opening value while true
# equity roughly tripled by the early 40s, and reached the whole home value at
# payoff.
#
# Enabling this tracks the loan balance and recomputes the reserve each year, so
# paying down a mortgage builds the backstop it actually builds. It makes results
# slightly MORE optimistic (the old behavior was conservative, not wrong in the
# user's favour). Set False to reproduce the pre-2026-08-20 behavior.
TRACK_HOME_EQUITY_PAYDOWN = True

# =============================================================================
# EARLY-RETIREMENT ACCESS STRATEGIES
# =============================================================================
# Ways to reach retirement money before the normal 59.5 penalty age. All default
# OFF so the baseline is unchanged and each can be A/B tested on its own.
#
# Strategy 1 (taxable brokerage) needs no toggle — it is already the engine's
# first non-cash source before 59.5, taxed at LTCG rates with no penalty.

# --- Rule of 55 -------------------------------------------------------------
# Separate from service during or after the year you turn 55 and your CURRENT
# EMPLOYER's 401(k) becomes penalty-free (IRAs do NOT qualify, and rolling the
# 401(k) to an IRA forfeits it). Modeled as: no 10% penalty on 401(k)
# withdrawals when retirement age >= 55.
RULE_OF_55_ENABLED = False
RULE_OF_55_MIN_SEPARATION_AGE = 55

# --- 72(t) Substantially Equal Periodic Payments -----------------------------
# Penalty-free fixed annual distributions from traditional accounts. Once begun
# they must continue for the LONGER of 5 years or until age 59.5; breaking the
# schedule retroactively penalizes every distribution taken.
SEPP_72T_ENABLED = False
SEPP_72T_START_AGE = 45
# Interest rate for the fixed-amortization method (IRS caps it at 5% or 120% of
# the mid-term AFR, whichever is greater).
SEPP_72T_RATE = 0.05
SEPP_72T_MIN_YEARS = 5
# Dollar amount of traditional assets DESIGNATED for the SEPP — i.e. split off
# into a separate IRA that the schedule acts on. This is the standard way to
# right-size a 72(t): the payment is computed only on the designated balance, and
# the rest of your traditional money stays outside the schedule, free of the
# 5-year lock-in and still available for Roth conversions.
#
# 0 means "use the entire traditional balance" (the all-or-nothing case). That is
# rarely what anyone wants: on a real profile, applying the SEPP to the whole
# traditional balance forced a mandatory draw that crowded out most of the
# voluntary Roth conversions and cost six figures in extra lifetime tax.
SEPP_72T_CARVEOUT = 0.0

# --- Roth distribution rules ------------------------------------------------
# ROTH_LADDER_ENABLED is the switch between two explicit assumptions:
#   False (default, backward compatible): Roth distributions are always
#     tax- and penalty-free. That is an optimistic simplification, NOT tax
#     law -- it ignores earnings taxation, conversion recapture and the
#     qualified-distribution five-year clock.
#   True: IRS rules per owner and account type. Roth IRA ordering is regular
#     contributions, then conversion cohorts FIFO (taxable part before
#     nontaxable, 10% recapture on the taxable part inside five taxable
#     years and before 59.5), then earnings (taxable unless qualified:
#     five taxable years from the first Roth IRA year AND 59.5). Designated
#     Roth 401(k) distributions are pro-rata basis/earnings unless qualified
#     under that account's own five-year clock plus 59.5. Unknown opening
#     history defaults to full basis + seasoned clock (see the basis fields
#     above); set those fields to override.
# The name is kept for saved-profile compatibility.
ROTH_LADDER_ENABLED = False
ROTH_LADDER_SEASONING_YEARS = 5

# --- Coast FIRE -------------------------------------------------------------
# At the coast age, stop contributing but keep working enough to cover expenses.
# The portfolio compounds untouched until the real retirement age: no new
# savings, but no withdrawals either.
COAST_FIRE_ENABLED = False
COAST_FIRE_AGE = 45

# -----------------------------------------------------------------------------
# COMPUTED TOTALS (for reference)
# -----------------------------------------------------------------------------
TOTAL_RETIREMENT_ACCOUNTS = (YOUR_401K + YOUR_ROTH_IRA + YOUR_TRADITIONAL_IRA +
                              YOUR_HSA + PARTNER_401K + PARTNER_ROTH_IRA)
TOTAL_TAXABLE = YOUR_BROKERAGE + PARTNER_BROKERAGE
TOTAL_CASH = YOUR_CASH + PARTNER_CASH
TOTAL_INVESTMENTS = TOTAL_RETIREMENT_ACCOUNTS + TOTAL_TAXABLE + TOTAL_CASH
# Net worth nets out the consumer debts (the mortgage is already out of HOME_EQUITY).
TOTAL_NET_WORTH = TOTAL_INVESTMENTS + HOME_EQUITY - _debts.total_owed(DEBTS)

if __name__ == "__main__":
    print("=" * 70)
    print("RETIREMENT MONTE CARLO SIMULATOR")
    print("=" * 70)
    print("FINANCIAL SUMMARY (EXAMPLE VALUES)")
    print("=" * 70)
    print("\nASSETS:")
    print(f"  Retirement Accounts:  ${TOTAL_RETIREMENT_ACCOUNTS:>12,.0f}")
    print(f"  Taxable Investments:  ${TOTAL_TAXABLE:>12,.0f}")
    print(f"  Cash:                 ${TOTAL_CASH:>12,.0f}")
    print(f"  Total Investments:    ${TOTAL_INVESTMENTS:>12,.0f}")
    print(f"  Home Equity:          ${HOME_EQUITY:>12,.0f}")
    print(f"  {'-' * 40}")
    print(f"  TOTAL NET WORTH:      ${TOTAL_NET_WORTH:>12,.0f}")

    print("\nPERSONAL INFO:")
    married = normalize_filing_status() == _FILING_MFJ
    print(f"  Primary age: {YOUR_AGE}, Partner age: {PARTNER_AGE}")
    print(f"  Filing status: {FILING_STATUS}")
    if MORTGAGE_YEARS_REMAINING > 0:
        print(f"  Mortgage paid off at age {YOUR_AGE + MORTGAGE_YEARS_REMAINING}")
    else:
        print("  Renting (no mortgage)")

    print("\nANNUAL SAVINGS:")
    your_total = calculate_your_total_savings(YOUR_AGE)
    partner_total = calculate_partner_total_savings(PARTNER_SALARY, 0, married=married)
    print(f"  Primary savings:      ${your_total:>12,.0f}")
    print(f"  Partner savings:      ${partner_total:>12,.0f}")
    print(f"  {'-' * 40}")
    print(f"  COMBINED:             ${your_total + partner_total:>12,.0f}")

    print("\nCURRENT EXPENSES:")
    print(f"  Mortgage:             ${MORTGAGE_ANNUAL:>12,.0f}")
    print(f"  Utilities:            ${UTILITIES_ANNUAL:>12,.0f}")
    print(f"  Primary other:        ${YOUR_OTHER_ANNUAL:>12,.0f}")
    print(f"  Partner other:        ${PARTNER_ANNUAL_SPENDING:>12,.0f}")
    print(f"  {'-' * 40}")
    print(f"  TOTAL:                ${CURRENT_ANNUAL_EXPENSES:>12,.0f}")

    print("\nEXPENSE TIMELINE:")
    for age in [YOUR_AGE, YOUR_AGE + 5, YOUR_AGE + 10, YOUR_AGE + 15, 55, 65]:
        child_exp = calculate_child_expenses(age)
        mortgage_status = "w/mortgage" if has_mortgage(age) else "no mortgage"
        total = calculate_annual_expenses(age)
        print(f"  Age {age}: Children ${child_exp:>6,.0f}/yr, Total ${total:>7,.0f}/yr ({mortgage_status})")

    print("\nSAVINGS PROJECTION:")
    for age in [YOUR_AGE, YOUR_AGE + 5, YOUR_AGE + 10, YOUR_AGE + 15]:
        your_s = calculate_your_total_savings(age)
        years = age - YOUR_AGE
        partner_salary = PARTNER_SALARY * ((1 + PARTNER_SALARY_GROWTH_RATE) ** years)
        partner_s = calculate_partner_total_savings(partner_salary, years, married)
        print(f"  Age {age}: Primary ${your_s:,.0f} + Partner ${partner_s:,.0f} = ${your_s + partner_s:,.0f}")


# =============================================================================
# EARLY-RETIREMENT STRATEGY HELPERS
# =============================================================================

def sepp_72t_annual_amount(traditional_balance: float, age: float,
                           rate: float = None) -> float:
    """Annual 72(t) SEPP using the FIXED AMORTIZATION method.

    The balance is amortized over the owner's single-life expectancy at the
    chosen interest rate, giving a level annual payment. This is the method that
    produces the largest of the three IRS-permitted amounts for a given balance,
    which is why early retirees use it.

    Returns 0 when there is nothing to distribute.
    """
    balance = max(0.0, float(traditional_balance or 0.0))
    if balance <= 0:
        return 0.0
    life_expectancy = single_life_expectancy(age)
    if life_expectancy <= 0:
        return 0.0
    r = SEPP_72T_RATE if rate is None else float(rate)
    if r <= 0:
        return balance / life_expectancy
    # Level payment amortizing `balance` over `life_expectancy` years.
    return balance * r / (1.0 - (1.0 + r) ** -life_expectancy)


def single_life_expectancy(age: float) -> float:
    """Remaining years under the IRS Single Life Table (Reg. 1.401(a)(9)-9).

    Interpolated from table anchor points; ages outside the table clamp to the
    nearest end. Used by the 72(t) amortization method.
    """
    table = {
        30: 55.3, 35: 50.5, 40: 45.7, 45: 41.0, 50: 36.2, 52: 34.3,
        55: 31.6, 57: 29.8, 59: 28.0, 60: 27.1, 65: 22.9, 70: 18.8,
        75: 14.8, 80: 11.2, 85: 8.1, 90: 5.7,
    }
    a = float(age)
    ages = sorted(table)
    if a <= ages[0]:
        return table[ages[0]]
    if a >= ages[-1]:
        return table[ages[-1]]
    for lo, hi in zip(ages, ages[1:]):
        if lo <= a <= hi:
            span = hi - lo
            if span == 0:
                return table[lo]
            frac = (a - lo) / span
            return table[lo] + frac * (table[hi] - table[lo])
    return table[ages[-1]]


def sepp_72t_must_continue(age: float, start_age: float) -> bool:
    """True while an active SEPP schedule is still locked in.

    The schedule must run the LONGER of 5 years or until age 59.5 — stopping
    early retroactively penalizes every distribution already taken.
    """
    if start_age is None:
        return False
    years_in = float(age) - float(start_age)
    return years_in < SEPP_72T_MIN_YEARS or float(age) < EARLY_WITHDRAWAL_AGE_401K_IRA


def sepp_72t_balance_for_payment(target_annual: float, age: float,
                                 rate: float = None) -> float:
    """Inverse of ``sepp_72t_annual_amount``: the balance to DESIGNATE to produce
    ``target_annual`` per year.

    This is the practical direction of the calculation — you know the bridge
    income you need, and you split off exactly enough traditional money to
    generate it, leaving the remainder outside the 72(t) schedule (no 5-year
    lock-in, still convertible to Roth).
    """
    target = max(0.0, float(target_annual or 0.0))
    if target <= 0:
        return 0.0
    life_expectancy = single_life_expectancy(age)
    if life_expectancy <= 0:
        return 0.0
    r = SEPP_72T_RATE if rate is None else float(rate)
    if r <= 0:
        return target * life_expectancy
    # Invert: payment = balance * r / (1 - (1+r)^-n)
    return target * (1.0 - (1.0 + r) ** -life_expectancy) / r
