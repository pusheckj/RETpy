"""Education profile injection: read-only, hide-amounts, fallback."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.content_mvp import MODULES
from education.profile_context import connect_lines, facts, sandbox_seed, snapshot

OVERRIDES = {
    "YOUR_401K": 400_000, "PARTNER_TRADITIONAL_IRA": 100_000,
    "YOUR_ROTH_IRA": 200_000, "YOUR_BROKERAGE": 150_000,
    "YOUR_CASH": 50_000, "HOME_VALUE": 600_000, "MORTGAGE_BALANCE": 200_000,
    "YOUR_SS_MONTHLY_FRA": 2_500, "YOUR_PENSION_MONTHLY": 1_000,
    "YOUR_PENSION_COLA_PCT": 0.02, "CURRENT_ANNUAL_EXPENSES": 72_000,
    "STOCK_ALLOCATION": 0.6, "BOND_ALLOCATION": 0.4,
    "EXPECTED_INFLATION": 0.0275, "YOUR_AGE": 67, "PLAN_UNTIL_AGE": 95,
    "CURRENT_YEAR": 2026,
}
LESSON = {"connect": {"prompt": "Look.", "fallback": "Generic.",
                      "profile_concepts": ["traditional account balance",
                                           "Roth account balance",
                                           "Social Security benefit",
                                           "planning horizon"]}}


def test_facts_derived():
    f = facts(OVERRIDES)
    assert f["traditional"] == 500_000 and f["investable"] == 900_000
    assert f["social_security_annual"] == 30_000
    assert f["income_gap"] == 72_000 - 42_000
    assert abs(f["withdrawal_rate"] - 30_000 / 900_000) < 1e-12
    assert f["birth_year"] == 1959 and f["planning_horizon_years"] == 28


def test_connect_lines_personalized():
    lines = connect_lines(LESSON, {"overrides": OVERRIDES, "hide_amounts": False})
    text = "\n".join(lines)
    assert "$500,000" in text and "$200,000" in text and "28 years" in text


def test_hide_amounts_never_emits_raw():
    lines = connect_lines(LESSON, {"overrides": OVERRIDES, "hide_amounts": True})
    text = "\n".join(lines)
    assert "$•••" in text and "500" not in text and "200,000" not in text


def test_no_profile_falls_back():
    assert connect_lines(LESSON, {"overrides": {}, "hide_amounts": False}) == []
    assert connect_lines({}, {"overrides": OVERRIDES}) == []


def test_snapshot_is_read_only_copy():
    state = {"user_overrides": copy.deepcopy(OVERRIDES), "hide_amounts": True}
    before = copy.deepcopy(state)
    snap = snapshot(state)
    snap["overrides"]["YOUR_401K"] = 1
    connect_lines(LESSON, snap)
    assert state == before and snap["hide_amounts"] is True


def test_every_real_lesson_gets_lines_or_clean_fallback():
    snap = {"overrides": OVERRIDES, "hide_amounts": False}
    personalized = 0
    for module in MODULES:
        for lesson in module["lessons"]:
            lines = connect_lines(lesson, snap)
            assert isinstance(lines, list)
            personalized += bool(lines)
    assert personalized >= 15  # most lessons map to real profile facts



def test_sandbox_seed_from_profile_and_hide_amounts():
    state = {"user_overrides": copy.deepcopy(OVERRIDES), "hide_amounts": False}
    seed = sandbox_seed(state)
    assert seed["starting_balance"] > 0 and seed["annual_spending"] > 0
    assert 0.0 <= seed["stock_alloc"] <= 1.0
    # Editable sandbox numbers must never seed from a hidden-amounts profile.
    assert sandbox_seed({**state, "hide_amounts": True}) is None
    assert sandbox_seed({}) is None
