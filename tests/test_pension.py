"""Per-owner pension income (YOUR_/PARTNER_PENSION_*). Default $0 = unchanged."""
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_TESTS)
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.account_simulation import (  # noqa: E402
    run_detailed_simulation, working_year_cashflow,
)


@pytest.fixture
def pension(monkeypatch):
    for k, v in {"YOUR_AGE": 60, "PARTNER_AGE": 58,
                 "YOUR_PENSION_MONTHLY": 3000, "YOUR_PENSION_START_AGE": 65,
                 "YOUR_PENSION_COLA_PCT": 0.0, "YOUR_PENSION_TAXABLE_PCT": 1.0,
                 "YOUR_PENSION_SURVIVOR_PCT": 0.5,
                 "PARTNER_PENSION_MONTHLY": 0}.items():
        monkeypatch.setattr(cfg, k, v)
    return monkeypatch


def test_default_zero_pays_nothing(monkeypatch):
    monkeypatch.setattr(cfg, "YOUR_PENSION_MONTHLY", 0)
    monkeypatch.setattr(cfg, "PARTNER_PENSION_MONTHLY", 0)
    assert cfg.calculate_pension(90) == 0.0
    assert cfg.pension_by_person(90) == {
        "you": {"gross": 0.0, "taxable": 0.0},
        "partner": {"gross": 0.0, "taxable": 0.0}}


def test_starts_at_owner_start_age(pension):
    assert cfg.pension_by_person(64)["you"]["gross"] == 0.0
    assert cfg.pension_by_person(65)["you"]["gross"] == pytest.approx(36_000)


def test_no_cola_shrinks_in_todays_dollars(pension):
    infl = cfg.INFLATION_RATES["general"]
    got = cfg.pension_by_person(75)["you"]["gross"]
    assert got == pytest.approx(36_000 / (1 + infl) ** 10)


def test_cola_matching_inflation_stays_flat(pension):
    pension.setattr(cfg, "YOUR_PENSION_COLA_PCT", cfg.INFLATION_RATES["general"])
    assert cfg.pension_by_person(85)["you"]["gross"] == pytest.approx(36_000)


def test_taxable_share(pension):
    pension.setattr(cfg, "YOUR_PENSION_TAXABLE_PCT", 0.8)
    got = cfg.pension_by_person(65)["you"]
    assert got["gross"] == pytest.approx(36_000)
    assert got["taxable"] == pytest.approx(28_800)


def test_partner_pension_uses_partner_age(pension):
    pension.setattr(cfg, "PARTNER_PENSION_MONTHLY", 1000)
    pension.setattr(cfg, "PARTNER_PENSION_START_AGE", 65)
    # You are 66, partner 64: theirs has not started.
    assert cfg.pension_by_person(66)["partner"]["gross"] == 0.0
    assert cfg.pension_by_person(67)["partner"]["gross"] == pytest.approx(12_000)


def test_single_household_has_no_partner_pension(pension):
    pension.setattr(cfg, "PARTNER_AGE", 0)
    pension.setattr(cfg, "PARTNER_PENSION_MONTHLY", 5000)
    assert cfg.pension_by_person(70)["partner"]["gross"] == 0.0


def test_survivor_share_continues_to_partner(pension):
    got = cfg.pension_by_person(65, you_alive=False)
    assert got["you"]["gross"] == 0.0
    assert got["partner"]["gross"] == pytest.approx(18_000)
    assert cfg.pension_by_person(65, you_alive=False,
                                 partner_alive=False)["partner"]["gross"] == 0.0


def test_working_year_taxed_as_ordinary_income(pension):
    with_pension = working_year_cashflow(65)
    pension.setattr(cfg, "YOUR_PENSION_MONTHLY", 0)
    without = working_year_cashflow(65)
    assert with_pension["your_pension"] == pytest.approx(36_000)
    assert with_pension["your_agi"] - without["your_agi"] == pytest.approx(36_000)
    # Cash rises by the pension minus its tax; no FICA on a pension.
    assert with_pension["fica"] == pytest.approx(without["fica"])
    gain = with_pension["your_take_home"] - without["your_take_home"]
    assert 0 < gain < 36_000


def test_untaxed_share_is_cash_not_income(pension):
    pension.setattr(cfg, "YOUR_PENSION_TAXABLE_PCT", 0.0)
    cf = working_year_cashflow(65)
    pension.setattr(cfg, "YOUR_PENSION_MONTHLY", 0)
    without = working_year_cashflow(65)
    assert cf["your_agi"] == pytest.approx(without["your_agi"])
    assert cf["your_take_home"] - without["your_take_home"] == pytest.approx(36_000)


