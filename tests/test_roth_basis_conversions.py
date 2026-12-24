"""Roth basis / conversion correctness regressions.

Before this change the Roth ledger was one household-wide basis scalar plus
pooled age cohorts: conversions vanished (or crossed owners) when the
converting owner had no Roth IRA, early withdrawals never taxed earnings,
the qualified-distribution five-year clock did not exist, and Roth IRA /
Roth 401(k) shared contributions-first treatment.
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
    create_initial_portfolio,
)

_KEYS = (
    "YOUR_AGE", "PARTNER_AGE", "FILING_STATUS", "STATE_CHOICE",
    "ROTH_LADDER_ENABLED", "ENABLE_ROTH_CONVERSION",
    "ROTH_CONVERSION_MAX_ANNUAL", "ROTH_CONVERSION_STOP_AGE",
    "USE_HOME_AS_BACKUP", "YOUR_ROTH_IRA", "YOUR_ROTH_IRA_CONTRIBUTION_BASIS",
    "YOUR_FIRST_ROTH_IRA_TAX_YEAR", "YOUR_ROTH_401K", "YOUR_ROTH_401K_BASIS",
    "YOUR_FIRST_ROTH_401K_TAX_YEAR",
)


@pytest.fixture
def sandbox():
    saved = {k: getattr(cfg, k) for k in _KEYS if hasattr(cfg, k)}
    cfg.YOUR_AGE = 50
    cfg.PARTNER_AGE = 50
    cfg.FILING_STATUS = "Married filing jointly"
    cfg.STATE_CHOICE = "No state tax"
    cfg.ROTH_LADDER_ENABLED = True
    cfg.ENABLE_ROTH_CONVERSION = True
    cfg.ROTH_CONVERSION_MAX_ANNUAL = 100_000
    cfg.ROTH_CONVERSION_STOP_AGE = 67
    cfg.USE_HOME_AS_BACKUP = False
    try:
        yield cfg
    finally:
        for k, v in saved.items():
            setattr(cfg, k, v)


def _portfolio(*accounts):
    p = AccountPortfolio()
    for account in accounts:
        p.add_account(account)
    p.reset_yearly_income()
    return p


def _roth(name="your_roth_ira", balance=100_000.0, owner="you", basis=0.0,
          first_year=2000, account_type=AccountType.ROTH_IRA):
    return Account(name, account_type, balance, owner,
                   roth_contribution_basis=basis,
                   first_roth_tax_year=first_year)


# ---------------------------------------------------------------------------
# Missing / cross-owner conversion destinations
# ---------------------------------------------------------------------------

def test_conversion_creates_same_owner_roth_ira(sandbox):
    p = _portfolio(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        Account("your_cash", AccountType.CASH, 100_000, "you"),
    )
    before = p.get_total_balance()
    converted, tax = p.perform_roth_conversion(62)
    assert converted > 0 and tax > 0
    assert p.accounts["your_roth_ira"].balance == pytest.approx(converted)
    assert p.get_total_balance() == pytest.approx(before)
    assert p._roth_ira_cohorts["you"][0]["taxable"] == pytest.approx(converted)


def test_conversion_never_crosses_owners(sandbox):
    p = _portfolio(
        Account("partner_401k", AccountType.TRADITIONAL_401K, 500_000, "partner"),
        _roth(balance=10_000, basis=10_000),
    )
    converted, _ = p.perform_roth_conversion(62)
    assert p.accounts["partner_roth_ira"].balance == pytest.approx(converted)
    assert p.accounts["your_roth_ira"].balance == pytest.approx(10_000)


def test_roth_401k_alone_is_not_an_ira_conversion_destination(sandbox):
    p = _portfolio(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        _roth("your_roth_401k", 20_000, basis=20_000,
              account_type=AccountType.ROTH_401K),
    )
    converted, _ = p.perform_roth_conversion(62)
    assert p.accounts["your_roth_ira"].balance == pytest.approx(converted)
    assert p.accounts["your_roth_401k"].balance == pytest.approx(20_000)


def test_two_returns_missing_roth_ira(sandbox):
    sandbox.FILING_STATUS = "Single"  # partner present -> two returns
    p = _portfolio(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        Account("partner_401k", AccountType.TRADITIONAL_401K, 500_000, "partner"),
    )
    assert p.two_returns
    before = p.get_total_balance()
    converted, _ = p.perform_roth_conversion(62)
    assert converted > 0
    assert p.accounts["your_roth_ira"].balance > 0
    assert p.accounts["partner_roth_ira"].balance > 0
    assert p.get_total_balance() == pytest.approx(before)
    # Cohorts are recorded per owner, not pooled.
    assert p._roth_ira_cohorts["you"] and p._roth_ira_cohorts["partner"]


def test_multiple_roth_iras_aggregate_for_one_owner_only(sandbox):
    p = _portfolio(
        _roth("your_roth_a", 60_000, basis=0.0),
        _roth("your_roth_b", 60_000, basis=60_000),
        _roth("partner_roth_ira", 100_000, owner="partner", basis=100_000),
    )
    gross, cost = p._withdraw_single_pass(60_000, your_age=50)
    assert gross == pytest.approx(60_000)
    assert cost == pytest.approx(0.0)  # same-owner basis shelters the draw
    assert p.accounts["partner_roth_ira"].balance == pytest.approx(100_000)

    p2 = _portfolio(
        _roth(balance=100_000, basis=0.0),
        _roth("partner_roth_ira", 100_000, owner="partner", basis=100_000),
    )
    # Withdrawal ordering draws the partner's tax-free basis before your
    # penalized earnings...
    _gross, cost2 = p2._withdraw_single_pass(50_000, your_age=50)
    assert cost2 == pytest.approx(0.0)
    assert p2.accounts["partner_roth_ira"].balance == pytest.approx(50_000)
    # ...but partner basis must not shelter YOUR earnings draw itself.
    _tax, penalty = p2._roth_distribution_tax(
        p2.accounts["your_roth_ira"], 50_000, 50)
    assert penalty == pytest.approx(5_000)


# ---------------------------------------------------------------------------
# Opening basis / earnings / qualified clock
# ---------------------------------------------------------------------------

def test_early_withdrawal_taxes_earnings_above_basis(sandbox):
    p = _portfolio(_roth(balance=300_000, basis=50_000))
    gross, cost = p._withdraw_single_pass(100_000, your_age=50)
    assert gross == pytest.approx(100_000)
    assert p.year_ordinary_income == pytest.approx(50_000)
    assert p.total_early_withdrawal_penalties == pytest.approx(5_000)
    assert cost > 5_000


def test_unknown_opening_history_keeps_legacy_assumption(sandbox):
    p = _portfolio(Account("your_roth_ira", AccountType.ROTH_IRA, 300_000, "you"))
    assert p.roth_contribution_basis == pytest.approx(300_000)
    _gross, cost = p._withdraw_single_pass(100_000, your_age=50)
    assert cost == pytest.approx(0.0)


def test_explicit_opening_basis_via_config(sandbox):
    sandbox.YOUR_ROTH_IRA = 300_000
    sandbox.YOUR_ROTH_IRA_CONTRIBUTION_BASIS = 50_000
    sandbox.YOUR_FIRST_ROTH_IRA_TAX_YEAR = 2000
    sandbox.YOUR_ROTH_401K = 0
    p = create_initial_portfolio()
    assert p._roth_ira_basis["you"] == pytest.approx(50_000)


def test_qualified_clock_taxes_earnings_after_595(sandbox):
    sandbox.YOUR_AGE = 62
    recent = cfg.CURRENT_YEAR - 1
    p = _portfolio(_roth(balance=100_000, basis=0.0, first_year=recent))
    _gross, cost = p._withdraw_single_pass(50_000, your_age=63)
    assert cost > 0  # earnings taxable: five-year clock has not run
    assert p.total_early_withdrawal_penalties == pytest.approx(0.0)

    p2 = _portfolio(_roth(balance=100_000, basis=0.0, first_year=recent))
    _gross, cost2 = p2._withdraw_single_pass(50_000, your_age=68)
    assert cost2 == pytest.approx(0.0)  # qualified


def test_ladder_off_is_the_documented_legacy_simplification(sandbox):
    sandbox.ROTH_LADDER_ENABLED = False
    p = _portfolio(_roth(balance=300_000, basis=0.0))
    _gross, cost = p._withdraw_single_pass(100_000, your_age=50)
    assert cost == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# Conversion ladder FIFO / taxable-nontaxable layers
# ---------------------------------------------------------------------------

def test_conversion_ladder_fifo_and_recapture(sandbox):
    p = _portfolio(_roth(balance=0.0, basis=10_000))
    p.accounts["your_roth_ira"].balance = 100_000  # 85k layers + 15k earnings
    p.contribute("your_roth_ira", 0.0)  # no-op, keeps the setup explicit
    # Cohort 1 (age 45, seasoned by 50): 40k taxable + 5k nontaxable.
    # Cohort 2 (age 47, unseasoned at 50): 30k taxable.
    for age, taxable, nontaxable in ((45, 40_000, 5_000), (47, 30_000, 0.0)):
        year = p._tax_year_for_age(age)
        cohort = {"tax_year": float(year), "taxable": taxable,
                  "nontaxable": nontaxable}
        p._roth_ira_cohorts.setdefault("you", []).append(dict(cohort))
        p._roth_ira_cohorts_gross.setdefault("you", []).append(cohort)

    _gross, cost = p._withdraw_single_pass(60_000, your_age=50)
    # 10k basis + 45k seasoned cohort + 5k unseasoned taxable cohort.
    assert p.year_ordinary_income == pytest.approx(0.0)
    assert p.total_early_withdrawal_penalties == pytest.approx(500)
    assert cost == pytest.approx(500)

    _gross, _cost = p._withdraw_single_pass(40_000, your_age=50)
    # Remaining 25k unseasoned taxable cohort + 15k earnings.
    assert p.year_ordinary_income == pytest.approx(15_000)
    assert p.total_early_withdrawal_penalties == pytest.approx(500 + 4_000)


def test_conversion_taxable_nontaxable_split_from_ira_basis(sandbox):
    sandbox.ROTH_CONVERSION_MAX_ANNUAL = 50_000
    p = _portfolio(
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 100_000, "you",
                traditional_basis=20_000),
        _roth(balance=0.0, basis=0.0),
    )
    converted, _tax = p.perform_roth_conversion(62)
    assert converted == pytest.approx(50_000)
    cohort = p._roth_ira_cohorts["you"][0]
    assert cohort["taxable"] == pytest.approx(40_000)
    assert cohort["nontaxable"] == pytest.approx(10_000)
    assert p.year_ordinary_income == pytest.approx(40_000)
    assert p._traditional_ira_basis["you"] == pytest.approx(10_000)


# ---------------------------------------------------------------------------
# Owner differences
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("your_age,partner_age", [(60, 50), (50, 62)])
def test_withdrawal_uses_each_owners_age(sandbox, your_age, partner_age):
    sandbox.YOUR_AGE = your_age
    sandbox.PARTNER_AGE = partner_age
    p = _portfolio(
        _roth(balance=100_000, basis=0.0),
        _roth("partner_roth_ira", 100_000, owner="partner", basis=0.0),
    )
    _gross, cost = p._withdraw_single_pass(50_000, your_age=your_age)
    assert cost == pytest.approx(0.0)
    assert p.total_early_withdrawal_penalties == pytest.approx(0.0)
    # The older owner's Roth funded it; the younger owner's is untouched.
    older = "your_roth_ira" if your_age > partner_age else "partner_roth_ira"
    younger = "partner_roth_ira" if your_age > partner_age else "your_roth_ira"
    assert p.accounts[older].balance == pytest.approx(50_000)
    assert p.accounts[younger].balance == pytest.approx(100_000)


# ---------------------------------------------------------------------------
# Designated Roth 401(k): pro-rata, own clock
# ---------------------------------------------------------------------------

def test_roth_401k_nonqualified_is_pro_rata(sandbox):
    p = _portfolio(_roth("your_roth_401k", 10_000, basis=9_400,
                         account_type=AccountType.ROTH_401K))
    p.year_ordinary_income = 100_000  # above the deduction: earnings are taxed
    _gross, cost = p._withdraw_single_pass(5_000, your_age=50)
    assert p.year_ordinary_income == pytest.approx(100_300)
    assert p.total_early_withdrawal_penalties == pytest.approx(30)
    assert cost > 30
    assert p._roth_401k_basis["you"] == pytest.approx(9_400 - 4_700)


def test_roth_401k_clock_after_595_and_qualified(sandbox):
    sandbox.YOUR_AGE = 62
    recent = cfg.CURRENT_YEAR - 1
    p = _portfolio(_roth("your_roth_401k", 10_000, basis=9_400,
                         first_year=recent,
                         account_type=AccountType.ROTH_401K))
    p.year_ordinary_income = 100_000
    _gross, cost = p._withdraw_single_pass(5_000, your_age=63)
    assert p.year_ordinary_income == pytest.approx(100_300)
    assert cost > 0
    assert p.total_early_withdrawal_penalties == pytest.approx(0.0)

    p2 = _portfolio(_roth("your_roth_401k", 10_000, basis=9_400,
                          account_type=AccountType.ROTH_401K))
    _gross, cost2 = p2._withdraw_single_pass(5_000, your_age=63)
    assert cost2 == pytest.approx(0.0)


def test_designated_and_in_plan_sources_stay_out_of_roth_ira(sandbox):
    p = _portfolio(_roth(balance=0.0, basis=0.0))
    acct = p._ensure_roth_account("you", AccountType.ROTH_401K)
    p.contribute(acct.name, 10_000, roth_source="designated")
    p.contribute(acct.name, 20_000, roth_source="in_plan_rollover",
                 taxable_amount=2_000)
    assert p._roth_ira_basis.get("you", 0.0) == pytest.approx(0.0)
    assert p._roth_401k_basis["you"] == pytest.approx(30_000)
    assert p._roth_401k_rollovers["you"][0]["taxable"] == pytest.approx(2_000)


# ---------------------------------------------------------------------------
# Conversion-tax payment and bridge fuel
# ---------------------------------------------------------------------------

def test_conversion_tax_paid_from_outside_first(sandbox):
    p = _portfolio(
        Account("your_cash", AccountType.CASH, 100_000, "you"),
        _roth(balance=100_000, basis=100_000),
        Account("your_401k", AccountType.TRADITIONAL_401K, 100_000, "you"),
    )
    gross, cost, shortfall = p.pay_roth_conversion_tax(10_000, your_age=62)
    assert shortfall == pytest.approx(0.0)
    assert gross - cost == pytest.approx(10_000, abs=1.0)
    assert p.accounts["your_roth_ira"].balance == pytest.approx(100_000)
    assert p.accounts["your_401k"].balance == pytest.approx(100_000)


def test_conversion_tax_shortfall_is_reported(sandbox):
    p = _portfolio(Account("your_cash", AccountType.CASH, 1_000, "you"))
    _gross, _cost, shortfall = p.pay_roth_conversion_tax(10_000, your_age=62)
    assert shortfall == pytest.approx(9_000, abs=1.0)


def test_bridge_penalty_free_roth_excludes_earnings_and_401k(sandbox):
    p = _portfolio(
        _roth(balance=100_000, basis=10_000),
        _roth("your_roth_401k", 100_000, basis=90_000,
              account_type=AccountType.ROTH_401K),
    )
    assert p.roth_penalty_free_amount(50) == pytest.approx(10_000)
    p.record_year(cfg.CURRENT_YEAR, 50)
    assert p.yearly_history[-1]["roth_penalty_free"] == pytest.approx(10_000)


def test_replacing_an_account_does_not_double_count_basis(sandbox):
    p = _portfolio(_roth(balance=100_000, basis=40_000))
    p.add_account(_roth(balance=100_000, basis=40_000))
    assert p._roth_ira_basis["you"] == pytest.approx(40_000)
