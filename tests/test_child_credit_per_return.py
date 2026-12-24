"""Child tax credit utilization per return (2026 Schedule 8812 / IRC 24).

Expected values are worked independently from the 2026 tables, not from the
code under test:
  Single std deduction $16,100; brackets 10% to $12,400, 12% to $50,400,
  22% to $105,700, 24% to $201,775, 32% above.
  MFJ std deduction $32,200; brackets 10% to $24,800, 12% to $100,800,
  22% to $211,400.
  Credit $2,200/child under 17; refundable <= $1,700/child and
  15% of earned income over $2,500; phase-out $50 per $1,000 (or part) of
  MAGI over $200k (single/HOH) / $400k (MFJ).
State is TX (no state income tax) unless the state credit is the point.
"""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.account_simulation import (  # noqa: E402
    Account,
    AccountPortfolio,
    AccountType,
    simulate_retirement_year,
)

# Single, $90k wages: taxable 73,900 ->
# 1,240 + 38,000*.12 + 23,500*.22 = 1,240 + 4,560 + 5,170 = 10,970.
SINGLE_90K_TAX = 10_970.0
# Single, $250k: taxable 233,900 -> 1,240 + 4,560 + 55,300*.22
# + 96,075*.24 + 32,125*.32 = 1,240+4,560+12,166+23,058+10,280 = 51,304.
SINGLE_250K_TAX = 51_304.0


def _working(your, partner_wages, **kw):
    kw.setdefault("state", "TX")
    return cfg.working_year_taxes(your, partner_wages, **kw)


# ---------------------------------------------------------------------------
# Working years: assignment across two returns (unmarried)
# ---------------------------------------------------------------------------

def test_unmarried_retired_primary_working_partner_gets_the_credit():
    """You earn nothing, partner $90k, 2 kids: the whole $4,400 is usable
    on the partner's return. Fixed on yours it was $0 (no tax, no earned
    income) and the household paid the full $10,970."""
    t = _working(0, 90_000, partner=True, status="Single", children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 0, "partner": 2}
    assert t["child_credit"] == pytest.approx(4_400)
    assert t["federal"] == pytest.approx(SINGLE_90K_TAX - 4_400)
    assert t["partner"]["federal"] == pytest.approx(SINGLE_90K_TAX - 4_400)
    assert t["you"]["federal"] == pytest.approx(0.0)


def test_unmarried_low_earner_primary_does_not_waste_the_credit():
    """You $20k (tax $390, refundable room 15%*17,500=$2,625), partner $90k.
    On yours the credit pays $390+$2,625=$3,015 of $4,400; on the
    partner's it pays all $4,400. Household federal = 390 + 10,970-4,400."""
    t = _working(20_000, 90_000, partner=True, status="Single",
                 children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 0, "partner": 2}
    assert t["federal"] == pytest.approx(390 + SINGLE_90K_TAX - 4_400)


def test_unmarried_siblings_split_when_refundable_room_is_the_limit():
    """Both earn $10k (no tax either return), 2 kids. All on one return:
    refundable 15%*(10,000-2,500) = $1,125. Split one each: $1,125 twice."""
    t = _working(10_000, 10_000, partner=True, status="Single",
                 children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 1, "partner": 1}
    assert t["federal"] == pytest.approx(-2_250)


def test_unmarried_phaseout_pushes_children_to_the_lower_income_return():
    """You $250k: phase-out $50*50 = $2,500, so 2 kids are worth $1,900 on
    yours and $4,400 on the partner's ($90k)."""
    t = _working(250_000, 90_000, partner=True, status="Single",
                 children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 0, "partner": 2}
    assert t["federal"] == pytest.approx(
        SINGLE_250K_TAX + SINGLE_90K_TAX - 4_400)


def test_unmarried_equal_returns_keep_children_on_yours():
    """Tie-break: both $90k, the credit is worth $4,400 either way and the
    historical assignment (yours) is kept, so nothing changes."""
    t = _working(90_000, 90_000, partner=True, status="Single",
                 children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 2, "partner": 0}
    assert t["federal"] == pytest.approx(2 * SINGLE_90K_TAX - 4_400)


