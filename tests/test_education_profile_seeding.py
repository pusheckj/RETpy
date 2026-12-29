"""Exercises/diagrams/examples start from entered account values."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.diagrams import personalized_spec
from education.profile_context import account_rows, exercise_defaults, sandbox_seed

OVERRIDES = {
    "YOUR_401K": 400_000, "YOUR_ROTH_IRA": 200_000,
    "YOUR_BROKERAGE": 150_000, "YOUR_CASH": 50_000,
    "HOME_VALUE": 600_000, "MORTGAGE_BALANCE": 200_000,
    "YOUR_SS_MONTHLY_FRA": 2_500, "YOUR_PENSION_MONTHLY": 1_000,
    "CURRENT_ANNUAL_EXPENSES": 72_000, "STOCK_ALLOCATION": 0.7,
    "EXPECTED_INFLATION": 0.03, "YOUR_AGE": 67, "PLAN_UNTIL_AGE": 95,
}


def _state(**kw):
    return {"user_overrides": copy.deepcopy(OVERRIDES), **kw}


def test_defaults_from_entered_accounts():
    seed = exercise_defaults(_state())
    assert seed["starting_balance"] == 800_000
    assert seed["annual_spending"] == 72_000
    assert seed["annual_withdrawal"] == 30_000  # gap: 72k - 30k SS - 12k pension
    assert seed["stock_alloc"] == 0.7 and seed["stock_share"] == 70
    assert seed["traditional_balance"] == 400_000
    assert seed["inflation_rate"] == 3.0 and seed["years"] == 28
    names = {a["name"]: a["balance"] for a in seed["accounts"]}
    assert names["Your 401(k)"] == 400_000 and names["Home"] == 600_000


def test_hide_amounts_and_empty_fall_back_to_generic():
    assert exercise_defaults(_state(hide_amounts=True)) is None
    assert exercise_defaults({}) is None
    assert sandbox_seed(_state(hide_amounts=True)) is None


def test_never_mutates_profile():
    state = _state()
    before = copy.deepcopy(state)
    seed = exercise_defaults(state)
    seed["accounts"][0]["balance"] = 1
    seed["_facts"]["investable"] = 1
    assert state == before


def test_checkup_fills_gaps_only_when_entered():
    entered = {"simple_inputs": {"cash_savings": 12_000,
                                 "needs_monthly": 3_000, "wants_monthly": 1_000}}
    seed = exercise_defaults(entered)
    assert seed["starting_balance"] == 12_000
    assert seed["annual_spending"] == 48_000
    example = {"simple_inputs": {"cash_savings": 3_500,
                                 "needs_monthly": 2_300, "wants_monthly": 1_000}}
    assert exercise_defaults(example) is None


def test_personalized_diagrams_use_entered_values():
    seed = exercise_defaults(_state())
    spec = personalized_spec("Assets, debts, and what is left", seed)
    totals = [sum(vals[i] for _, vals in spec["segments"]) for i in range(3)]
    assert totals == [1_400_000, 200_000, 1_200_000]
    rates = personalized_spec("First-year withdrawals at 3, 4, and 5 percent", seed)
    assert rates["values"] == [24_000, 32_000, 40_000]
    assert personalized_spec("Assets, debts, and what is left", None) is None
    assert personalized_spec("What each part covers", seed) is None


def test_account_rows_nonzero_only():
    assert account_rows({"YOUR_CASH": 0, "YOUR_ROTH_IRA": 5}) == [
        {"name": "Your Roth IRA", "kind": "roth_ira", "balance": 5.0}]


def test_learn_opened_before_profile_load_reseeds_inputs():
    """Regression: Jacob opened Learn, then loaded his profile; lesson and
    sandbox inputs stayed on the generic example because Streamlit keeps a
    keyed widget's first value. Unedited widgets must follow the profile;
    a widget the visitor edited must keep their value."""
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
render_dashboard()
"""
    at = AppTest.from_string(script)
    at.session_state["education-sandbox-open"] = True  # lazy section
    at.session_state["education-library-open"] = True
    at.run(timeout=120)
    assert not at.exception, at.exception
    by_key = {w.key: w for w in at.number_input}
    assert by_key["exp-net-worth-balance-sheet-home_value"].value == 500_000
    assert by_key["education-sandbox-starting_balance-0"].value == 1_000_000
    # Visitor edits one input, then the profile arrives.
    by_key["exp-net-worth-balance-sheet-cash_savings"].set_value(12_345)
    at.session_state["user_overrides"] = dict(OVERRIDES)
    at.run(timeout=120)
    assert not at.exception, at.exception
    by_key = {w.key: w for w in at.number_input}
    assert by_key["exp-net-worth-balance-sheet-home_value"].value == 600_000
    assert by_key["exp-net-worth-balance-sheet-investable_assets"].value == 800_000
    assert by_key["exp-net-worth-balance-sheet-total_debts"].value == 200_000
    # Edited input preserved; sandbox followed the profile too.
    assert by_key["exp-net-worth-balance-sheet-cash_savings"].value == 12_345
    assert by_key["education-sandbox-starting_balance-0"].value == 800_000
    assert by_key["education-sandbox-annual_expenses-0"].value == 72_000


def test_mapped_exercise_reseeds_when_profile_arrives():
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
import streamlit as st
from education.exercises import render_exercise
render_exercise("withdrawal-rate", defaults=st.session_state.get("defaults"))
"""
    at = AppTest.from_string(script).run(timeout=120)
    assert at.number_input[0].value == 1_000_000
    at.session_state["defaults"] = {"starting_balance": 800_000, "stock_alloc": 0.7}
    at.run(timeout=120)
    assert not at.exception, at.exception
    assert at.number_input[0].value == 800_000
