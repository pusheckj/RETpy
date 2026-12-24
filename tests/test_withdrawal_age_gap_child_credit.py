"""Age-gap withdrawal order and the retirement-year child tax credit.

(24) The withdrawal waterfall split on the primary's age alone, so an
age-gap couple paid avoidable penalties: past the primary's 59.5 a younger
partner's penalized traditional account was drained (in dict order) before
the primary's penalty-free one, and before 59.5 Roth was drained before an
older partner's penalty-free traditional money.

(17) The child tax credit was working-years only, so retiring with a child
still under 17 silently lost the nonrefundable credit against tax on
withdrawals and conversions.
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


def _portfolio(accounts, your_age):
    p = AccountPortfolio()
    p.accounts = {name: Account(name=name, account_type=typ, balance=bal,
                                owner=owner)
                  for name, typ, owner, bal in accounts}
    p.home_equity = 0.0
    p.update_ages(your_age)
    return p


def _ages(your, partner):
    cfg.YOUR_AGE = your
    cfg.PARTNER_AGE = partner
    cfg.FILING_STATUS = "Married filing jointly"


# ---------------------------------------------------------------------------
# (24) age-gap partners
# ---------------------------------------------------------------------------

def test_younger_partner_traditional_not_drained_first():
    """Primary 62, partner 52: the partner's penalized 401(k) is listed
    first but must not be touched while the primary's penalty-free money
    covers the draw. Before the fix this paid a ~$5,900 penalty."""
    _ages(62, 52)
    p = _portfolio([
        ("partner_401k", AccountType.TRADITIONAL_401K, "partner", 100_000),
        ("your_401k", AccountType.TRADITIONAL_401K, "you", 100_000),
        ("your_roth", AccountType.ROTH_IRA, "you", 100_000),
    ], 62)
    gross, _cost = p.withdraw_tax_efficient(50_000, your_age=62)
    assert gross > 50_000                       # grossed up for income tax
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["partner_401k"].balance == 100_000
    assert p.accounts["your_401k"].balance < 100_000
    assert p.accounts["your_roth"].balance == 100_000


def test_older_partner_traditional_before_roth():
    """Primary 52, partner 62: the partner's penalty-free traditional money
    comes before Roth, as it would if the primary were 62."""
    _ages(52, 62)
    p = _portfolio([
        ("your_roth", AccountType.ROTH_IRA, "you", 100_000),
        ("partner_401k", AccountType.TRADITIONAL_401K, "partner", 100_000),
        ("your_401k", AccountType.TRADITIONAL_401K, "you", 100_000),
    ], 52)
    p.withdraw_tax_efficient(50_000, your_age=52)
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["partner_401k"].balance < 100_000
    assert p.accounts["your_roth"].balance == 100_000
    assert p.accounts["your_401k"].balance == 100_000


def test_penalized_traditional_still_after_roth():
    """Primary 62, partner 52, primary traditional exhausted: Roth is drawn
    before the partner's penalized traditional account."""
    _ages(62, 52)
    p = _portfolio([
        ("partner_401k", AccountType.TRADITIONAL_401K, "partner", 100_000),
        ("your_roth", AccountType.ROTH_IRA, "you", 100_000),
    ], 62)
    p.withdraw_tax_efficient(50_000, your_age=62)
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["your_roth"].balance == 50_000
    assert p.accounts["partner_401k"].balance == 100_000


def test_both_under_595_order_unchanged():
    """Both under 59.5: Roth still precedes penalized traditional."""
    _ages(52, 50)
    p = _portfolio([
        ("your_401k", AccountType.TRADITIONAL_401K, "you", 100_000),
        ("your_roth", AccountType.ROTH_IRA, "you", 100_000),
    ], 52)
    p.withdraw_tax_efficient(50_000, your_age=52)
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["your_roth"].balance == 50_000
    assert p.accounts["your_401k"].balance == 100_000


def test_rule_of_55_401k_before_roth_ira_after():
    """Rule of 55 makes the employer 401(k) penalty-free at 56, so it is
    drawn before Roth; the IRA (never Rule-of-55 eligible) stays after."""
    _ages(56, 56)
    cfg.RULE_OF_55_ENABLED = True
    p = _portfolio([
        ("your_roth", AccountType.ROTH_IRA, "you", 100_000),
        ("your_ira", AccountType.TRADITIONAL_IRA, "you", 100_000),
        ("your_401k", AccountType.TRADITIONAL_401K, "you", 100_000),
    ], 56)
    p.separation_age = 55.0
    p.withdraw_tax_efficient(50_000, your_age=56)
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["your_401k"].balance < 100_000
    assert p.accounts["your_roth"].balance == 100_000
    assert p.accounts["your_ira"].balance == 100_000


