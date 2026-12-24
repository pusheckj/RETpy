"""Independent 2026 tax benchmarks: ten household scenarios, hand-computed.

Every expected figure below is arithmetic on the published 2026 rules, worked
out in the test comments -- nothing is read back from RETpy's own tables, so a
wrong bracket, deduction, threshold or rate in the engine fails here instead
of being ratified. Tax year is 2026 throughout (``years_from_start=0``), the
engine's baseline year; plan years after that hold CPI-indexed figures flat in
today's dollars and decay the unindexed thresholds, which these benchmarks
deliberately do not test.

Sources
-------
* Federal brackets, standard deduction (and 65+ add-on), LTCG 0/15/20%
  thresholds, child tax credit $2,200 / refundable $1,700:
  IRS Rev. Proc. 2025-32 (2026 inflation adjustments).
* Senior deduction $6,000 per person 65+, 6% phase-out above MAGI
  $75,000 single / $150,000 joint, tax years 2025-2028, married couples must
  file jointly: 26 U.S.C. 151(d)(5)(C); IRS FS-2025-03.
* Payroll: Social Security 6.2% to the 2026 wage base $184,500 (SSA 2026 COLA
  fact sheet), Medicare 1.45% uncapped, Additional Medicare Tax 0.9% above
  $250,000 joint / $200,000 other (IRS Form 8959 instructions, 2026).
  401(k) deferrals are FICA wages; payroll HSA contributions are not.
* NIIT 3.8% of the lesser of net investment income and MAGI over
  $250,000 joint / $200,000 other: 26 U.S.C. 1411; IRS Topic No. 559.
* Taxable Social Security: provisional income (other AGI + half of benefits),
  base amounts $32,000/$44,000 joint and $25,000/$34,000 single, up to 85%
  taxable: 26 U.S.C. 86; IRS Publication 915 worksheet.
* California: FTB Tax News October 2026 (2026 indexing) -- standard deduction
  $5,900 single / $11,800 joint, exemption credits $158 personal / $491
  dependent, rate schedules X/Y; SDI 1.3% of all wages, no cap (EDD 2026
  Employer's Guide DE 44). 401(k) deferrals lower CA taxable wages but not
  SDI wages; HSA contributions lower neither CA base.
* North Carolina: flat 3.99% for 2026, standard deduction $12,750 single /
  $25,500 joint (NCDOR NC-30, 2026 withholding tables). Capital gains are
  ordinary income; Social Security is exempt; the federal senior deduction
  does not lower NC tax. NC's per-child deduction is NOT modeled by RETpy, so
  the children scenario uses California, whose dependent credit is modeled.

Assumptions stated once: standard deduction (no itemizing), no credits other
than the child tax credit and CA exemption credits (the earned-income credit
is out of RETpy's scope by design, docs/TAX_MODEL.md section 1, so the
refundable-credit sub-case is a CTC-only figure), no AMT, no local taxes, no
dividend/interest tax drag (brokerage growth is taxed as long-term gain on
sale), all gains long-term, ages are whole years at year end.
"""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from retirement_sim import account_simulation as sim  # noqa: E402
from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.account_simulation import (  # noqa: E402
    Account,
    AccountPortfolio,
    AccountType,
)


@pytest.fixture(autouse=True)
def year_2026(monkeypatch):
    monkeypatch.setattr(cfg, "CURRENT_YEAR", 2026)
    monkeypatch.setattr(cfg, "MODEL_SENIOR_DEDUCTION", True)
    monkeypatch.setattr(cfg, "MODEL_CHILD_TAX_CREDIT", True)
    monkeypatch.setattr(cfg, "CHILDREN", [])


def _working(**kw):
    kw.setdefault("children_under_17", 0)
    kw.setdefault("years_from_start", 0.0)
    return cfg.working_year_taxes(**kw)


def _portfolio(monkeypatch, status, age, partner_age=0, state="NC"):
    for key, value in {"FILING_STATUS": status, "YOUR_AGE": age,
                       "PARTNER_AGE": partner_age, "STATE_CHOICE": state,
                       "RETIREMENT_STATE_CHOICE": None,
                       "INCLUDE_SOCIAL_SECURITY": True}.items():
        monkeypatch.setattr(cfg, key, value, raising=False)
    pf = AccountPortfolio()
    pf.accounts = {}
    pf.home_equity = 0.0
    pf.update_ages(age)
    pf.reset_yearly_income()
    return pf


