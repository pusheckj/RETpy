"""Pension / Social Security validation regressions (Dec 2026 accuracy pass).

Expected values are worked independently from SSA/IRS rules, not copied
from the implementation: FRA by birth year, claim/spousal/survivor
factors, RIB-LIM, the earnings-test credit-back per component, taxable
SS per return, and the state Social Security rule in working years.
"""
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_TESTS)
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim import account_simulation as sim  # noqa: E402


@pytest.fixture
def couple(monkeypatch):
    for k, v in {
            "YOUR_AGE": 60, "PARTNER_AGE": 60,
            "YOUR_BIRTH_YEAR": 1966, "PARTNER_BIRTH_YEAR": 1966,
            "FILING_STATUS": "Married filing jointly",
            "YOUR_SS_MONTHLY_FRA": 3000, "PARTNER_SS_MONTHLY_FRA": 1000,
            "SS_CLAIM_AGE": 67, "PARTNER_SS_CLAIM_AGE": None,
            "INCLUDE_SOCIAL_SECURITY": True, "MODEL_SPOUSAL_SS_BENEFIT": True,
            "SS_PAYABLE_FRACTION": 1.0, "SS_EARNINGS_TEST_ENABLED": True,
            "YOUR_PENSION_MONTHLY": 0, "PARTNER_PENSION_MONTHLY": 0,
            "PARTNER_RETIREMENT_AGE": None}.items():
        monkeypatch.setattr(cfg, k, v)
    return monkeypatch


# --- FRA by birth year and claim factors -----------------------------------

def test_fra_by_birth_year():
    assert cfg.ss_fra_for_birth_year(1954) == pytest.approx(66)
    assert cfg.ss_fra_for_birth_year(1955) == pytest.approx(66 + 2 / 12)
    assert cfg.ss_fra_for_birth_year(1959) == pytest.approx(66 + 10 / 12)
    assert cfg.ss_fra_for_birth_year(1960) == pytest.approx(67)
    assert cfg.ss_fra_for_birth_year(1980) == pytest.approx(67)
    # Survivor table lags two birth years.
    assert cfg.ss_fra_for_birth_year(1956, survivor=True) == pytest.approx(66)
    assert cfg.ss_fra_for_birth_year(1960, survivor=True) == pytest.approx(66 + 8 / 12)
    assert cfg.ss_fra_for_birth_year(1962, survivor=True) == pytest.approx(67)


def test_claim_factor_uses_own_fra():
    # Born 1959 (FRA 66y10m), claim 62: 58 months early =
    # 36*(5/9)% + 22*(5/12)% = 29.1667% reduction.
    assert cfg.ss_claim_factor(62, 66 + 10 / 12) == pytest.approx(0.7083333, abs=1e-6)
    # Born 1954 (FRA 66), claim 70: 48 months of delayed credit = +32%.
    assert cfg.ss_claim_factor(70, 66) == pytest.approx(1.32)
    # FRA 67 benchmarks unchanged.
    assert cfg.ss_claim_factor(62) == pytest.approx(0.70)
    assert cfg.ss_claim_factor(67) == pytest.approx(1.0)
    assert cfg.ss_claim_factor(70) == pytest.approx(1.24)


def test_claim_age_and_pia_are_clamped(couple):
    # No retirement benefit before 62 and no delayed credit past 70,
    # however the claim age arrives (saved profile / API config).
    assert cfg.ss_claim_factor(60) == pytest.approx(0.70)
    assert cfg.ss_claim_factor(75) == pytest.approx(1.24)
    assert cfg.ss_spousal_factor(60) == pytest.approx(0.65)
    couple.setattr(cfg, "YOUR_SS_MONTHLY_FRA", -2000)
    couple.setattr(cfg, "PARTNER_SS_MONTHLY_FRA", 0)
    assert cfg.social_security_by_person(70, 67) == {"you": 0.0, "partner": 0.0}
    couple.setattr(cfg, "PARTNER_AGE", 0)
    assert cfg.social_security_by_person(70, 67)["you"] == 0.0


def test_pre_1960_birth_gets_earlier_fra_in_engine(couple):
    couple.setattr(cfg, "YOUR_BIRTH_YEAR", 1959)
    couple.setattr(cfg, "PARTNER_AGE", 0)
    # PIA $3,000 claimed at 62 with FRA 66y10m: 70.8333% of PIA.
    got = cfg.social_security_by_person(62, 62)["you"]
    assert got == pytest.approx(3000 * 12 * 0.7083333, rel=1e-6)


# --- Survivor benefit (snapshot rule; engine still passes both alive) ------

