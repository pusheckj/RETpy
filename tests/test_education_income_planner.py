"""Financial Overview + Income Planner: hand-checked values, seeding."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.income_planner import (
    financial_overview,
    income_planner,
    tool_defaults,
)
from education.profile_context import exercise_defaults

OVERRIDES = {
    "YOUR_401K": 400_000, "YOUR_ROTH_IRA": 200_000,
    "YOUR_BROKERAGE": 150_000, "YOUR_CASH": 50_000,
    "HOME_VALUE": 600_000, "MORTGAGE_BALANCE": 200_000,
    "YOUR_SS_MONTHLY_FRA": 2_500, "YOUR_PENSION_MONTHLY": 1_000,
    "CURRENT_ANNUAL_EXPENSES": 72_000, "STOCK_ALLOCATION": 0.7,
    "EXPECTED_INFLATION": 0.03, "YOUR_AGE": 67, "PLAN_UNTIL_AGE": 95,
    "SPEND_DISCRETIONARY_MONTHLY": 2_000,
}


def test_overview_hand_checked():
    r = financial_overview(
        taxable=150_000, traditional=500_000, roth=150_000, cash=50_000,
        home_value=600_000, mortgage=200_000, social_security=36_000,
        pension=12_000, essential_spending=48_000,
        discretionary_spending=24_000)
    assert r["investable_assets"] == 850_000
    assert r["home_equity"] == 400_000
    assert r["total_assets"] == 1_450_000
    assert r["net_worth"] == 1_250_000
    assert r["liquid_reserves"] == 200_000
    assert r["guaranteed_income"] == 48_000
    assert r["income_gap"] == 24_000
    assert r["monthly_gap"] == 2_000
    assert r["portfolio_dependence"] == pytest.approx(1 / 3)
    assert r["initial_withdrawal_rate"] == pytest.approx(24_000 / 850_000)
    assert r["cash_months_of_essential"] == 12.5
    assert r["account_shares"]["traditional"] == pytest.approx(500 / 850)
    assert "today" in r["assumptions"].lower()


def test_overview_surplus_and_validation():
    r = financial_overview(social_security=60_000, essential_spending=48_000)
    assert r["income_gap"] == 0 and r["surplus"] == 12_000
    assert r["initial_withdrawal_rate"] is None  # no investable assets
    with pytest.raises(ValueError):
        financial_overview(taxable=-1)


def test_planner_inflation_adjusted_hand_checked():
    # 0% real return, 0% inflation: withdraw 10k/yr for 5 years.
    r = income_planner(portfolio=100_000, annual_spending=50_000,
                       social_security=30_000, pension=10_000,
                       inflation=0.0, years=5, real_return_override=0.0)
    assert r["first_year_withdrawal_real"] == 10_000
    assert r["initial_withdrawal_rate"] == 0.10
    assert r["ending_balance_real"] == 50_000
    assert r["ending_balance_nominal"] == 50_000
    assert r["total_withdrawn_real"] == 50_000
    assert r["depleted_year"] is None
    assert r["guaranteed_share_first_year"] == 0.8


def test_planner_nominal_real_reconcile_and_cola():
    # SS COLA = inflation (level real); pension no COLA (shrinks real).
    r = income_planner(portfolio=1_000_000, annual_spending=72_000,
                       social_security=36_000, pension=12_000,
                       inflation=0.03, years=10,
                       real_return_override=0.0)
    for row in r["rows"]:
        y = row["year"]
        assert row["spending_real"] == pytest.approx(72_000)
        assert row["spending_nominal"] == pytest.approx(
            72_000 * 1.03 ** y)
        assert row["social_security_real"] == pytest.approx(36_000)
        assert row["pension_real"] == pytest.approx(12_000 / 1.03 ** y)
        assert row["balance_end_nominal"] == pytest.approx(
            row["balance_end_real"] * 1.03 ** y)
    # Required withdrawal grows in real terms as the pension erodes.
    assert (r["rows"][-1]["withdrawal_required_real"]
            > r["rows"][0]["withdrawal_required_real"])


def test_planner_fixed_nominal_spending_declines_real():
    r = income_planner(portfolio=1_000_000, annual_spending=50_000,
                       inflation=0.10, years=3, real_return_override=0.0,
                       spending_mode="fixed_nominal")
    assert [row["spending_nominal"] for row in r["rows"]] == [50_000] * 3
    assert r["rows"][0]["spending_real"] == pytest.approx(50_000 / 1.1)
    assert r["rows"][2]["spending_real"] == pytest.approx(50_000 / 1.1 ** 3)


def test_planner_depletion_shortfall_and_sensitivity():
    r = income_planner(portfolio=30_000, annual_spending=50_000,
                       social_security=0, pension=0,
                       inflation=0.0, years=5, real_return_override=0.0)
    assert r["depleted_year"] == 1  # 30k cannot cover 50k in year 1
    assert r["rows"][0]["withdrawal_actual_real"] == 30_000
    assert r["rows"][0]["shortfall_real"] == 20_000
    assert r["rows"][0]["funded_share"] == pytest.approx(0.6)
    base = income_planner(portfolio=850_000, annual_spending=72_000,
                          social_security=36_000, pension=12_000,
                          inflation=0.0275, years=30)
    s = base["sensitivity"]
    assert (s["Spending 10% lower"]["ending_balance_real"]
            > base["ending_balance_real"]
            > s["Spending 10% higher"]["ending_balance_real"])
    assert (s["Real return 2 points higher"]["ending_balance_real"]
            > s["Real return 2 points lower"]["ending_balance_real"])


def test_planner_monte_carlo_seeded_and_extremes():
    kwargs = dict(portfolio=850_000, annual_spending=72_000,
                  social_security=36_000, pension=12_000, years=30,
                  simulations=500, seed=7)
    a, b = income_planner(**kwargs), income_planner(**kwargs)
    assert a["monte_carlo"] == b["monte_carlo"]  # reproducible
    assert 0.0 <= a["monte_carlo"]["share_lasted"] <= 1.0
    assert "not a guarantee" in a["monte_carlo"]["assumptions"]
    covered = income_planner(portfolio=100_000, annual_spending=40_000,
                             social_security=40_000, years=30,
                             simulations=200, seed=7)
    assert covered["monte_carlo"]["share_lasted"] == 1.0
    hopeless = income_planner(portfolio=10_000, annual_spending=100_000,
                              years=30, simulations=200, seed=7)
    assert hopeless["monte_carlo"]["share_lasted"] == 0.0
    with pytest.raises(ValueError):
        income_planner(spending_mode="whatever")
    with pytest.raises(ValueError):
        income_planner(simulations=10)


def test_tool_defaults_from_entered_values():
    seed = exercise_defaults({"user_overrides": copy.deepcopy(OVERRIDES)})
    values, entered = tool_defaults(seed)
    assert values["portfolio"] == 800_000
    assert values["traditional"] == 400_000 and values["cash"] == 50_000
    assert values["social_security"] == 30_000
    assert values["pension"] == 12_000
    assert values["annual_spending"] == 72_000
    assert values["discretionary_spending"] == 24_000
    assert values["essential_spending"] == 48_000
    assert values["inflation"] == 0.03 and values["years"] == 28
    assert values["stock_alloc"] == 0.7
    assert "portfolio" in entered and "other_income" not in entered
    generic, entered_generic = tool_defaults(None)
    assert entered_generic == set() and generic["portfolio"] == 850_000
    # Hide-amounts: exercise_defaults is None, so generic example only.
    assert exercise_defaults(
        {"user_overrides": OVERRIDES, "hide_amounts": True}) is None
    # Defaults are never mutated.
    before = copy.deepcopy(seed)
    tool_defaults(seed)
    assert seed == before


def test_checkup_needs_wants_seed_split():
    seed = exercise_defaults({"simple_inputs": {
        "cash_savings": 12_000, "needs_monthly": 3_000,
        "wants_monthly": 1_000}})
    values, entered = tool_defaults(seed)
    assert values["annual_spending"] == 48_000
    assert values["discretionary_spending"] == 12_000
    assert values["essential_spending"] == 36_000
    assert values["cash"] == 12_000 and "cash" in entered


_SCRIPT = """
import sys
sys.path.insert(0, "ui")
import streamlit as st
from education.income_planner import render_income_tools
from education.profile_context import exercise_defaults
render_income_tools(defaults=exercise_defaults(st.session_state))
"""


def test_profile_first_seeds_inputs():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(_SCRIPT)
    at.session_state["user_overrides"] = dict(OVERRIDES)
    at.run(timeout=120)
    assert not at.exception, at.exception
    by_key = {w.key: w for w in at.number_input}
    assert by_key["income-overview-traditional"].value == 400_000
    assert by_key["income-overview-cash"].value == 50_000


def test_learn_first_then_profile_reseeds_edited_preserved():
    """Jacob's order: open Learn on the generic example, load profile."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(_SCRIPT).run(timeout=120)
    assert not at.exception, at.exception
    by_key = {w.key: w for w in at.number_input}
    assert by_key["income-overview-traditional"].value == 500_000
    by_key["income-overview-cash"].set_value(12_345)  # visitor edit
    at.session_state["user_overrides"] = dict(OVERRIDES)
    at.run(timeout=120)
    assert not at.exception, at.exception
    by_key = {w.key: w for w in at.number_input}
    assert by_key["income-overview-traditional"].value == 400_000
    assert by_key["income-overview-home_value"].value == 600_000
    assert by_key["income-overview-cash"].value == 12_345  # edit kept
    # Profile itself untouched by the tool.
    assert at.session_state["user_overrides"] == OVERRIDES