def _check(t, agi, federal, state, payroll, total):
    """AGI, federal income tax, state tax (incl. state payroll), FICA, total."""
    assert t["you"]["agi"] + t["partner"]["agi"] == pytest.approx(agi)
    assert t["federal"] == pytest.approx(federal)
    assert t["state"] == pytest.approx(state)
    assert t["fica"] == pytest.approx(payroll)
    assert t["total"] == pytest.approx(total)
    assert total == pytest.approx(federal + state + payroll)


# ---------------------------------------------------------------------------
# 1. Single worker (California, pre-tax 401(k))
# ---------------------------------------------------------------------------
def test_01_single_worker_california():
    # Wages 100,000, 401(k) 10,000, age 40, no children.
    # AGI 90,000; federal deduction 16,100 -> taxable 73,900:
    #   10% x 12,400 + 12% x 38,000 + 22% x 23,500 = 1,240+4,560+5,170 = 10,970.
    # CA taxable 90,000-5,900 = 84,100 (Schedule X):
    #   114.56+314.02+628.16+998.22+1,255.92+9.3% x 8,903 = 4,138.859,
    #   less $158 personal credit = 3,980.859; SDI 1.3% x 100,000 = 1,300
    #   (the 401(k) deferral is still SDI wages) -> state 5,280.859.
    # FICA on full wages: 6.2% x 100,000 + 1.45% x 100,000 = 7,650.
    t = _working(your_wages=100_000, your_401k=10_000, status="S", partner=False,
                 state="CA", your_age=40)
    assert 90_000 - 16_100 == 73_900
    _check(t, agi=90_000, federal=10_970.0, state=5_280.859, payroll=7_650.0,
           total=23_900.859)
    assert t["state_payroll"] == pytest.approx(1_300.0)


# ---------------------------------------------------------------------------
# 2. Married filing jointly, one income (North Carolina)
# ---------------------------------------------------------------------------
def test_02_mfj_one_income():
    # Wages 150,000 (one earner), both 40, no deferrals, no children.
    # AGI 150,000; deduction 32,200 -> taxable 117,800:
    #   2,480 + 12% x 76,000 + 22% x 17,000 = 2,480+9,120+3,740 = 15,340.
    # NC: (150,000-25,500) x 3.99% = 4,967.55.
    # FICA one earner: 6.2% x 150,000 + 1.45% x 150,000 = 11,475
    #   (under the 184,500 wage base; no Additional Medicare Tax under 250,000).
    t = _working(your_wages=150_000, partner_wages=0, status="MFJ", partner=True,
                 state="NC", your_age=40, partner_age=40)
    assert 150_000 - 32_200 == 117_800
    _check(t, agi=150_000, federal=15_340.0, state=4_967.55, payroll=11_475.0,
           total=31_782.55)


# ---------------------------------------------------------------------------
# 3. Married filing jointly, two incomes (North Carolina)
# ---------------------------------------------------------------------------
def test_03_mfj_two_incomes():
    # Wages 100,000 + 80,000, both 40. Same household pay as scenario 4's
    # joint counterpart below would be; here the split is even-ish.
    # AGI 180,000; taxable 147,800:
    #   2,480 + 9,120 + 22% x 47,000 = 21,940.
    # NC: (180,000-25,500) x 3.99% = 6,164.55.
    # FICA: each earner under the wage base, so 7.65% x 180,000 = 13,770.
    t = _working(your_wages=100_000, partner_wages=80_000, status="MFJ",
                 partner=True, state="NC", your_age=40, partner_age=40)
    assert 180_000 - 32_200 == 147_800
    _check(t, agi=180_000, federal=21_940.0, state=6_164.55, payroll=13_770.0,
           total=41_874.55)


