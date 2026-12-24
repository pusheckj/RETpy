"""Withdrawal-lifecycle validation regressions (Dec 2026 accuracy pass).

Independent expected values: SEPP payment from the fixed-amortization
formula, RMD from the Uniform Lifetime divisor, basis recovery as the
basis fraction of the distribution, penalties as 10% of the taxable
gross exactly once, and a year-by-year balance reconciliation
(delta = -(living + health + taxes/penalties) at 0% return, no
external income) for retirements at 35/40/50/55/60 over their first
ten years.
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
    _collect_rmds,
    _collect_sepp,
    simulate_retirement_year,
)


@pytest.fixture
def sandbox():
    cfg.YOUR_AGE = 50
    cfg.PARTNER_AGE = 50
    cfg.FILING_STATUS = "Married filing jointly"
    cfg.STATE_CHOICE = "No state tax"
    cfg.USE_HOME_AS_BACKUP = False
    cfg.INCLUDE_SOCIAL_SECURITY = False
    cfg.ACA_ENABLED = False
    cfg.ENABLE_ROTH_CONVERSION = False
    cfg.ROTH_LADDER_ENABLED = True
    cfg.SEPP_72T_ENABLED = False
    cfg.SEPP_72T_CARVEOUT = 0.0
    cfg.RULE_OF_55_ENABLED = False
    cfg.LTC_ENABLED = False
    return cfg


def _p(*accounts):
    p = AccountPortfolio()
    for a in accounts:
        p.add_account(a)
    p.reset_yearly_income()
    return p


# ---------------------------------------------------------------- SEPP
def test_sepp_is_primary_only_and_recovers_basis(sandbox):
    sandbox.SEPP_72T_ENABLED = True
    sandbox.SEPP_72T_START_AGE = 50
    p = _p(
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 100_000, "you",
                traditional_basis=50_000),
        Account("partner_401k", AccountType.TRADITIONAL_401K, 100_000,
                "partner"),
    )
    drawn, _tax = _collect_sepp(p, 50)
    # Fixed amortization on the primary's $100k only, 36.2y at 5%.
    expected = 100_000 * 0.05 / (1 - 1.05 ** -36.2)
    assert drawn == pytest.approx(expected)
    assert p.accounts["partner_401k"].balance == pytest.approx(100_000)
    # Half the distribution is basis recovery: only half is income, and
    # the basis ledger falls by the recovered half.
    assert p.year_ordinary_income == pytest.approx(expected / 2)
    assert p._traditional_ira_basis["you"] == pytest.approx(
        50_000 - expected / 2)
    assert p.total_early_withdrawal_penalties == 0.0


def test_conversion_cannot_invade_sepp_carveout(sandbox):
    sandbox.SEPP_72T_ENABLED = True
    sandbox.SEPP_72T_START_AGE = 50
    sandbox.SEPP_72T_CARVEOUT = 900_000
    sandbox.ENABLE_ROTH_CONVERSION = True
    p = _p(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                   1_000_000, "you"))
    _collect_sepp(p, 50)
    carveout = p.sepp_carveout_balance
    p.reset_yearly_income()
    converted, _tax = p.perform_roth_conversion(51)
    outside = p.accounts["your_trad_ira"].balance - carveout
    assert converted <= 1_000_000 - 900_000 + 1.0
    assert outside >= -1.0  # designated money untouched by the conversion
    assert p.sepp_carveout_balance == pytest.approx(carveout)


def test_discretionary_invasion_shrinks_sepp_ledger(sandbox):
    sandbox.SEPP_72T_ENABLED = True
    sandbox.SEPP_72T_START_AGE = 50
    sandbox.SEPP_72T_CARVEOUT = 100_000
    p = _p(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                   150_000, "you"))
    _collect_sepp(p, 50)
    # Draw far more than the non-designated pool: the ledger must shrink
    # to what traditional money remains, never pay the same dollars twice.
    p.withdraw_tax_efficient(120_000, your_age=51)
    remaining_trad = p.accounts["your_trad_ira"].balance
    assert p.sepp_carveout_balance <= remaining_trad + 1e-6


def test_sepp_counts_in_withdrawal_log(sandbox):
    sandbox.SEPP_72T_ENABLED = True
    sandbox.SEPP_72T_START_AGE = 50
    sandbox.SEPP_72T_CARVEOUT = 200_000
    p = _p(
        Account("your_cash", AccountType.CASH, 500_000, "you"),
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 500_000, "you"),
    )
    before = p.get_total_balance()
    assert simulate_retirement_year(p, 50, 60_000, 0.0, 1.0,
                                    retirement_age=50)
    row = p.withdrawal_log[-1]
    assert row["sepp_gross"] > 0
    assert row["sepp_spent"] == pytest.approx(row["sepp_gross"])
    assert row["traditional"] == pytest.approx(
        row["traditional_chosen"] + row["rmd_spent"] + row["sepp_spent"])
    # Log total reconciles with the balance drop (no tax at this income).
    assert row["total"] == pytest.approx(before - p.get_total_balance(),
                                         abs=2.0)


# ----------------------------------------------------------------- RMD
def test_rmd_recovers_basis_and_derives_birth_year(sandbox):
    # Born 1959 -> RMDs start at 73, whatever the stale import-time
    # cfg.YOUR_BIRTH_YEAR says.
    sandbox.YOUR_AGE = cfg.CURRENT_YEAR - 1959
    sandbox.PARTNER_AGE = sandbox.YOUR_AGE
    sandbox.YOUR_BIRTH_YEAR = 2000
    p = _p(Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 265_000,
                   "you", traditional_basis=132_500))
    drawn, _tax = _collect_rmds(p, 73, 73)
    assert drawn == pytest.approx(265_000 / 26.5)  # Uniform Lifetime, 73
    assert p.year_ordinary_income == pytest.approx(drawn / 2)
    assert p._traditional_ira_basis["you"] == pytest.approx(
        132_500 - drawn / 2)


def test_partner_still_working_delays_only_their_401k_rmd(sandbox):
    sandbox.YOUR_AGE = cfg.CURRENT_YEAR - 1950
    sandbox.PARTNER_AGE = sandbox.YOUR_AGE
    p = _p(
        Account("partner_401k", AccountType.TRADITIONAL_401K, 274_000,
                "partner"),
        Account("partner_trad_ira", AccountType.TRADITIONAL_IRA, 274_000,
                "partner"),
    )
    drawn, _tax = _collect_rmds(p, 76, 76, partner_working=True)
    assert p.accounts["partner_401k"].balance == pytest.approx(274_000)
    assert drawn == pytest.approx(274_000 / 23.7)  # IRA only, divisor at 76


# ------------------------------------------------------------- Rule 55
def test_rule55_waives_roth_401k_penalty_not_income_tax(sandbox):
    sandbox.RULE_OF_55_ENABLED = True
    p = _p(Account("your_roth_401k", AccountType.ROTH_401K, 100_000, "you",
                   roth_contribution_basis=50_000, first_roth_tax_year=2000))
    p.separation_age = 56
    p.year_ordinary_income = 200_000  # earnings taxed at a real marginal rate
    gross, cost = p._withdraw_single_pass(20_000, your_age=56)
    assert gross == pytest.approx(20_000)
    # Pro-rata: $10k earnings is income; the 10% additional tax is waived.
    assert p.year_ordinary_income == pytest.approx(210_000)
    assert p.total_early_withdrawal_penalties == 0.0
    assert cost > 0  # income tax on the earnings still applies
    assert p.roth_penalty_free_amount(56) == pytest.approx(80_000)


def test_conversion_preserves_rule55_401k(sandbox):
    sandbox.RULE_OF_55_ENABLED = True
    sandbox.ENABLE_ROTH_CONVERSION = True
    p = _p(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 500_000, "you"),
    )
    p.separation_age = 56
    converted, _tax = p.perform_roth_conversion(56)
    assert converted > 0
    assert p.accounts["your_401k"].balance == pytest.approx(500_000)
    assert p.accounts["your_trad_ira"].balance == pytest.approx(
        500_000 - converted)


# -------------------------------------------------------------- ordering
def test_taxable_lowest_gain_ratio_first(sandbox):
    p = _p(
        Account("your_brokerage", AccountType.TAXABLE, 100_000, "you",
                cost_basis=0),
        Account("partner_brokerage", AccountType.TAXABLE, 100_000,
                "partner", cost_basis=100_000),
    )
    p._withdraw_single_pass(50_000, your_age=50)
    assert p.accounts["partner_brokerage"].balance == pytest.approx(50_000)
    assert p.year_investment_income == pytest.approx(0.0)


def test_roth_basis_before_other_owners_taxable_earnings(sandbox):
    sandbox.PARTNER_AGE = 45  # primary 60 -> partner 55
    p = _p(
        Account("your_roth_ira", AccountType.ROTH_IRA, 100_000, "you",
                roth_contribution_basis=0,
                first_roth_tax_year=cfg.CURRENT_YEAR + 9),
        Account("partner_roth_ira", AccountType.ROTH_IRA, 100_000,
                "partner", roth_contribution_basis=100_000,
                first_roth_tax_year=2000),
    )
    _gross, cost = p._withdraw_single_pass(50_000, your_age=60)
    assert cost == pytest.approx(0.0)
    assert p.accounts["partner_roth_ira"].balance == pytest.approx(50_000)
    assert p.accounts["your_roth_ira"].balance == pytest.approx(100_000)


def test_penalized_traditional_basis_rich_first(sandbox):
    p = _p(
        Account("your_401k", AccountType.TRADITIONAL_401K, 100_000, "you"),
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 100_000,
                "you", traditional_basis=100_000),
    )
    p._withdraw_single_pass(50_000, your_age=50)
    # The all-basis IRA dollar carries no income and no penalty.
    assert p.accounts["your_trad_ira"].balance == pytest.approx(50_000)
    assert p.year_ordinary_income == pytest.approx(0.0)
    assert p.total_early_withdrawal_penalties == 0.0


def test_negative_contribute_consumes_basis_pro_rata(sandbox):
    p = _p(Account("your_roth_401k", AccountType.ROTH_401K, 100_000, "you",
                   roth_contribution_basis=50_000, first_roth_tax_year=2000))
    p.contribute("your_roth_401k", -50_000, your_age=50)
    assert p._roth_401k_basis["you"] == pytest.approx(25_000)

    p2 = _p(Account("your_brokerage", AccountType.TAXABLE, 100_000, "you",
                    cost_basis=40_000))
    p2.contribute("your_brokerage", -50_000)
    assert p2.accounts["your_brokerage"].cost_basis == pytest.approx(20_000)


# ------------------------------------------------- gross-up / conversion
def test_penalty_charged_exactly_once_on_gross(sandbox):
    p = _p(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                   1_000_000, "you"))
    gross, cost = p.withdraw_tax_efficient(10_000, your_age=50)
    # No income tax below the standard deduction: net = gross * 0.9.
    assert gross == pytest.approx(10_000 / 0.9, abs=2.0)
    assert p.total_early_withdrawal_penalties == pytest.approx(
        0.10 * gross, abs=0.01)
    assert gross - cost == pytest.approx(10_000, abs=1.01)


def test_conversion_tax_cashflow_reconciles(sandbox):
    sandbox.ENABLE_ROTH_CONVERSION = True
    p = _p(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        Account("your_cash", AccountType.CASH, 100_000, "you"),
    )
    before = p.get_total_balance()
    converted, tax = p.perform_roth_conversion(50)
    gross, cost, shortfall = p.pay_roth_conversion_tax(tax, your_age=50)
    assert converted > 0 and tax > 0 and shortfall == pytest.approx(0.0)
    # Converted principal moved intact into the cohort ledger; the only
    # dollars that left the portfolio are the conversion tax plus the
    # funding withdrawal's own tax/penalty.
    cohort = p._roth_ira_cohorts["you"][0]
    assert cohort["taxable"] + cohort["nontaxable"] == pytest.approx(converted)
    assert before - p.get_total_balance() == pytest.approx(
        tax + cost, abs=1.01)
    assert gross - cost == pytest.approx(tax, abs=1.01)


# ------------------------------------------------------------ lifecycle
@pytest.mark.parametrize("retire_age", [35, 40, 50, 55, 60])
def test_first_ten_years_reconcile(sandbox, retire_age):
    sandbox.YOUR_AGE = retire_age
    sandbox.PARTNER_AGE = retire_age
    p = _p(
        Account("your_cash", AccountType.CASH, 20_000, "you"),
        Account("your_brokerage", AccountType.TAXABLE, 200_000, "you",
                cost_basis=100_000),
        Account("your_401k", AccountType.TRADITIONAL_401K, 600_000, "you"),
        Account("your_trad_ira", AccountType.TRADITIONAL_IRA, 200_000,
                "you", traditional_basis=20_000),
        Account("your_roth_ira", AccountType.ROTH_IRA, 200_000, "you",
                roth_contribution_basis=80_000, first_roth_tax_year=2010),
        Account("your_roth_401k", AccountType.ROTH_401K, 100_000, "you",
                roth_contribution_basis=60_000, first_roth_tax_year=2010),
        Account("your_hsa", AccountType.HSA, 50_000, "you"),
        Account("partner_401k", AccountType.TRADITIONAL_401K, 300_000,
                "partner"),
        Account("partner_roth_ira", AccountType.ROTH_IRA, 100_000,
                "partner", roth_contribution_basis=40_000,
                first_roth_tax_year=2010),
    )
    for age in range(retire_age, retire_age + 10):
        before = p.get_total_balance()
        taxes_before = p.total_taxes_paid
        assert simulate_retirement_year(p, age, 60_000, 0.0, 1.0,
                                        retirement_age=retire_age)
        spend = p.spending_log[-1]
        expected_delta = -(spend["living"] + spend["health"]
                           + (p.total_taxes_paid - taxes_before))
        assert p.get_total_balance() - before == pytest.approx(
            expected_delta, abs=2.0), f"age {age}"
        assert all(a.balance >= -1e-6 for a in p.accounts.values())
        assert all(v >= -1e-6 for v in p._roth_ira_basis.values())
        assert all(v >= -1e-6 for v in p._roth_401k_basis.values())
        assert all(v >= -1e-6 for v in p._traditional_ira_basis.values())
        row = p.withdrawal_log[-1]
        assert row["traditional"] == pytest.approx(
            row["traditional_chosen"] + row["rmd_spent"]
            + row["sepp_spent"], abs=0.01)
