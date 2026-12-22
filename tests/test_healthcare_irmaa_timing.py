"""Healthcare/IRMAA timing corrections (audit p4-healthcare).

Pins, with hand-computed 2026 figures:
  * IRMAA reads each return's MAGI from TWO years earlier: income at 63-64
    (a Roth conversion, a home-sale gain, the last working years) prices
    Medicare at 65-66, and a spike at 66 is charged at 68, not 66.
  * Prior-year MAGI seeding for plans starting at 64/65+, and SSA-44 relief
    only when explicitly switched on with an event age (never assumed).
  * Owner-specific premiums for an unmarried couple: no household/2.
  * ACA priced per tax household for an unmarried couple, children on the
    primary's return; ACA MAGI adds back nontaxable Social Security while
    IRMAA MAGI does not.
  * A retirement-year home-sale gain survives the yearly reset into that
    year's ACA MAGI and the MAGI history.
  * Married filing separately fails closed instead of becoming MFJ; the
    400% FPL cliff keeps the credit at exactly 400%; below-100% FPL follows
    the explicit ACA_BELOW_100_FPL_POLICY assumption.

Standard Medicare per person at factor 1: (202.90 + 200) x 12 = 4,834.80.
MFJ tier 2 (MAGI > 274k): (405.80 + 37.50 + 200) x 12 = 7,719.60 a person.
Single tier 4 (MAGI > 205k): (649.20 + 83.30 + 200) x 12 = 11,190.00.
Single top tier (MAGI >= 500k): (689.90 + 91.00 + 200) x 12 = 11,770.80.
"""
import copy
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.account_simulation import (  # noqa: E402
    Account,
    AccountPortfolio,
    AccountType,
    simulate_retirement_year,
)

STANDARD = 4_834.80
MFJ_TIER2_COUPLE = 15_439.20


@pytest.fixture(autouse=True)
def _restore_cfg():
    saved = {k: copy.deepcopy(v) for k, v in vars(cfg).items() if k.isupper()}
    yield
    for k, v in saved.items():
        setattr(cfg, k, v)


def _portfolio(your_age, partner_age, status="Married filing jointly", **over):
    cfg.YOUR_AGE = your_age
    cfg.PARTNER_AGE = partner_age
    cfg.FILING_STATUS = status
    cfg.CHILDREN = []
    cfg.MODEL_ACA_AGE_RATED = True
    cfg.ACA_ENABLED = True
    cfg.MODEL_HEALTHCARE_COST_FLOOR = False   # isolate premiums from the band
    cfg.ACA_AREA_SILVER_MONTHLY = None
    cfg.ACA_AREA_TIERS = None
    cfg.SPEND_HEALTH_MONTHLY = 0
    for k, v in over.items():
        setattr(cfg, k, v)
    p = AccountPortfolio()
    p.update_ages(your_age)
    return p


# ---------------------------------------------------------------------------
# IRMAA two-year lookback
# ---------------------------------------------------------------------------

def test_conversion_at_63_prices_medicare_at_65_not_before_or_after():
    """MFJ MAGI $300k at 63 (conversion), $80k after: tier 2 at 65 only."""
    p = _portfolio(63, 63)
    p.magi_history[63] = {"you": 300_000.0, "partner": 300_000.0}
    p.magi_history[64] = {"you": 80_000.0, "partner": 80_000.0}
    p.update_ages(65)
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)
    p.update_ages(66)
    assert p.quote_health_insurance_cost(66, 80_000.0) == pytest.approx(2 * STANDARD)


def test_spike_at_66_is_charged_at_68_not_66():
    p = _portfolio(64, 64)
    p.magi_history[64] = {"you": 80_000.0, "partner": 80_000.0}
    p.magi_history[66] = {"you": 300_000.0, "partner": 300_000.0}
    p.update_ages(66)
    # Current-year MAGI is the spike, but premiums read age 64.
    assert p.quote_health_insurance_cost(66, 300_000.0) == pytest.approx(2 * STANDARD)
    p.update_ages(68)
    assert p.quote_health_insurance_cost(68, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)


def test_prior_year_magi_seeding_for_plan_starting_at_65():
    p = _portfolio(65, 65, IRMAA_PRIOR_MAGI_2Y_AGO=300_000.0,
                   IRMAA_PRIOR_MAGI_1Y_AGO=80_000.0)
    assert p.magi_history[63]["you"] == 300_000.0
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)
    p.update_ages(66)
    assert p.quote_health_insurance_cost(66, 80_000.0) == pytest.approx(2 * STANDARD)


def test_missing_history_falls_back_to_current_year_explicitly():
    """No seed and no recorded history (plan starts at 65): the documented
    fallback is the current year's MAGI, the old convention."""
    p = _portfolio(65, 65)
    assert p.quote_health_insurance_cost(65, 300_000.0) == pytest.approx(MFJ_TIER2_COUPLE)
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(2 * STANDARD)


