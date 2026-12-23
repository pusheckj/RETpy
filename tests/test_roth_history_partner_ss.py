"""Roth history inputs, partner backdoor ordering, SS-sized conversions.

Four gaps, each verified against the engine before the fix:

* Roth 401(k) opening history existed in config/engine but had no UI
  boxes, and a $0 designated Roth dropped entered history entirely.
* Past Roth IRA conversions could not be recorded, so an unseasoned
  conversion in the opening balance was whatever the contribution-basis
  figure said -- usually penalty-free basis, recapture clock lost.
* A partner's backdoor Roth was booked as contribution basis, jumping
  ahead of older unseasoned taxable conversions in the ordering rules,
  where your backdoor waits behind them; and the bridge penalty-free
  amount ignored nontaxable conversion layers altogether.
* Roth conversions were sized on the bare bracket room before taxable
  Social Security was recognized, overshooting the target by the whole
  taxable benefit (plus the extra benefits the conversion made taxable).
"""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.account_simulation import (  # noqa: E402
    Account,
    AccountPortfolio,
    AccountType,
    _contribute_partner_roth,
    _true_up_social_security_tax,
    create_initial_portfolio,
    normalize_past_roth_conversions,
    working_year_cashflow,
)

_KEYS = (
    "YOUR_AGE", "PARTNER_AGE", "FILING_STATUS", "STATE_CHOICE",
    "ROTH_LADDER_ENABLED", "ENABLE_ROTH_CONVERSION",
    "ROTH_CONVERSION_MAX_ANNUAL", "ROTH_CONVERSION_STOP_AGE",
    "ROTH_CONVERSION_TARGET_BRACKET", "USE_HOME_AS_BACKUP",
    "YOUR_ROTH_IRA", "YOUR_ROTH_IRA_CONTRIBUTION_BASIS",
    "YOUR_FIRST_ROTH_IRA_TAX_YEAR", "YOUR_PAST_ROTH_CONVERSIONS",
    "YOUR_ROTH_401K", "YOUR_ROTH_401K_BASIS", "YOUR_FIRST_ROTH_401K_TAX_YEAR",
    "PARTNER_ROTH_IRA", "PARTNER_ROTH_IRA_CONTRIBUTION_BASIS",
    "PARTNER_FIRST_ROTH_IRA_TAX_YEAR", "PARTNER_PAST_ROTH_CONVERSIONS",
    "PARTNER_ROTH_401K", "PARTNER_ROTH_401K_BASIS",
    "PARTNER_FIRST_ROTH_401K_TAX_YEAR",
    "PARTNER_SALARY", "PARTNER_BONUS_AMOUNT", "PARTNER_RSU_AMOUNT",
    "PARTNER_OTHER_INCOME", "PARTNER_ROTH_CONTRIBUTION",
    "PARTNER_401K_CONTRIBUTION", "YOUR_COMPENSATION_BY_AGE",
    "YOUR_BACKDOOR_ROTH", "INCLUDE_SOCIAL_SECURITY",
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
    cfg.ROTH_CONVERSION_TARGET_BRACKET = None
    cfg.USE_HOME_AS_BACKUP = False
    cfg.YOUR_PAST_ROTH_CONVERSIONS = []
    cfg.PARTNER_PAST_ROTH_CONVERSIONS = []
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


def _roth(balance=100_000.0, basis=0.0, first_year=2000, **kw):
    return Account("your_roth_ira", AccountType.ROTH_IRA, balance, "you",
                   roth_contribution_basis=basis,
                   first_roth_tax_year=first_year, **kw)


# ---------------------------------------------------------------------------
# (27) Roth 401(k) history: UI boxes and $0-balance history
# ---------------------------------------------------------------------------

def _early_access_script():
    import os
    import sys
    sys.path[:0] = [os.environ["ROTH_TEST_UI"],
                    os.path.dirname(os.environ["ROTH_TEST_UI"])]
    import streamlit as st
    from components import sec_early_access
    sec_early_access.render_body(st)


def test_roth_401k_and_past_conversion_boxes_render_and_write(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("ROTH_TEST_UI", _UI)
    at = AppTest.from_function(_early_access_script, default_timeout=60)
    at.session_state["user_overrides"] = {
        "ROTH_LADDER_ENABLED": True,
        "YOUR_ROTH_401K_BASIS": 9_400,
        "YOUR_FIRST_ROTH_401K_TAX_YEAR": 2019,
        "PARTNER_ROTH_401K_BASIS": 5_000,
        "PARTNER_FIRST_ROTH_401K_TAX_YEAR": 2021,
        "YOUR_PAST_ROTH_CONVERSIONS": [
            {"tax_year": 2024, "taxable": 40_000, "nontaxable": 1_000},
            {"tax_year": 2025, "taxable": 10_000, "nontaxable": 0},
        ],
    }
    at.run()
    assert not at.exception, at.exception
    assert at.number_input(key="ea_your_roth401k_basis").value == 9_400
    assert at.number_input(key="ea_your_roth401k_year").value == 2019
    assert at.number_input(key="ea_partner_roth401k_basis").value == 5_000
    assert at.number_input(key="ea_partner_roth401k_year").value == 2021
    assert at.number_input(key="ea_your_past_conv_taxable").value == 40_000
    assert at.number_input(key="ea_your_past_conv_year").value == 2024
    # Rendering preserves the second recorded conversion.
    assert at.session_state["user_overrides"]["YOUR_PAST_ROTH_CONVERSIONS"] == [
        {"tax_year": 2024, "taxable": 40_000, "nontaxable": 1_000},
        {"tax_year": 2025, "taxable": 10_000, "nontaxable": 0},
    ]
    at.number_input(key="ea_partner_roth401k_basis").set_value(6_000).run()
    assert at.session_state["user_overrides"]["PARTNER_ROTH_401K_BASIS"] == 6_000
    at.number_input(key="ea_partner_past_conv_taxable").set_value(20_000)
    at.number_input(key="ea_partner_past_conv_year").set_value(2023).run()
    assert at.session_state["user_overrides"]["PARTNER_PAST_ROTH_CONVERSIONS"] == [
        {"tax_year": 2023, "taxable": 20_000, "nontaxable": 0}]


def test_zero_balance_roth_401k_history_is_kept(sandbox):
    sandbox.YOUR_ROTH_401K = 0
    sandbox.YOUR_ROTH_401K_BASIS = 5_000
    sandbox.YOUR_FIRST_ROTH_401K_TAX_YEAR = 2010
    sandbox.PARTNER_ROTH_401K = 0
    sandbox.PARTNER_ROTH_401K_BASIS = None
    sandbox.PARTNER_FIRST_ROTH_401K_TAX_YEAR = 2012
    p = create_initial_portfolio()
    assert p.accounts["your_roth_401k"].balance == 0
    assert p._roth_401k_basis["you"] == pytest.approx(5_000)
    assert p._roth_401k_first_year["you"] == 2010
    assert p._roth_401k_first_year["partner"] == 2012


# ---------------------------------------------------------------------------
# (26) Past Roth conversions
# ---------------------------------------------------------------------------

def test_past_conversion_recapture_and_ordering(sandbox):
    recent = cfg.CURRENT_YEAR - 2
    p = _portfolio(_roth(
        balance=100_000, basis=10_000, first_year=None,
        past_roth_conversions=[{"tax_year": recent, "taxable": 40_000,
                                "nontaxable": 5_000}]))
    assert p._roth_ira_first_year["you"] == recent
    # Basis + conversion layers are the penalty-free reach only up to the
    # unseasoned taxable layer: basis alone.
    assert p.roth_penalty_free_amount(50) == pytest.approx(10_000)
    p.year_ordinary_income = 100_000  # above the deduction: earnings are taxed
    _gross, cost = p._withdraw_single_pass(60_000, your_age=50)
    # 10k basis + 40k taxable conversion (10% recapture) + 5k nontaxable
    # + 5k earnings (taxable, 10% penalty).
    assert p.year_ordinary_income == pytest.approx(105_000)
    assert p.total_early_withdrawal_penalties == pytest.approx(4_500)
    assert cost > 4_500


def test_past_conversion_seasoned_is_penalty_free(sandbox):
    old = cfg.CURRENT_YEAR - 6
    p = _portfolio(_roth(
        balance=100_000, basis=10_000, first_year=None,
        past_roth_conversions=[(old, 40_000, 5_000)]))
    assert p.roth_penalty_free_amount(50) == pytest.approx(55_000)
    _gross, cost = p._withdraw_single_pass(55_000, your_age=50)
    assert cost == pytest.approx(0.0)


def test_past_conversion_not_double_counted_in_unknown_basis(sandbox):
    recent = cfg.CURRENT_YEAR - 1
    p = _portfolio(Account(
        "your_roth_ira", AccountType.ROTH_IRA, 100_000, "you",
        past_roth_conversions=[{"tax_year": recent, "taxable": 40_000,
                                "nontaxable": 0}]))
    # Unknown history: whole balance was basis, less the recorded layer.
    assert p._roth_ira_basis["you"] == pytest.approx(60_000)
    assert p._roth_ira_first_year["you"] == recent


def test_past_conversions_via_config_and_replacement(sandbox):
    sandbox.YOUR_ROTH_IRA = 100_000
    sandbox.YOUR_ROTH_IRA_CONTRIBUTION_BASIS = 10_000
    sandbox.YOUR_FIRST_ROTH_IRA_TAX_YEAR = None
    sandbox.YOUR_PAST_ROTH_CONVERSIONS = [
        {"tax_year": cfg.CURRENT_YEAR - 1, "taxable": 20_000, "nontaxable": 0},
        {"tax_year": cfg.CURRENT_YEAR - 3, "taxable": 30_000, "nontaxable": 0},
    ]
    p = create_initial_portfolio()
    # Oldest first, whatever order they were recorded in.
    assert [c["taxable"] for c in p._roth_ira_cohorts["you"]] == [30_000, 20_000]
    # Replacing the account does not double-count its layers.
    p.add_account(_roth(balance=100_000, basis=10_000, first_year=None,
                        past_roth_conversions=sandbox.YOUR_PAST_ROTH_CONVERSIONS))
    assert [c["taxable"] for c in p._roth_ira_cohorts["you"]] == [30_000, 20_000]
    assert p._roth_ira_basis["you"] == pytest.approx(10_000)


@pytest.mark.parametrize("bad", [
    [{"tax_year": 2024, "taxable": -1, "nontaxable": 0}],
    [{"tax_year": 2024.5, "taxable": 1, "nontaxable": 0}],
    [{"taxable": 1}],
    [{"tax_year": 2024, "taxable": float("inf")}],
    "2024:40000",
])
def test_malformed_past_conversions_raise(bad):
    with pytest.raises(ValueError):
        normalize_past_roth_conversions(bad)


def test_past_conversion_on_roth_401k_raises(sandbox):
    with pytest.raises(ValueError):
        _portfolio(Account(
            "your_roth_401k", AccountType.ROTH_401K, 10_000, "you",
            roth_contribution_basis=10_000,
            past_roth_conversions=[{"tax_year": 2024, "taxable": 1_000}]))


def test_profile_sanitize_drops_damaged_past_conversions():
    from utils.profile_io import sanitize_overrides
    out = sanitize_overrides({"YOUR_PAST_ROTH_CONVERSIONS": [
        {"tax_year": 2024, "taxable": 40_000, "nontaxable": 0},
        {"tax_year": "soon", "taxable": 1},
        {"tax_year": 2024, "taxable": -5},
        "junk",
    ]})
    assert out["YOUR_PAST_ROTH_CONVERSIONS"] == [
        {"tax_year": 2024, "taxable": 40_000, "nontaxable": 0}]


# ---------------------------------------------------------------------------
# (22) Partner backdoor withdrawability
# ---------------------------------------------------------------------------

def _partner_cashflow(sandbox, partner_salary, your_salary=0):
    sandbox.YOUR_AGE = sandbox.PARTNER_AGE = 40
    sandbox.PARTNER_SALARY = partner_salary
    sandbox.PARTNER_BONUS_AMOUNT = sandbox.PARTNER_RSU_AMOUNT = 0
    sandbox.PARTNER_OTHER_INCOME = 0
    sandbox.PARTNER_ROTH_CONTRIBUTION = 7_000
    sandbox.PARTNER_401K_CONTRIBUTION = 0
    sandbox.YOUR_BACKDOOR_ROTH = 0
    sandbox.YOUR_COMPENSATION_BY_AGE = {
        40: {"base": your_salary, "wages": your_salary, "saved": 0}}
    return working_year_cashflow(40)


def test_partner_backdoor_above_phaseout_is_conversion_layer(sandbox):
    cf = _partner_cashflow(sandbox, 300_000, your_salary=300_000)
    assert cf["partner_roth"] == pytest.approx(7_000)
    assert cf["partner_roth_direct"] == pytest.approx(0.0)
    assert cf["partner_roth_backdoor"] == pytest.approx(7_000)
    p = _portfolio(Account(
        "partner_roth_ira", AccountType.ROTH_IRA, 0, "partner",
        roth_contribution_basis=0, first_roth_tax_year=2000))
    _contribute_partner_roth(p, cf)
    assert p._roth_ira_basis["partner"] == pytest.approx(0.0)
    assert p._roth_ira_cohorts["partner"][0]["nontaxable"] == pytest.approx(7_000)
    # Nontaxable conversion principal: penalty-free to reach, in order.
    assert p.roth_penalty_free_amount(40) == pytest.approx(7_000)


def test_partner_direct_below_phaseout_is_basis(sandbox):
    cf = _partner_cashflow(sandbox, 60_000)
    assert cf["partner_roth_direct"] == pytest.approx(7_000)
    assert cf["partner_roth_backdoor"] == pytest.approx(0.0)
    p = _portfolio(Account(
        "partner_roth_ira", AccountType.ROTH_IRA, 0, "partner",
        roth_contribution_basis=0, first_roth_tax_year=2000))
    _contribute_partner_roth(p, cf)
    assert p._roth_ira_basis["partner"] == pytest.approx(7_000)
    assert not p._roth_ira_cohorts.get("partner")


def test_partner_phaseout_splits_direct_and_backdoor(sandbox):
    # Joint AGI inside the 242k-252k phase-out: part direct, part backdoor.
    cf = _partner_cashflow(sandbox, 247_000)
    assert 0 < cf["partner_roth_direct"] < 7_000
    assert cf["partner_roth_direct"] + cf["partner_roth_backdoor"] == \
        pytest.approx(cf["partner_roth"])


def test_penalty_free_amount_respects_conversion_order(sandbox):
    recent = cfg.CURRENT_YEAR - 1
    # Unseasoned taxable layer first: it blocks the backdoor layer behind it.
    p = _portfolio(_roth(balance=100_000, basis=0, first_year=None,
                         past_roth_conversions=[
                             {"tax_year": recent, "taxable": 40_000,
                              "nontaxable": 0},
                             {"tax_year": recent, "taxable": 0,
                              "nontaxable": 7_000}]))
    assert p.roth_penalty_free_amount(50) == pytest.approx(0.0)
    # Backdoor layer first: reachable; the taxable layer behind it is not.
    p2 = _portfolio(_roth(balance=100_000, basis=0, first_year=None,
                          past_roth_conversions=[
                              {"tax_year": recent - 1, "taxable": 0,
                               "nontaxable": 7_000},
                              {"tax_year": recent, "taxable": 40_000,
                               "nontaxable": 0}]))
    assert p2.roth_penalty_free_amount(50) == pytest.approx(7_000)


# ---------------------------------------------------------------------------
# (12) Conversions sized after Social Security
# ---------------------------------------------------------------------------

def _conversion_portfolio(sandbox, benefits=0.0, ordinary=0.0):
    sandbox.YOUR_AGE = sandbox.PARTNER_AGE = 62
    p = _portfolio(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        _roth(balance=0, basis=0))
    p.update_ages(62)
    p.year_ordinary_income = ordinary
    if benefits:
        p.year_ss_benefits = {"you": benefits, "partner": 0.0}
    return p


def test_conversion_sized_after_taxable_social_security(sandbox):
    p = _conversion_portfolio(sandbox, benefits=60_000)
    target = cfg.roth_conversion_target(p.return_status["you"])
    converted, _tax = p.perform_roth_conversion(62)
    taxable_ss = cfg.calculate_taxable_social_security(
        60_000, p.year_ordinary_income, years_from_start=0,
        status=p.return_status["you"])
    assert 0 < converted < 100_000  # not the bare room / cap
    assert p.year_ordinary_income + taxable_ss == pytest.approx(target, abs=1.0)


def test_conversion_without_social_security_unchanged(sandbox):
    p = _conversion_portfolio(sandbox, benefits=0.0, ordinary=20_000)
    target = cfg.roth_conversion_target(p.return_status["you"])
    converted, _tax = p.perform_roth_conversion(62)
    assert converted == pytest.approx(min(target - 20_000, 100_000))


def test_conversion_zero_when_taxable_ss_fills_target(sandbox):
    p = _conversion_portfolio(sandbox, benefits=200_000, ordinary=50_000)
    converted, tax = p.perform_roth_conversion(62)
    assert converted == 0.0 and tax == 0.0


def test_conversion_after_ss_recognized_does_not_double_count(sandbox):
    p = _conversion_portfolio(sandbox, benefits=60_000, ordinary=50_000)
    _true_up_social_security_tax(p, 60_000, 0.0)
    assert p._ss_tax_recognized["you"] is True
    ordinary = p.year_ordinary_income
    target = cfg.roth_conversion_target(p.return_status["you"])
    converted, _tax = p.perform_roth_conversion(62)
    assert converted == pytest.approx(min(target - ordinary, 100_000), abs=1.0)


def test_two_returns_each_sized_after_own_social_security(sandbox):
    sandbox.FILING_STATUS = "Single"  # partner present -> two returns
    sandbox.YOUR_AGE = sandbox.PARTNER_AGE = 62
    sandbox.ROTH_CONVERSION_MAX_ANNUAL = 500_000
    p = _portfolio(
        Account("your_401k", AccountType.TRADITIONAL_401K, 500_000, "you"),
        Account("partner_401k", AccountType.TRADITIONAL_401K, 500_000, "partner"),
        _roth(balance=0, basis=0))
    p.update_ages(62)
    assert p.two_returns
    p.year_ss_benefits = {"you": 60_000, "partner": 0.0}
    converted, _tax = p.perform_roth_conversion(62)
    target = cfg.roth_conversion_target(p.return_status["you"])
    taxable_ss = cfg.calculate_taxable_social_security(
        60_000, p._return_income("you"), years_from_start=0,
        status=p.return_status["you"])
    assert p._return_income("you") + taxable_ss == pytest.approx(target, abs=1.0)
    # Partner has no benefits: the bare single room.
    partner_target = cfg.roth_conversion_target(p.return_status["partner"])
    assert p._return_income("partner") == pytest.approx(partner_target, abs=1.0)
    assert converted > 0
