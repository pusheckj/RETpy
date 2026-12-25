"""Education Mode exercises + sandbox isolation."""
import copy
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_TESTS)
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from education import exercises as ex  # noqa: E402
from education.sandbox import Sandbox, get_sandbox  # noqa: E402


# -- registry ---------------------------------------------------------------

def test_registry_covers_mvp_modules():
    modules = {spec.module for spec in ex.EXERCISES.values()}
    assert modules == {"understanding-your-money", "retirement-income",
                       "understanding-investments", "inflation",
                       "withdrawing-money"}
    for spec in ex.EXERCISES.values():
        assert spec.prompt and spec.takeaway and spec.inputs


def test_unknown_exercise_raises():
    with pytest.raises(ValueError):
        ex.get_exercise("nope")


# -- module 1 ---------------------------------------------------------------

def test_categorize_accounts():
    result = ex.categorize_accounts([
        {"name": "IRA", "kind": "traditional_ira", "balance": 500_000},
        {"name": "Roth", "kind": "roth_ira", "balance": 150_000},
        {"name": "Brokerage", "kind": "brokerage", "balance": 100_000},
        {"name": "House", "kind": "home", "balance": 400_000},
    ])
    assert result["investable_total"] == 750_000
    assert result["totals_by_treatment"]["tax-deferred"] == 500_000
    assert result["totals_by_treatment"]["illiquid"] == 400_000


def test_categorize_unknown_kind_raises():
    with pytest.raises(ValueError):
        ex.categorize_accounts([{"kind": "crypto", "balance": 1}])


# -- module 2 ---------------------------------------------------------------

def test_income_statement_gap():
    result = ex.income_statement(75_000, social_security=30_000,
                                 pension=15_000)
    assert result["income_gap"] == 30_000
    assert result["monthly_gap"] == 2_500
    assert result["share_of_spending"]["savings_withdrawals"] == 0.4
    assert result["surplus"] == 0


def test_income_statement_surplus_and_validation():
    result = ex.income_statement(50_000, social_security=60_000)
    assert result["income_gap"] == 0 and result["surplus"] == 10_000
    with pytest.raises(ValueError):
        ex.income_statement(-1)


# -- module 4 ---------------------------------------------------------------

def test_inflation_purchasing_power():
    result = ex.inflation_purchasing_power(70_000)
    assert result["by_rate"][0.03][20]["nominal_cost"] == pytest.approx(
        70_000 * 1.03 ** 20)
    assert result["by_rate"][0.05][30][
        "real_value_of_fixed_dollar"] == pytest.approx(1 / 1.05 ** 30)
    # Higher inflation always costs more.
    assert (result["by_rate"][0.05][10]["nominal_cost"]
            > result["by_rate"][0.02][10]["nominal_cost"])


# -- module 5 ---------------------------------------------------------------

def test_withdrawal_rate():
    assert ex.withdrawal_rate(1_000_000, 40_000) == 0.04
    with pytest.raises(ValueError):
        ex.withdrawal_rate(0, 40_000)


def test_compare_withdrawal_rates_ordering():
    result = ex.compare_withdrawal_rates(1_000_000)
    endings = [result["by_rate"][r]["ending_balance"]
               for r in (0.03, 0.04, 0.05)]
    assert endings[0] > endings[1] > endings[2]
    assert result["by_rate"][0.04]["annual_withdrawal"] == 40_000
    assert len(result["by_rate"][0.04]["balances"]) == 31


def test_withdrawal_path_depletion():
    result = ex.withdrawal_path(100_000, 40_000, years=10,
                                returns=[0.0] * 10)
    assert result["depleted_year"] == 3  # 100k covers 2 full withdrawals
    assert result["ending_balance"] == 0
    assert result["total_withdrawn"] == 80_000


def test_sequence_risk_early_crash_worse_same_average():
    result = ex.sequence_risk()
    assert result["early_crash"]["ending_balance"] < \
        result["late_crash"]["ending_balance"]
    assert result["ending_difference"] > 0
    # Identical return set reversed: averages must match exactly.
    assert sum(ex.EARLY_CRASH_RETURNS) == sum(ex.LATE_CRASH_RETURNS)


# -- module 3 ---------------------------------------------------------------

def test_historical_allocation_path_uses_real_history():
    result = ex.historical_allocation_path(
        2000, years=10, stock_alloc=1.0, starting_balance=100_000)
    assert result["worst_year_return"] < 0  # dot-com bust included
    assert len(result["balances"]) == 11
    # All-bond path differs from all-stock over the same decade.
    bonds = ex.historical_allocation_path(
        2000, years=10, stock_alloc=0.0, starting_balance=100_000)
    assert bonds["ending_balance"] != result["ending_balance"]


def test_historical_allocation_out_of_range_raises():
    with pytest.raises(ValueError):
        ex.historical_allocation_path(1900, years=10)
    with pytest.raises(ValueError):
        ex.historical_allocation_path(2000, stock_alloc=1.5)


def test_compare_allocations():
    result = ex.compare_allocations(1990, years=10)
    assert set(result) == {0.3, 0.6, 0.9}


# -- sandbox isolation --------------------------------------------------------

def test_sandbox_never_mutates_profile():
    profile = {"annual_expenses": 80_000,
               "accounts": [{"kind": "roth_ira", "balance": 10_000}],
               "unrelated_key": {"nested": [1, 2]}}
    original = copy.deepcopy(profile)
    sandbox = Sandbox.from_profile(profile)
    sandbox.set("annual_expenses", 1)
    sandbox.get("accounts")[0]["balance"] = 999
    sandbox.save_scenario("what-if")
    sandbox.reset()
    assert profile == original
    assert sandbox.get("annual_expenses") == 80_000  # reset to seed


def test_sandbox_save_load_compare_export():
    sandbox = Sandbox.from_profile({"annual_expenses": 75_000})
    sandbox.save_scenario("base")
    sandbox.set("annual_expenses", 90_000)
    sandbox.save_scenario("spend more")
    assert sandbox.scenario_names() == ["base", "spend more"]
    compared = sandbox.compare_scenarios()
    assert compared["base"]["annual_expenses"] == 75_000
    assert compared["spend more"]["annual_expenses"] == 90_000
    sandbox.load_scenario("base")
    assert sandbox.get("annual_expenses") == 75_000
    exported = sandbox.export_scenario("spend more")
    exported["annual_expenses"] = 1  # export is a copy
    assert sandbox.export_scenario("spend more")[
        "annual_expenses"] == 90_000
    sandbox.delete_scenario("base")
    assert sandbox.scenario_names() == ["spend more"]


def test_sandbox_rejects_unknown_input_and_scenario():
    sandbox = Sandbox()
    with pytest.raises(ValueError):
        sandbox.set("YOUR_SALARY", 1)
    with pytest.raises(ValueError):
        sandbox.load_scenario("missing")
    with pytest.raises(ValueError):
        sandbox.save_scenario("  ")


def test_get_sandbox_touches_only_its_session_key():
    session = {"profile": {"annual_expenses": 75_000}, "results": object()}
    profile_before = copy.deepcopy(session["profile"])
    sandbox = get_sandbox(session, session["profile"])
    sandbox.set("annual_expenses", 10)
    assert session["profile"] == profile_before
    assert get_sandbox(session) is sandbox  # stable across reruns