def test_ssa44_relief_only_when_explicitly_switched_on():
    p = _portfolio(63, 63)
    p.magi_history[63] = {"you": 300_000.0, "partner": 300_000.0}
    p.magi_history[64] = {"you": 300_000.0, "partner": 300_000.0}
    p.update_ages(65)
    # Default: no relief assumed, however the income fell.
    assert cfg.IRMAA_SSA44_RELIEF is False
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)
    # Switched on with the work-stoppage age: premium years whose lookback
    # predates the event price from the current-year estimate.
    cfg.IRMAA_SSA44_RELIEF = True
    cfg.IRMAA_SSA44_EVENT_AGE = 65
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(2 * STANDARD)
    p.update_ages(66)
    assert p.quote_health_insurance_cost(66, 80_000.0) == pytest.approx(2 * STANDARD)
    # Relief on without an event age fails closed.
    cfg.IRMAA_SSA44_EVENT_AGE = None
    with pytest.raises(ValueError, match="IRMAA_SSA44_EVENT_AGE"):
        p.quote_health_insurance_cost(66, 80_000.0)


def test_retirement_years_record_magi_for_the_lookback():
    """Ages 63-65 through the real year loop: a conversion-sized income at
    63 is recorded and prices the age-65 premium."""
    p = _portfolio(63, 63, INCLUDE_SOCIAL_SECURITY=False,
                   ENABLE_ROTH_CONVERSION=True, ROTH_CONVERSION_MAX_ANNUAL=300_000.0,
                   ROTH_CONVERSION_TARGET_BRACKET=300_000.0,
                   ROTH_CONVERSION_STOP_AGE=64)
    p.add_account(Account("your_cash", AccountType.CASH, 2_000_000.0, "you"))
    p.add_account(Account("your_401k", AccountType.TRADITIONAL_401K, 1_000_000.0, "you"))
    p.add_account(Account("your_roth_ira", AccountType.ROTH_IRA, 0.0, "you"))
    assert simulate_retirement_year(p, 63, expenses=40_000.0, annual_return=0.0,
                                    retirement_age=63)
    assert p.magi_history[63]["you"] > 274_000.0     # conversion MAGI recorded
    # Age 65 premium reads the age-63 record, not age-65 income.
    p.update_ages(65)
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)


# ---------------------------------------------------------------------------
# Owner-specific premiums (unmarried couple, uneven income)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("you,partner,expected", [
    (220_000.0, 0.0, 11_190.00 + STANDARD),    # tier 4 + standard
    (500_000.0, 0.0, 11_770.80 + STANDARD),    # top + standard
    (110_000.0, 110_000.0, 2 * (284.10 + 14.50 + 200) * 12),  # both tier 1
])
def test_unmarried_irmaa_is_owner_specific_not_household_halved(you, partner, expected):
    p = _portfolio(66, 66, status="Single")
    assert p.two_returns
    p.magi_history[64] = {"you": you, "partner": partner}
    got = p.quote_health_insurance_cost(
        66, 0.0, magi_by_return={"you": 0.0, "partner": 0.0})
    assert got == pytest.approx(expected)


def test_one_enrollee_age_gap_uses_only_the_enrollees_return():
    """65-year-old with $220k own MAGI, 60-year-old partner with $0: the
    enrollee is tier 4, not tested on the halved household $110k."""
    p = _portfolio(65, 60, status="Single")
    p.magi_history[63] = {"you": 220_000.0, "partner": 0.0}
    p.employer_health_coverage = True   # isolate the Medicare part
    got = p.quote_health_insurance_cost(
        65, 0.0, magi_by_return={"you": 0.0, "partner": 0.0})
    assert got == pytest.approx(11_190.00)


# ---------------------------------------------------------------------------
# ACA: separate tax households, SS add-back, cliff and below-100% policy
# ---------------------------------------------------------------------------

def test_unmarried_aca_is_two_tax_households():
    """Ages 60/60, MAGIs $20k/$60k: separate shares $420 + $5,976 = $6,396,
    not the combined-household $7,968 (9.96% of $80k)."""
    p = _portfolio(60, 60, status="Single")
    premium, _oop = p.quote_marketplace_cost(
        60, [60, 60], 80_000.0, magi_by_return={"you": 20_000.0, "partner": 60_000.0})
    assert premium == pytest.approx(420.0 + 5_976.0)
    # The same couple married: one household of 2, one share.
    married = _portfolio(60, 60)
    premium_m, _ = married.quote_marketplace_cost(60, [60, 60], 80_000.0)
    assert premium_m == pytest.approx(80_000.0 * 0.0996)