def test_survivor_rib_lim_floor(couple):
    # You (PIA $3,000) claimed at 62 = $2,100/mo; partner (PIA $1,000)
    # claimed at 62 = $700/mo. Survivor gets at least 82.5% of your PIA
    # = $2,475/mo, not your reduced $2,100.
    parts = cfg.social_security_components_by_person(70, 62, you_alive=False)
    assert parts["partner"]["own"] == pytest.approx(700 * 12)
    assert parts["partner"]["total"] == pytest.approx(2475 * 12)
    assert parts["you"]["total"] == 0.0


def test_survivor_includes_delayed_credits(couple):
    # You delayed to 70: $3,000 * 1.24 = $3,720/mo passes to the survivor.
    parts = cfg.social_security_components_by_person(72, 70, you_alive=False)
    assert parts["partner"]["total"] == pytest.approx(3720 * 12)


def test_survivor_of_unclaimed_deceased_past_fra(couple):
    # You would have claimed at 70 but died at 69 unclaimed: PIA plus
    # delayed credits to 69 = $3,000 * 1.16.
    couple.setattr(cfg, "PARTNER_SS_CLAIM_AGE", 67)
    parts = cfg.social_security_components_by_person(69, 70, you_alive=False)
    assert parts["partner"]["total"] == pytest.approx(3000 * 1.16 * 12)


def test_survivor_early_claim_reduction(couple):
    # Partner is 60 (you 65), survivor FRA 67: 71.5% of the base.
    # You claimed at 62 (RIB-LIM base 82.5% of $3,000 = $2,475).
    couple.setattr(cfg, "PARTNER_AGE", 55)
    parts = cfg.social_security_components_by_person(65, 62, you_alive=False)
    assert parts["partner"]["total"] == pytest.approx(2475 * 0.715 * 12)
    assert cfg.ss_survivor_factor(59) == 0.0
    assert cfg.ss_survivor_factor(60) == pytest.approx(0.715)
    assert cfg.ss_survivor_factor(67) == pytest.approx(1.0)


def test_no_survivor_for_unmarried_partner(couple):
    couple.setattr(cfg, "FILING_STATUS", "Single")
    parts = cfg.social_security_components_by_person(70, 67, you_alive=False)
    # Partner keeps only their own $1,000/mo; no spousal, no survivor.
    assert parts["partner"]["total"] == pytest.approx(1000 * 12)
    assert parts["partner"]["survivor"] == 0.0


def test_survivor_keeps_larger_own_benefit(couple):
    couple.setattr(cfg, "YOUR_SS_MONTHLY_FRA", 1000)
    couple.setattr(cfg, "PARTNER_SS_MONTHLY_FRA", 3000)
    parts = cfg.social_security_components_by_person(70, 67, you_alive=False)
    assert parts["partner"]["total"] == pytest.approx(3000 * 12)
    assert parts["partner"]["survivor"] == 0.0


# --- Earnings-test credit-back, per component ------------------------------

def test_arf_does_not_overcredit_late_spousal_topup(couple):
    # Partner (PIA $500) claims at 62 and works at $95k to 67: their own
    # $350/mo is fully withheld 62-66, so at FRA it is recomputed as a
    # claim at 67 = $500/mo. The spousal top-up (half of your $4,000 PIA
    # less their $500 = $1,500/mo) only starts when you claim at 70, was
    # never withheld, and must stay $1,500 -- scaling the whole check by
    # the own-benefit ratio (1/0.70) would pay $2,643/mo instead of
    # $2,000/mo.
    couple.setattr(cfg, "YOUR_SS_MONTHLY_FRA", 4000)
    couple.setattr(cfg, "PARTNER_SS_MONTHLY_FRA", 500)
    couple.setattr(cfg, "SS_CLAIM_AGE", 70)
    couple.setattr(cfg, "PARTNER_SS_CLAIM_AGE", 62)
    couple.setattr(cfg, "PARTNER_SALARY", 95_000)
    couple.setattr(cfg, "PARTNER_BASE_SALARY", 95_000)
    couple.setattr(cfg, "PARTNER_BONUS_AMOUNT", 0)
    couple.setattr(cfg, "PARTNER_RSU_AMOUNT", 0)
    couple.setattr(cfg, "PARTNER_SALARY_GROWTH_RATE", 0.0)
    couple.setattr(cfg, "PARTNER_RETIREMENT_AGE", 67)
    year = sim.social_security_for_year(70, 70)
    assert year["partner"] == pytest.approx(2000 * 12)
    assert year["you"] == pytest.approx(4000 * 1.24 * 12)


def test_earnings_test_uses_own_fra():
    # FRA 66y10m: age 66 is the FRA year ($1-in-$3 above $65,160),
    # age 67 nothing is withheld.
    fra = 66 + 10 / 12
    assert cfg.ss_earnings_test_withholding(20_000, 80_160, 66, fra=fra) == \
        pytest.approx(5_000)
    assert cfg.ss_earnings_test_withholding(20_000, 500_000, 67, fra=fra) == 0.0


# --- Taxable SS: per return, and the state rule in working years -----------