def test_pension_counts_toward_taxable_social_security(pension):
    # Working at 65 with SS claimed: pension income raises provisional income.
    pension.setattr(cfg, "SS_CLAIM_AGE", 62)
    pension.setattr(cfg, "YOUR_SS_MONTHLY_FRA", 2000)
    pension.setattr(cfg, "PARTNER_SS_MONTHLY_FRA", 0)
    pension.setattr(cfg, "YOUR_COMPENSATION_BY_AGE", {})
    pension.setattr(cfg, "PARTNER_BASE_SALARY", 0)
    pension.setattr(cfg, "PARTNER_SALARY", 0)
    with_pension = working_year_cashflow(65, partner_working=False)
    pension.setattr(cfg, "YOUR_PENSION_MONTHLY", 0)
    without = working_year_cashflow(65, partner_working=False)
    assert with_pension["social_security_taxable"] > without["social_security_taxable"]


def test_retirement_years_collect_and_offset_withdrawals(pension):
    pension.setattr(cfg, "YOUR_401K", 2_000_000)
    pension.setattr(cfg, "YOUR_BROKERAGE", 1_000_000)
    ok, pf = run_detailed_simulation(65, random_seed=1)
    assert ok
    assert pf.total_pension_income > 0
    pension_rows = [r for r in pf.withdrawal_log if r.get("pension", 0) > 0]
    assert pension_rows
    assert pension_rows[0]["pension"] == pytest.approx(36_000)
    # Same seed without the pension ends poorer (pension cash is real money).
    pension.setattr(cfg, "YOUR_PENSION_MONTHLY", 0)
    ok2, pf2 = run_detailed_simulation(65, random_seed=1)
    assert pf.get_total_balance() > pf2.get_total_balance()


def test_profile_round_trip_keeps_pension_keys():
    from utils.profile_io import deserialize_overrides, serialize_overrides
    overrides = {"YOUR_PENSION_MONTHLY": 3000, "YOUR_PENSION_START_AGE": 62,
                 "YOUR_PENSION_COLA_PCT": 0.02, "YOUR_PENSION_TAXABLE_PCT": 0.9,
                 "YOUR_PENSION_SURVIVOR_PCT": 0.75,
                 "PARTNER_PENSION_MONTHLY": 1200}
    back = deserialize_overrides(serialize_overrides(overrides))
    for k, v in overrides.items():
        assert back[k] == v


def test_widget_sync_maps_pension_widgets():
    from utils.widget_sync import DIRECT_MAPPINGS
    assert DIRECT_MAPPINGS["rg_your_pension_monthly"][0] == "YOUR_PENSION_MONTHLY"
    assert DIRECT_MAPPINGS["rg_partner_pension_cola"][0] == "PARTNER_PENSION_COLA_PCT"
    cast = DIRECT_MAPPINGS["rg_your_pension_taxable"][1]
    assert cast(0.9) == pytest.approx(90.0)


def test_pension_inputs_render_and_reach_overrides(monkeypatch):
    from streamlit.testing.v1 import AppTest

    def script():
        import os, sys
        sys.path[:0] = [os.environ["PEN_UI"], os.path.dirname(os.environ["PEN_UI"])]
        import streamlit as st
        from components import sec_retirement_goals
        sec_retirement_goals.render(st)

    monkeypatch.setenv("PEN_UI", _UI)
    at = AppTest.from_function(script, default_timeout=60)
    at.session_state["user_overrides"] = {
        "YOUR_AGE": 45, "PARTNER_AGE": 43,
        "YOUR_PENSION_MONTHLY": 3000, "PARTNER_PENSION_MONTHLY": 1000}
    at.run()
    assert not at.exception, at.exception
    labels = [w.label for w in at.number_input]
    assert "Your monthly pension ($)" in labels
    assert "Partner's monthly pension ($)" in labels
    ov = at.session_state["user_overrides"]
    assert ov["YOUR_PENSION_MONTHLY"] == 3000
    assert ov["YOUR_PENSION_START_AGE"] == 65
    assert ov["PARTNER_PENSION_TAXABLE_PCT"] == 1.0


def test_partner_pension_counted_once_when_partner_still_works(pension):
    from retirement_sim.account_simulation import (
        Account, AccountPortfolio, AccountType, simulate_retirement_year)
    pension.setattr(cfg, "PARTNER_PENSION_MONTHLY", 1000)
    pension.setattr(cfg, "PARTNER_PENSION_START_AGE", 58)
    p = AccountPortfolio()
    p.add_account(Account("your_brokerage", AccountType.TAXABLE, 2_000_000, "you"))
    p.add_account(Account("your_cash", AccountType.CASH, 200_000, "you"))
    # You 65 (pension 36k), partner 63 (pension 12k, still working: their pay
    # arrives as partner_income, their pension via the retirement collector).
    ok = simulate_retirement_year(p, 65, 60_000, 0.0, 1.0, 65, 1.0,
                                  partner_income=50_000, partner_magi=70_000,
                                  partner_working=True)
    assert ok
    # Partner pension has no COLA, so five years in it has shrunk in
    # today's dollars; yours starts this year at the full 36k.
    expected = 36_000 + 12_000 / (1 + cfg.INFLATION_RATES["general"]) ** 5
    assert p.withdrawal_log[-1]["pension"] == pytest.approx(expected)
    assert p.total_pension_income == pytest.approx(expected)