# ---------------------------------------------------------------------------
# 4. Unmarried couple: two separate Single returns (North Carolina)
# ---------------------------------------------------------------------------
def test_04_unmarried_two_returns():
    # Wages 150,000 + 30,000, both 40, not married: two Single returns.
    # You: taxable 150,000-16,100 = 133,900 ->
    #   1,240+4,560+22% x 55,300+24% x 28,200 = 24,734.
    # Partner: taxable 30,000-16,100 = 13,900 -> 1,240+12% x 1,500 = 1,420.
    # Federal 26,154 -- 4,214 more than the same 180,000 on one joint return
    # (scenario 3's federal figure at a different split is not the comparator;
    # joint at 180,000 is 21,940 either way the pay is split).
    # NC: (150,000-12,750 + 30,000-12,750) x 3.99% = 154,500 x 3.99% = 6,164.55
    #   (flat rate and deductions that sum to the joint one: no state penalty).
    # FICA 7.65% x 180,000 = 13,770 (neither earner over the wage base or the
    #   200,000 Additional Medicare Tax line for a Single return).
    t = _working(your_wages=150_000, partner_wages=30_000, status="S",
                 partner=True, state="NC", your_age=40, partner_age=40)
    assert t["two_returns"] is True
    assert t["you"]["federal"] == pytest.approx(24_734.0)
    assert t["partner"]["federal"] == pytest.approx(1_420.0)
    _check(t, agi=180_000, federal=26_154.0, state=6_164.55, payroll=13_770.0,
           total=46_088.55)


# ---------------------------------------------------------------------------
# 5. Brokerage retiree: ordinary income plus a long-term gain (MFJ, NC, 62)
# ---------------------------------------------------------------------------
def test_05_brokerage_retiree(monkeypatch):
    # Both 62 (no 65+ add-on, no senior deduction). Other ordinary income
    # 60,000; sell a brokerage position for 160,000 with 80,000 basis, so an
    # 80,000 long-term gain. No wages, so no payroll tax.
    # AGI 140,000; deduction 32,200 -> taxable 107,800, of which ordinary
    # 27,800: 2,480+12% x 3,000 = 2,840. Gains stack from 27,800 to 107,800:
    # 0% up to the 98,900 threshold, 15% on the last 8,900 = 1,335.
    # Federal 4,175. MAGI 140,000 is under the 250,000 NIIT line: NIIT 0.
    # NC taxes the gain as ordinary income: (140,000-25,500) x 3.99% = 4,568.55.
    pf = _portfolio(monkeypatch, "MFJ", 62, partner_age=62)
    ordinary_tax = pf.calculate_marginal_tax_on_income(
        60_000, owner="you", retirement=True)
    pf.add_account(Account("brokerage", AccountType.TAXABLE, 160_000, "you",
                           cost_basis=80_000))
    gross, sale_tax = pf._withdraw_single_pass(160_000, your_age=62)
    assert gross == pytest.approx(160_000)
    assert pf.year_investment_income == pytest.approx(80_000)
    assert pf.total_niit_paid == pytest.approx(0.0)
    assert pf.total_state_taxes_paid == pytest.approx(4_568.55)
    total = ordinary_tax + sale_tax
    assert total - pf.total_state_taxes_paid == pytest.approx(4_175.0)  # federal
    assert total == pytest.approx(8_743.55)


# ---------------------------------------------------------------------------
# 6. Traditional IRA retiree (MFJ, NC, both 67: senior deduction in play)
# ---------------------------------------------------------------------------
def test_06_traditional_ira_retiree(monkeypatch):
    # Withdraw 100,000 from a traditional IRA, no other income, no wages.
    # AGI 100,000. Deduction: 32,200 + 2 x 1,650 (65+) + 2 x 6,000 senior
    # (MAGI 100,000 is under the 150,000 joint phase-out start) = 47,500.
    # Taxable 52,500: 2,480+12% x 27,700 = 5,804.
    # NC: the federal senior deduction does not apply; (100,000-25,500) x
    # 3.99% = 2,972.55. Payroll 0.
    pf = _portfolio(monkeypatch, "MFJ", 67, partner_age=67)
    pf.add_account(Account("ira", AccountType.TRADITIONAL_IRA, 200_000, "you"))
    gross, tax = pf._withdraw_single_pass(100_000, your_age=67)
    assert gross == pytest.approx(100_000)
    assert pf.get_standard_deduction("you", 100_000) == pytest.approx(47_500)
    assert pf.total_state_taxes_paid == pytest.approx(2_972.55)
    assert tax - pf.total_state_taxes_paid == pytest.approx(5_804.0)
    assert tax == pytest.approx(8_776.55)
    assert pf.total_early_withdrawal_penalties == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 7. Roth ladder: conversion year, then a qualified withdrawal (Single, NC)