def test_hoh_return_keeps_a_child_for_its_status():
    """Head of household needs a qualifying person: with 2 kids and no
    income of your own, one stays on yours (worth $0 there) and one moves
    to the partner ($2,200). Statuses are not re-optimized."""
    t = _working(0, 90_000, partner=True, status="HOH", children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 1, "partner": 1}
    assert t["federal"] == pytest.approx(SINGLE_90K_TAX - 2_200)


def test_state_dependent_credit_follows_the_child():
    """CA dependent exemption credit is $491/child (2026 table): moving
    both children to the working partner moves the state credit too, so
    it is not discarded on the retired primary's empty return."""
    kw = dict(partner=True, status="Single", state="CA")
    two = cfg.working_year_taxes(0, 90_000, children_under_17=2, **kw)
    none = cfg.working_year_taxes(0, 90_000, children_under_17=0, **kw)
    assert two["child_credit_allocation"] == {"you": 0, "partner": 2}
    assert none["state"] - two["state"] == pytest.approx(2 * 491)


# ---------------------------------------------------------------------------
# Working years: one return (MFJ / single), earned income, MFS
# ---------------------------------------------------------------------------

def test_mfj_one_working_refundable_cap_leaves_a_remainder():
    """MFJ, partner $30k, 2 kids: tax $0 after the $32,200 deduction,
    refundable capped at $1,700*2 = $3,400 of the $4,400. The other
    $1,000 is the remainder portfolio income must be able to absorb."""
    t = _working(0, 30_000, partner=True, status="MFJ", children_under_17=2)
    assert t["child_credit"] == pytest.approx(3_400)
    assert t["federal"] == pytest.approx(-3_400)


def test_mfj_both_working_full_credit():
    """MFJ $90k+$90k: taxable 147,800 -> 2,480 + 76,000*.12 + 47,000*.22
    = 2,480+9,120+10,340 = 21,940; less $4,400."""
    t = _working(90_000, 90_000, partner=True, status="MFJ",
                 children_under_17=2)
    assert t["child_credit_allocation"] == {"you": 2, "partner": 0}
    assert t["federal"] == pytest.approx(21_940 - 4_400)


def test_earned_income_is_box1_wages_not_gross_pay():
    """$20k wages with $15k pre-tax 401(k): earned income is $5,000, so
    the refundable part is 15%*(5,000-2,500) = $375, not the $2,625 that
    gross pay would give. Same for a payroll HSA contribution."""
    t = _working(20_000, 0, partner=False, status="Single",
                 children_under_17=2, your_401k=15_000)
    assert t["you"]["earned_income"] == pytest.approx(5_000)
    assert t["federal"] == pytest.approx(-375)
    h = _working(20_000, 0, partner=False, status="Single",
                 children_under_17=2, your_hsa=15_000)
    assert h["federal"] == pytest.approx(-375)


def test_pension_and_other_income_are_not_earned_income():
    """$60k of pension/other income, no wages: tax is offset
    nonrefundably, but nothing is refundable. Single taxable 43,900 ->
    1,240 + 31,500*.12 = 5,020; less $4,400 = $620, never below zero."""
    t = _working(0, 0, partner=False, status="Single", children_under_17=2,
                 your_pension=60_000)
    assert t["federal"] == pytest.approx(620)
    low = _working(0, 0, partner=False, status="Single", children_under_17=2,
                   your_other=20_000)
    assert low["federal"] == pytest.approx(390 - 390)  # tax $390, no refund


def test_married_filing_separately_is_rejected_not_treated_as_joint():
    with pytest.raises(ValueError, match="not modeled"):
        cfg.child_tax_credit(2, 10_000, 90_000, 90_000, "MFS")
    with pytest.raises(ValueError, match="not modeled"):
        _working(90_000, 90_000, partner=True, status="MFS",
                 children_under_17=2)


