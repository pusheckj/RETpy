"""Healthcare validation (Dec 2026 assignment): ACA/Medicare scenarios with
independently computed expected values.

Benchmarks (2026 law, no area set): FPL $15,650 (1) / $21,150 (2);
applicable % 2.10% below 133% FPL rising to 9.96% at 300-400%, no credit
above 400% (Rev. Proc. 2025-25; IRS: household income "at least 100 percent
but not more than 400 percent" of FPL, MAGI = AGI + nontaxable Social
Security + tax-exempt interest). Benchmark at 40 = $625/mo, federal age
curve (60: x2.714/1.278, 64: x3.000/1.278), child $390/mo.
Medicare 2026 (CMS fact sheet 2025-11-14): standard Part B $202.90/mo,
first IRMAA tier above $109k single / $218k joint MAGI from two years
earlier, top tier at $500k/$750k; plus the model's $200/mo Part D + Medigap
estimate, so standard = (202.90+200)*12 = $4,834.80 a person.

Regressions pinned here (each failed on main 6ecdb25):
  * the three-oldest-children-under-21 rating cap (45 CFR 147.102(c))
    applied only with an area set, not in the default price model;
  * SSA-44 relief excluded the premium year priced from the event year's
    own return (stop work at 63, age-65 premium still tiered on age-63 MAGI);
  * a still-working partner's pay overwrote housing-event income restored
    by the yearly reset, dropping it from ACA MAGI / IRMAA history / tax;
  * premium totals were booked by the primary's age, so an age-gapped
    spouse's marketplace cost landed in the Medicare total;
  * the Freedom-milestones marketplace quote priced an unmarried couple as
    one tax household instead of two.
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
    Account, AccountPortfolio, AccountType, simulate_retirement_year,
)

STANDARD = 4_834.80          # (202.90 + 200) * 12
MFJ_TIER2_COUPLE = 15_439.20  # 2 * (405.80 + 37.50 + 200) * 12, MAGI > 274k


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
    cfg.MODEL_HEALTHCARE_COST_FLOOR = False
    cfg.ACA_AREA_SILVER_MONTHLY = None
    cfg.ACA_AREA_TIERS = None
    cfg.SPEND_HEALTH_MONTHLY = 0
    for k, v in over.items():
        setattr(cfg, k, v)
    p = AccountPortfolio()
    p.update_ages(your_age)
    return p


def _bench(age):
    return 625 * cfg.ACA_AGE_CURVE[age] / cfg.ACA_AGE_CURVE[40] * 12


# ---------------------------------------------------------------------------
# Scenario benchmarks (independent expected values)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("age,magi,household,expected", [
    (40, 20_000.0, 1, 420.0),                    # 127.8% FPL: 2.10% share
    (50, 40_000.0, 2, None),                     # share, computed below
    (60, 84_600.0, 2, 84_600.0 * 0.0996),        # exactly 400% FPL: credit kept
    (60, 84_601.0, 2, None),                     # $1 over: full benchmark
    (64, 200_000.0, 2, None),                    # large conversion: full price
])
def test_aca_scenarios_retire_40_50_60(age, magi, household, expected):
    if expected is None:
        if magi > 4 * cfg.aca_fpl(household):
            expected = _bench(age)
        else:
            # 40k/21,150 = 189.1% FPL: 4.19% + (0.8913/0.5)*(6.60-4.19)%
            ratio = magi / 21_150.0
            pct = 0.0419 + (ratio - 1.50) / 0.50 * (0.0660 - 0.0419)
            expected = magi * pct
    got = cfg.aca_marketplace_premium(magi, [age], [], household)
    assert got == pytest.approx(expected, abs=0.01)


def test_low_income_aca_and_below_100_policy():
    # $10k single = 63.9% FPL: default convention 2.10% share; the
    # coverage-gap reading charges the full benchmark.
    assert cfg.aca_marketplace_premium(10_000.0, [50], [], 1) == pytest.approx(210.0)
    cfg.ACA_BELOW_100_FPL_POLICY = "full_price"
    assert cfg.aca_marketplace_premium(10_000.0, [50], [], 1) == pytest.approx(_bench(50))
    # At exactly 100% FPL the credit applies under either policy.
    assert cfg.aca_marketplace_premium(15_650.0, [50], [], 1) == pytest.approx(15_650 * 0.021)


def test_spouse_medicare_gap_household_size_and_benchmark():
    """66 on Medicare, 60 spouse on the marketplace, MAGI $60k: household
    size stays 2 (the Medicare spouse counts), benchmark is the 60-year-old
    alone, share = 60k x applicable%(60k/21,150=283.7% FPL)."""
    p = _portfolio(66, 60)
    ratio = 60_000.0 / 21_150.0
    pct = 0.0844 + (ratio - 2.50) / 0.50 * (0.0996 - 0.0844)
    medicare, marketplace = p.quote_health_insurance_parts(66, 60_000.0)
    assert medicare == pytest.approx(STANDARD)
    assert marketplace == pytest.approx(60_000.0 * pct + 1_500.0)  # + OOP


def test_high_irmaa_tiers_and_boundaries():
    for magi, tier in [(109_000, 0), (109_001, 1), (205_000, 3),
                       (499_999, 4), (500_000, 5)]:
        assert cfg.medicare_irmaa_tier(magi, "Single") == tier
    for magi, tier in [(218_000, 0), (218_001, 1), (749_999, 4), (750_000, 5)]:
        assert cfg.medicare_irmaa_tier(magi, "Married filing jointly") == tier
    # Top tier per person: (689.90 + 91.00 + 200) * 12.
    assert cfg.calculate_medicare_irmaa(1_000_000.0, 1.0, 1, "Single") == pytest.approx(11_770.80)


def test_large_roth_conversion_at_63_prices_irmaa_at_65():
    p = _portfolio(63, 63)
    p.magi_history[63] = {"you": 300_000.0, "partner": 300_000.0}
    p.magi_history[64] = {"you": 60_000.0, "partner": 60_000.0}
    p.update_ages(65)
    assert p.quote_health_insurance_cost(65, 60_000.0) == pytest.approx(MFJ_TIER2_COUPLE)
    p.update_ages(66)
    assert p.quote_health_insurance_cost(66, 60_000.0) == pytest.approx(2 * STANDARD)


# ---------------------------------------------------------------------------
# Regressions
# ---------------------------------------------------------------------------

def test_three_oldest_children_cap_without_area():
    """45 CFR 147.102(c): no more than the three oldest children under 21
    count in the family premium -- in the default model too, not only by
    area. A 21+ child at home still pays the adult rate."""
    three = cfg.aca_household_prices_annual([40, 40], [15, 12, 9])[0]
    four = cfg.aca_household_prices_annual([40, 40], [15, 12, 9, 2])[0]
    assert three == pytest.approx(2 * 7_500.0 + 3 * 390 * 12)
    assert four == pytest.approx(three)
    with_adult_kid = cfg.aca_household_prices_annual([40, 40], [23, 15, 12, 9, 2])[0]
    assert with_adult_kid == pytest.approx(three + _bench(23))


def test_ssa44_relief_covers_event_year_lookback():
    """Work stoppage at 63: the age-65 premium is priced from the age-63
    return, which still holds pre-stoppage income, so explicit SSA-44
    relief must reach it. It must not reach a later spike year."""
    p = _portfolio(63, 63)
    p.magi_history[63] = {"you": 300_000.0, "partner": 300_000.0}
    p.magi_history[64] = {"you": 300_000.0, "partner": 300_000.0}
    p.magi_history[65] = {"you": 300_000.0, "partner": 300_000.0}
    cfg.IRMAA_SSA44_RELIEF = True
    cfg.IRMAA_SSA44_EVENT_AGE = 63
    p.update_ages(65)
    assert p.quote_health_insurance_cost(65, 80_000.0) == pytest.approx(2 * STANDARD)
    p.update_ages(66)   # lookback 64: post-event income, no relief
    assert p.quote_health_insurance_cost(66, 80_000.0) == pytest.approx(MFJ_TIER2_COUPLE)


def test_working_partner_pay_adds_to_housing_event_income():
    """A housing draw recognized before the yearly reset ($50k ordinary +
    $100k gain) plus a working partner's $60k pay: MAGI history must hold
    $210k, not $160k."""
    p = _portfolio(60, 55, INCLUDE_SOCIAL_SECURITY=False,
                   ENABLE_ROTH_CONVERSION=False)
    p.add_account(Account("cash", AccountType.CASH, 1_000_000.0, "you"))
    p._pending_housing_income = {
        "age": 60, "ordinary": 50_000.0, "state_exempt": 0.0,
        "investment": 100_000.0, "partner_income": 0.0,
        "partner_state_exempt": 0.0, "partner_investment": 0.0}
    assert simulate_retirement_year(
        p, 60, expenses=40_000.0, annual_return=0.0, retirement_age=60,
        partner_income=30_000.0, partner_magi=60_000.0, partner_working=True)
    assert p.year_ordinary_income == pytest.approx(110_000.0)
    assert p.magi_history[60]["you"] == pytest.approx(210_000.0)


def test_premium_totals_split_for_age_gapped_spouse():
    p = _portfolio(66, 60)
    total = p.calculate_health_insurance_cost(66, 60_000.0)
    medicare, marketplace = p.quote_health_insurance_parts(66, 60_000.0)
    assert total == pytest.approx(medicare + marketplace)
    assert p.total_medicare_premiums == pytest.approx(medicare)
    assert p.total_aca_premiums == pytest.approx(marketplace)
    assert marketplace > 5_000.0   # the spouse's cost is real, not Medicare


def test_milestones_quote_prices_unmarried_as_two_households():
    """Proxy MAGI $80k, both 60: one household of two pays 9.96% of $80k;
    two households of one (even split, the stated assumption) pay
    2 x 40k x applicable%(40k/15,650). OOP ($1,500 each) is the same."""
    combined = cfg.pre_medicare_health_quote(80_000.0, [60, 60], [])
    two = cfg.pre_medicare_health_quote(80_000.0, [60, 60], [], two_returns=True)
    ratio = 40_000.0 / 15_650.0
    pct = 0.0844 + (ratio - 2.50) / 0.50 * (0.0996 - 0.0844)
    assert combined == pytest.approx(80_000.0 * 0.0996 + 3_000.0)
    assert two == pytest.approx(2 * 40_000.0 * pct + 3_000.0)
    assert two < combined
    # A Medicare adult stays in their own household's FPL size.
    gap = cfg.pre_medicare_health_quote(80_000.0, [66, 60], [], two_returns=True)
    assert gap == pytest.approx(40_000.0 * pct + 1_500.0)