def test_aca_magi_adds_back_nontaxable_social_security_irmaa_does_not():
    """MFJ, $40k benefits + $20k other income, ~$4k of SS taxable: ACA MAGI
    is $60k (AGI $24k + $36k nontaxable SS); IRMAA MAGI is the $24k AGI."""
    p = _portfolio(60, 60)
    p.year_ordinary_income = 24_000.0
    p.year_ss_benefits = {"you": 40_000.0, "partner": 0.0}
    p.year_ss_taxable = {"you": 4_000.0, "partner": 0.0}
    assert p.current_magi_by_return()["you"] == pytest.approx(60_000.0)
    assert p.irmaa_magi_for_premium_year("you", 65, 60_000.0) == pytest.approx(24_000.0)
    premium, _oop = p.quote_marketplace_cost(60, [60, 60], 60_000.0)
    share = 60_000.0 * cfg.aca_applicable_pct(60_000.0 / cfg.aca_fpl(2))
    assert premium == pytest.approx(share)
    # Without the add-back the share would have been priced on $24k.
    assert premium > 24_000.0 * cfg.aca_applicable_pct(24_000.0 / cfg.aca_fpl(2)) + 3_000.0


def test_cliff_keeps_credit_at_exactly_400_pct():
    fpl1 = cfg.aca_fpl(1)
    at = cfg.aca_marketplace_premium(4 * fpl1, [60], [], 1)
    assert at == pytest.approx(4 * fpl1 * 0.0996)
    over, lost = cfg.aca_marketplace_cliff(4 * fpl1, [60], [], 1)
    assert over is False and lost == 0.0
    over, lost = cfg.aca_marketplace_cliff(4 * fpl1 + 1, [60], [], 1)
    assert over is True and lost > 0


def test_below_100_fpl_policy_is_explicit():
    full = cfg.aca_member_full_price_annual(60)
    # Default convention: the 2.10% band runs down (Medicaid-like reading).
    assert cfg.ACA_BELOW_100_FPL_POLICY == "subsidized"
    assert cfg.aca_marketplace_premium(0.0, [60], [], 1) == pytest.approx(0.0)
    assert cfg.aca_marketplace_premium(10_000.0, [60], [], 1) == pytest.approx(210.0)
    # Coverage-gap reading: no credit below 100% FPL.
    cfg.ACA_BELOW_100_FPL_POLICY = "full_price"
    assert cfg.aca_marketplace_premium(10_000.0, [60], [], 1) == pytest.approx(full)
    assert cfg.aca_marketplace_premium(cfg.aca_fpl(1), [60], [], 1) < full


# ---------------------------------------------------------------------------
# Home-sale gain, filing status
# ---------------------------------------------------------------------------

def test_retirement_home_sale_gain_survives_the_yearly_reset():
    """Housing events fire before simulate_retirement_year resets income;
    the taxable gain must still reach that year's MAGI and the history."""
    p = _portfolio(60, 60, HOME_VALUE=1_000_000.0, HOME_COST_BASIS=0.0,
                   MORTGAGE_BALANCE=0.0, MORTGAGE_MONTHLY=0.0, MORTGAGE_ANNUAL=0.0,
                   HOME_EVENTS=[{"age": 60, "action": cfg.HOME_SELL_RENT,
                                 "rent": 2_000.0}])
    p.add_account(Account("your_cash", AccountType.CASH, 500_000.0, "you"))
    assert p.apply_housing_events(60)
    gain = p.year_investment_income
    assert gain > 400_000.0
    p.reset_yearly_income(60)          # simulate_retirement_year's reset
    assert p.year_investment_income == pytest.approx(gain)
    p.record_magi_history(60)
    assert p.magi_history[60]["you"] == pytest.approx(gain)
    # The pending entry does not leak into the next year.
    p.reset_yearly_income(61)
    assert p.year_investment_income == 0.0


def test_married_filing_separately_fails_closed():
    for raw in ("Married filing separately", "MFS", "married-filing-separately"):
        with pytest.raises(ValueError, match="not modeled"):
            cfg.normalize_filing_status(raw)
    assert cfg.normalize_filing_status("Married filing jointly") == "MFJ"


def test_healthcare_magi_uses_effective_capital_income():
    """Taxable x healthcare: ACA MAGI and recorded IRMAA history use
    effective capital income -- a gain sheltered by a loss carryforward
    does not price premiums, and a raw loss counts only $3,000."""
    p = _portfolio(60, 60)
    p.year_ordinary_income = 50_000.0
    p.year_investment_income = 40_000.0
    p.capital_loss_carryforward = {"you": 40_000.0, "partner": 0.0}
    assert p.current_magi_by_return()["you"] == pytest.approx(50_000.0)
    p.record_magi_history(60)
    assert p.magi_history[60]["you"] == pytest.approx(50_000.0)
    p.year_investment_income = -40_000.0
    p.capital_loss_carryforward = {"you": 0.0, "partner": 0.0}
    assert p.current_magi_by_return()["you"] == pytest.approx(47_000.0)