def test_three_child_payroll_alternative_primitive():
    """Schedule 8812 Part II-B: 3 kids, earned $4,000 -> 15% formula
    $225; payroll taxes 7.65%*4,000 = $306 wins, reduced by any EITC."""
    assert cfg.child_tax_credit(3, 0, 4_000, 4_000, "Single") == pytest.approx(225)
    assert cfg.child_tax_credit(3, 0, 4_000, 4_000, "Single",
                                payroll_taxes=306) == pytest.approx(306)
    assert cfg.child_tax_credit(3, 0, 4_000, 4_000, "Single",
                                payroll_taxes=306, eitc=100) == pytest.approx(225)
    # Two children never get Part II-B.
    assert cfg.child_tax_credit(2, 0, 4_000, 4_000, "Single",
                                payroll_taxes=306) == pytest.approx(225)


# ---------------------------------------------------------------------------
# Portfolio tax: mixed working/retired and both retired
# ---------------------------------------------------------------------------

def _portfolio(status, kids, earned=None):
    cfg.YOUR_AGE = 45
    cfg.PARTNER_AGE = 45
    cfg.FILING_STATUS = status
    cfg.CHILDREN = [{"years_until_birth": -5}] * kids
    p = AccountPortfolio()
    p.accounts = {"cash": Account(name="cash", account_type=AccountType.CASH,
                                  balance=500_000, owner="you")}
    p.home_equity = 0.0
    p.update_ages(45)
    p.child_credit_in_portfolio_tax = True
    if earned:
        p.child_credit_earned_income = earned
    return p


def test_mfj_working_partner_remainder_offsets_conversion_tax():
    """MFJ: partner wages $30k (AGI seeded), you convert $100k. Whole year
    ordinary $130k, taxable $97,800 -> 2,480 + 73,000*.12 = $11,240;
    credit the full $4,400 -> $6,840. Wage tax already paid -$3,400
    (refundable cap), so the conversion books $10,240: its $11,240 gross
    tax less the $1,000 remainder the wage tax could not absorb. Before,
    that $1,000 was discarded."""
    p = _portfolio("Married filing jointly", 2,
                   earned={"you": 0.0, "partner": 30_000.0})
    p.year_ordinary_income = 30_000.0
    tax, niit = p._marginal_federal("you", ordinary=100_000)
    assert niit == 0.0
    assert tax == pytest.approx(10_240)
    assert -3_400 + tax == pytest.approx(6_840)


def test_portfolio_income_phases_the_credit_out():
    """MFJ wages $380k seeded + $50k gains: MAGI $430k phases the credit
    down by $50*30 = $1,500, so 2 kids are worth $2,900, not $4,400.
    The wage-only claim over-claimed by $1,500; the marginal booking
    claws it back."""
    p = _portfolio("Married filing jointly", 2,
                   earned={"you": 380_000.0, "partner": 0.0})
    with_credit, _ = p._federal_year_tax("you", 380_000, 50_000)
    p.child_credit_in_portfolio_tax = False
    without, _ = p._federal_year_tax("you", 380_000, 50_000)
    assert without - with_credit == pytest.approx(2_900)


def test_unmarried_both_retired_partner_draw_absorbs_credit():
    """Both retired, partner draws $100k, you draw nothing: the credit
    moves to the partner's return. Tax $13,170 (taxable $83,900:
    1,240+4,560+33,500*.22) less $4,400 = $8,770; yours stays $0.
    Fixed on yours, the $4,400 was discarded."""
    p = _portfolio("Single", 2)
    partner_tax, _ = p._federal_year_tax("partner", 100_000, 0.0)
    you_tax, _ = p._federal_year_tax("you", 0.0, 0.0)
    assert partner_tax == pytest.approx(8_770)
    assert you_tax == pytest.approx(0.0)


def test_unmarried_both_retired_siblings_split_across_draws():
    """Each draws $30k (tax $1,420 each), no earned income: split one
    child each and both taxes are fully offset ($1,420 of each $2,200
    used); all on one return leaves the other $1,420 owing."""
    p = _portfolio("Single", 2)
    p.year_ordinary_income = 60_000.0
    p.year_partner_income = 30_000.0
    you_tax, _ = p._federal_year_tax("you", 30_000, 0.0)
    partner_tax, _ = p._federal_year_tax("partner", 30_000, 0.0)
    assert you_tax == pytest.approx(0.0)
    assert partner_tax == pytest.approx(0.0)