def test_working_year_state_ss_rule():
    # California exempts Social Security; Montana taxes it. Taxable SS
    # passed as its own income type must not raise CA state tax.
    base = cfg.working_year_taxes(100_000, status="S", partner=False,
                                  state="CA", your_age=67)
    with_ss = cfg.working_year_taxes(100_000, your_ss_taxable=20_000,
                                     status="S", partner=False,
                                     state="CA", your_age=67)
    assert with_ss["state"] == pytest.approx(base["state"])
    assert with_ss["federal"] > base["federal"]
    assert with_ss["you"]["agi"] - base["you"]["agi"] == pytest.approx(20_000)
    mt_base = cfg.working_year_taxes(100_000, status="S", partner=False,
                                     state="MT", your_age=67)
    mt_ss = cfg.working_year_taxes(100_000, your_ss_taxable=20_000,
                                   status="S", partner=False,
                                   state="MT", your_age=67)
    assert mt_ss["state"] > mt_base["state"]


def test_two_returns_tax_each_benefit_on_its_own_return(couple):
    # Unmarried couple, both 67 claiming at 67, no wages: each benefit's
    # taxable part is the provisional-income rule on that person's own
    # return (Single thresholds $25k/$34k), not the household total on
    # the primary's return.
    for k, v in {"YOUR_AGE": 67, "PARTNER_AGE": 67,
                 "YOUR_BIRTH_YEAR": 1960, "PARTNER_BIRTH_YEAR": 1960,
                 "FILING_STATUS": "Single", "STATE_CHOICE": "CA",
                 "YOUR_COMPENSATION_BY_AGE": {}, "PARTNER_SALARY": 0,
                 "PARTNER_BASE_SALARY": 0, "PARTNER_BONUS_AMOUNT": 0,
                 "PARTNER_RSU_AMOUNT": 0, "YOUR_OTHER_INCOME": 0,
                 "PARTNER_OTHER_INCOME": 0}.items():
        couple.setattr(cfg, k, v)
    cf = sim.working_year_cashflow(67)
    # You: $36,000 benefits, provisional $18,000 <= $25,000 -> $0 taxable.
    # Partner: $12,000 benefits, provisional $6,000 -> $0 taxable.
    assert cf["social_security_you"] == pytest.approx(36_000)
    assert cf["social_security_partner"] == pytest.approx(12_000)
    assert cf["social_security_taxable_you"] == pytest.approx(0.0)
    assert cf["social_security_taxable_partner"] == pytest.approx(0.0)
    assert cf["your_agi"] == pytest.approx(0.0)
    assert cf["partner_agi"] == pytest.approx(0.0)
    # Untaxed benefits arrive as each person's own cash.
    assert cf["your_take_home"] == pytest.approx(36_000)
    assert cf["partner_take_home"] == pytest.approx(12_000)


def test_sidebar_taxes_include_claimed_ss(monkeypatch):
    from utils.derived import compute_taxes, compute_total_income
    monkeypatch.setattr(cfg, "CURRENT_YEAR", 2026)
    ov = {"YOUR_AGE": 67, "PARTNER_AGE": 0, "YOUR_BASE_SALARY": 100_000,
          "FILING_STATUS": "Single", "STATE_CHOICE": "CA",
          "SS_CLAIM_AGE": 67, "YOUR_SS_MONTHLY_FRA": 2000}
    # Born 1959 (age 67 in 2026): FRA 66y10m, claiming at 67 earns two
    # months of delayed credit: $2,000 * 1.01333 * 12 = $24,320/yr.
    assert compute_total_income(ov) == 124_320
    with_ss = compute_taxes(ov)
    without = compute_taxes({**ov, "INCLUDE_SOCIAL_SECURITY": False})
    assert with_ss["federal"] > without["federal"]
    # California exempts SS: state tax unchanged by the benefit.
    assert with_ss["state"] == pytest.approx(without["state"])


# --- Pension robustness -----------------------------------------------------

def test_pension_start_age_zero_and_none_shares(couple):
    couple.setattr(cfg, "YOUR_PENSION_MONTHLY", 1000)
    couple.setattr(cfg, "YOUR_PENSION_START_AGE", 0)
    couple.setattr(cfg, "YOUR_PENSION_COLA_PCT", cfg.INFLATION_RATES["general"])
    couple.setattr(cfg, "YOUR_PENSION_TAXABLE_PCT", None)
    got = cfg.pension_by_person(30)["you"]
    assert got["gross"] == pytest.approx(12_000)
    assert got["taxable"] == pytest.approx(12_000)
    couple.setattr(cfg, "YOUR_PENSION_SURVIVOR_PCT", None)
    survivor = cfg.pension_by_person(30, you_alive=False)["partner"]
    assert survivor["gross"] == pytest.approx(6_000)   # default 50% share