# ---------------------------------------------------------------------------
def test_07_roth_ladder(monkeypatch):
    # Convert 60,000 at 55, no other income. A conversion is ordinary income
    # with no 10% early-withdrawal penalty.
    # AGI 60,000; deduction 16,100 -> taxable 43,900:
    #   1,240+12% x 31,500 = 5,020. NC: (60,000-12,750) x 3.99% = 1,885.275.
    pf = _portfolio(monkeypatch, "Single", 55)
    pf.add_account(Account("your_roth_ira", AccountType.ROTH_IRA, 0, "you"))
    pf.add_account(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                           100_000, "you"))
    monkeypatch.setattr(cfg, "ENABLE_ROTH_CONVERSION", True)
    monkeypatch.setattr(cfg, "ROTH_CONVERSION_STOP_AGE", 80, raising=False)
    monkeypatch.setattr(cfg, "ROTH_CONVERSION_MAX_ANNUAL", 60_000, raising=False)
    monkeypatch.setattr(cfg, "roth_conversion_target", lambda status=None: 1_000_000)
    converted, tax = pf.perform_roth_conversion(55)
    assert converted == pytest.approx(60_000)
    assert pf.total_state_taxes_paid == pytest.approx(1_885.275)
    assert tax - pf.total_state_taxes_paid == pytest.approx(5_020.0)
    assert tax == pytest.approx(6_905.275)
    assert pf.total_early_withdrawal_penalties == pytest.approx(0.0)

    # The other end of the ladder: a qualified Roth IRA withdrawal (59.5+
    # and the five-taxable-year clock seasoned -- here an opening balance
    # with unknown history, RETpy's stated seasoned assumption, ladder on)
    # is tax-free federally and in NC. 60,000 out at 67 costs 0.
    monkeypatch.setattr(cfg, "ROTH_LADDER_ENABLED", True, raising=False)
    pf2 = _portfolio(monkeypatch, "Single", 67)
    pf2.add_account(Account("your_roth_ira", AccountType.ROTH_IRA, 100_000, "you"))
    gross, tax2 = pf2._withdraw_single_pass(60_000, your_age=67)
    assert gross == pytest.approx(60_000)
    assert tax2 == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 8. Pension plus Social Security (MFJ, NC, both 67)
# ---------------------------------------------------------------------------
def test_08_pension_plus_social_security(monkeypatch):
    # Taxable pension 60,000; Social Security benefits 50,000; no wages.
    # Provisional income 60,000 + 25,000 = 85,000, above the 44,000 joint
    # adjusted base: taxable SS = min(85% x 50,000,
    # 85% x (85,000-44,000) + 6,000) = min(42,500, 40,850) = 40,850.
    # AGI 100,850; deduction 47,500 (as scenario 6; MAGI under 150,000) ->
    # taxable 53,350: 2,480+12% x 28,550 = 5,906.
    # NC exempts Social Security: (60,000-25,500) x 3.99% = 1,376.55.
    pf = _portfolio(monkeypatch, "MFJ", 67, partner_age=67)
    pension_tax = pf.calculate_marginal_tax_on_income(
        60_000, owner="you", retirement=True)
    ss_tax = sim._true_up_social_security_tax(pf, 50_000, 0.0)
    assert pf.year_ss_taxable["you"] == pytest.approx(40_850)
    assert pf.year_ordinary_income == pytest.approx(100_850)
    assert pf.total_state_taxes_paid == pytest.approx(1_376.55)
    total = pension_tax + ss_tax
    assert total - pf.total_state_taxes_paid == pytest.approx(5_906.0)
    assert total == pytest.approx(7_282.55)