def test_allocation_flip_claws_back_instead_of_double_counting():
    """Sequential events, unmarried, 2 kids, no earned income. You draw
    $90k first: books $10,970-$4,400 = $6,570. Partner then draws $250k:
    the children move to the partner (your MAGI is fine but the partner's
    tax can absorb them; here both can, so they stay -- use phase-out:
    partner $250k phases out, so instead you draw the $250k second).
    Final household tax must equal the whole-year figure exactly."""
    p = _portfolio("Single", 2)
    first, _ = p._marginal_federal("partner", ordinary=90_000)
    assert first == pytest.approx(SINGLE_90K_TAX - 4_400)
    p.year_ordinary_income += 90_000
    p.year_partner_income += 90_000
    # You now draw $250k: at $250k MAGI your credit would phase down to
    # $1,900, so the children stay with the partner and your draw books
    # its full gross tax; the household total is the whole-year figure.
    second, _ = p._marginal_federal("you", ordinary=250_000)
    assert second == pytest.approx(SINGLE_250K_TAX)
    assert first + second == pytest.approx(
        SINGLE_250K_TAX + SINGLE_90K_TAX - 4_400)


def test_allocation_flip_to_partner_books_the_clawback():
    """You draw $90k (credit on yours), then the partner draws $90k and
    you draw $160k more (MAGI $250k, credit on yours down to $1,900):
    the children flip to the partner and the flip's clawback is inside
    the booked marginal, so the total is still the whole-year tax."""
    p = _portfolio("Single", 2)
    booked = 0.0
    for owner, amount in (("you", 90_000), ("partner", 90_000),
                          ("you", 160_000)):
        tax, _ = p._marginal_federal(owner, ordinary=amount)
        booked += tax
        p.year_ordinary_income += amount
        if owner == "partner":
            p.year_partner_income += amount
    # Whole year: you $250k gross $51,304, partner $90k gross $10,970,
    # credit $4,400 on the partner.
    assert booked == pytest.approx(
        SINGLE_250K_TAX + SINGLE_90K_TAX - 4_400)


def test_credit_offsets_gain_tax_but_not_niit():
    """MFJ, 1 kid, $300k gains, no ordinary income. Deduction shelters
    $32,200 of gains; taxable gains $267,800, of which $98,900 at 0% and
    $168,900 at 15% = $25,335. Credit $2,200 -> $23,135. NIIT is
    3.8% * min($300k, $300k-$250k) = $1,900, not offset."""
    p = _portfolio("Married filing jointly", 1)
    tax, niit = p._federal_year_tax("you", 0.0, 300_000)
    assert tax == pytest.approx(23_135)
    assert niit == pytest.approx(1_900)


def test_both_retired_no_refundable_payout():
    """No earned income: the credit floors tax at zero on either return,
    it never pays out."""
    p = _portfolio("Single", 2)
    tax, _ = p._federal_year_tax("partner", 20_000, 0.0)
    assert tax == pytest.approx(0.0)


def test_retirement_year_partner_working_keeps_credit_on_incrementally():
    """simulate_retirement_year with a working partner: the credit stays
    on in the portfolio tax (booking only the increment past the wage
    claim), with the partner's earned income seeded."""
    p = _portfolio("Married filing jointly", 1)
    assert simulate_retirement_year(
        p, 45, 10_000, 0.0, retirement_age=45,
        partner_income=50_000, partner_magi=60_000, partner_working=True)
    assert p.child_credit_in_portfolio_tax is True
    assert p.child_credit_earned_income["partner"] == pytest.approx(60_000)

    p2 = _portfolio("Married filing jointly", 1)
    assert simulate_retirement_year(p2, 45, 10_000, 0.0, retirement_age=45)
    assert p2.child_credit_in_portfolio_tax is True
    assert p2.child_credit_earned_income == {"you": 0.0, "partner": 0.0}