def test_hsa_drawn_from_owner_past_65_first():
    """Primary 66, partner 60: a non-medical HSA draw takes the primary's
    penalty-free HSA, not the partner's (20% penalty until their 65)."""
    _ages(66, 60)
    p = _portfolio([
        ("partner_hsa", AccountType.HSA, "partner", 100_000),
        ("your_hsa", AccountType.HSA, "you", 100_000),
    ], 66)
    p.withdraw_tax_efficient(50_000, your_age=66)
    assert p.total_early_withdrawal_penalties == 0.0
    assert p.accounts["partner_hsa"].balance == 100_000
    assert p.accounts["your_hsa"].balance < 100_000


# ---------------------------------------------------------------------------
# (17) child tax credit in retirement
# ---------------------------------------------------------------------------

def _retired_with_young_child():
    _ages(45, 45)
    cfg.CHILDREN = [{"years_until_birth": -5}]     # 5 years old now
    p = _portfolio([
        ("your_401k", AccountType.TRADITIONAL_401K, "you", 500_000),
    ], 45)
    return p


def test_retirement_child_credit_offsets_withdrawal_tax():
    p = _retired_with_young_child()
    tax_without, _ = p._federal_year_tax("you", 100_000, 0.0)
    p.child_credit_in_portfolio_tax = True
    tax_with, _ = p._federal_year_tax("you", 100_000, 0.0)
    assert tax_without - tax_with == pytest.approx(
        cfg.CHILD_TAX_CREDIT_PER_CHILD)


def test_retirement_child_credit_is_nonrefundable_only():
    """No earned income in retirement: the credit floors tax at zero, it
    does not pay out the refundable part."""
    p = _retired_with_young_child()
    p.child_credit_in_portfolio_tax = True
    tax, _ = p._federal_year_tax("you", 40_000, 0.0)
    assert 0.0 <= tax < cfg.CHILD_TAX_CREDIT_PER_CHILD
    small_tax, _ = p._federal_year_tax("you", 32_000, 0.0)
    assert small_tax == 0.0


def test_retirement_child_credit_phases_out_and_ages_out():
    p = _retired_with_young_child()
    p.child_credit_in_portfolio_tax = True
    # MAGI far above the joint phase-out start: no credit left.
    tax_high, _ = p._federal_year_tax("you", 600_000, 0.0)
    p.child_credit_in_portfolio_tax = False
    tax_high_no_credit, _ = p._federal_year_tax("you", 600_000, 0.0)
    assert tax_high == tax_high_no_credit
    # Child turns 17 (12 years on): no longer counted.
    p.child_credit_in_portfolio_tax = True
    p.update_ages(57)
    assert p.children_under_17_count == 0
    tax_aged_out, _ = p._federal_year_tax("you", 100_000, 0.0)
    p.child_credit_in_portfolio_tax = False
    tax_no_credit, _ = p._federal_year_tax("you", 100_000, 0.0)
    assert tax_aged_out == tax_no_credit


def test_retirement_year_claims_credit_only_when_nobody_works():
    """simulate_retirement_year always switches the credit on in the
    portfolio tax: with nobody working it is the whole claim; with a
    partner still working their wage tax claimed it first and the
    marginal booking adds only the increment a draw unlocks past the
    refundable cap (never twice, remainder not discarded -- see
    test_child_credit_per_return.py)."""
    _ages(45, 45)
    cfg.CHILDREN = [{"years_until_birth": -5}]
    p = _portfolio([("cash", AccountType.CASH, "you", 500_000)], 45)
    assert simulate_retirement_year(p, 45, 10_000, 0.0, retirement_age=45)
    assert p.child_credit_in_portfolio_tax is True
    assert p.child_credit_earned_income == {"you": 0.0, "partner": 0.0}

    p2 = _portfolio([("cash", AccountType.CASH, "you", 500_000)], 45)
    assert simulate_retirement_year(
        p2, 45, 10_000, 0.0, retirement_age=45,
        partner_income=50_000, partner_magi=60_000, partner_working=True)
    assert p2.child_credit_in_portfolio_tax is True
    assert p2.child_credit_earned_income["partner"] == 60_000