# ---------------------------------------------------------------------------
# 9. Children: child tax credit, CA dependent credits, refundable part
# ---------------------------------------------------------------------------
def test_09_children_credits():
    # MFJ, one earner 90,000, both 40, two children under 17, California.
    # AGI 90,000; taxable 57,800: 2,480+12% x 33,000 = 6,440 before credits.
    # Child tax credit 2 x 2,200 = 4,400 (MAGI far under the 400,000 joint
    # phase-out start) -> federal 2,040.
    # CA taxable 90,000-11,800 = 78,200 (Schedule Y):
    #   229.12+628.04+4% x 23,886 = 1,812.60, less credits 316 personal +
    #   2 x 491 dependent = 1,298 -> 514.60; SDI 1.3% x 90,000 = 1,170.
    #   State 1,684.60. FICA 7.65% x 90,000 = 6,885.
    t = _working(your_wages=90_000, partner_wages=0, status="MFJ", partner=True,
                 state="CA", your_age=40, partner_age=40, children_under_17=2)
    assert 90_000 - 32_200 == 57_800
    _check(t, agi=90_000, federal=2_040.0, state=1_684.60, payroll=6_885.0,
           total=10_609.60)

    # Refundable part (additional child tax credit), CTC only -- the
    # earned-income credit is out of scope (see module docstring).
    # Head of household, wages 35,000, two children, Texas.
    # Taxable 35,000-24,150 = 10,850 -> tax 1,085. Credit 4,400: 1,085 used
    # against tax, refundable part min(4,400-1,085, 2 x 1,700,
    # 15% x (35,000-2,500)) = min(3,315, 3,400, 4,875) = 3,315.
    # Federal 1,085-4,400 = -3,315 (a net refund). FICA 7.65% x 35,000 =
    # 2,677.50, so the year's total tax is -637.50.
    t2 = _working(your_wages=35_000, status="HOH", partner=False, state="TX",
                  your_age=40, children_under_17=2)
    _check(t2, agi=35_000, federal=-3_315.0, state=0.0, payroll=2_677.50,
           total=-637.50)


# ---------------------------------------------------------------------------
# 10. NIIT and Additional Medicare Tax
# ---------------------------------------------------------------------------
def test_10a_additional_medicare_tax():
    # MFJ, one earner 300,000, both 40, NC, no deferrals or children.
    # AGI 300,000; taxable 267,800:
    #   2,480+9,120+22% x 110,600+24% x 56,400 = 49,468.
    # NC: (300,000-25,500) x 3.99% = 10,952.55.
    # FICA: Social Security capped, 6.2% x 184,500 = 11,439; Medicare
    # 1.45% x 300,000 = 4,350; Additional Medicare Tax 0.9% x (300,000 -
    # 250,000 joint threshold) = 450. Payroll 16,239.
    t = _working(your_wages=300_000, partner_wages=0, status="MFJ", partner=True,
                 state="NC", your_age=40, partner_age=40)
    assert 300_000 - 32_200 == 267_800
    _check(t, agi=300_000, federal=49_468.0, state=10_952.55, payroll=16_239.0,
           total=76_659.55)


def test_10b_niit(monkeypatch):
    # MFJ retirees, both 62, NC: ordinary income 200,000 plus a 100,000
    # long-term gain. MAGI 300,000.
    # Taxable 267,800, of which ordinary 167,800:
    #   2,480+9,120+22% x 67,000 = 26,340. Gains stack from 167,800 to
    #   267,800, all in the 15% band (0% ended at 98,900; 20% starts at
    #   613,700): 15,000. Income tax 41,340.
    # NIIT: 3.8% x min(100,000 net investment income, 300,000-250,000 MAGI
    # excess) = 3.8% x 50,000 = 1,900. Federal total 43,240.
    # NC: (300,000-25,500) x 3.99% = 10,952.55. Payroll 0 (no wages; the
    # Additional Medicare Tax does not apply to investment income).
    pf = _portfolio(monkeypatch, "MFJ", 62, partner_age=62)
    ordinary_tax = pf.calculate_marginal_tax_on_income(
        200_000, owner="you", retirement=True)
    gain_tax = pf._tax_home_sale_gain(100_000)
    assert pf.total_niit_paid == pytest.approx(1_900.0)
    assert pf.total_state_taxes_paid == pytest.approx(10_952.55)
    total = ordinary_tax + gain_tax
    assert total - pf.total_state_taxes_paid == pytest.approx(43_240.0)
    assert total == pytest.approx(54_192.55)
