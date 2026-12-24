"""Taxable cost-basis correctness: explicit basis, signed gains/losses.

Hand-computed from the 2026 tables (Single 62: standard deduction $16,100,
0% LTCG band to $49,450 taxable, NIIT threshold $200,000) in Texas unless a
test names a state, so federal figures stand alone.

Rules pinned here (IRS Topic No. 409 / Topic No. 559): gain or loss is amount
realized minus adjusted basis; losses net against the same return's gains,
deduct up to $3,000 against other income, and carry the excess forward; NIIT
is 3.8% of the lesser of net investment income and MAGI over the threshold.
Unknown basis (None) keeps the historical assumption -- half the starting
balance is basis -- so existing profiles do not change.
"""
import math
import os
import sys

import pytest

from retirement_sim import account_simulation as sim
from retirement_sim import config as cfg
from retirement_sim.account_simulation import Account, AccountPortfolio, AccountType

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))


def _portfolio(monkeypatch, status="Single", age=62, state="TX", partner_age=0):
    for key, value in {"CURRENT_YEAR": 2026, "FILING_STATUS": status, "YOUR_AGE": age,
                       "PARTNER_AGE": partner_age, "STATE_CHOICE": state,
                       "RETIREMENT_STATE_CHOICE": None, "INCLUDE_SOCIAL_SECURITY": True,
                       "CHILDREN": []}.items():
        monkeypatch.setattr(cfg, key, value, raising=False)
    pf = AccountPortfolio()
    pf.update_ages(age)
    pf.reset_yearly_income()
    return pf


def _sell(pf, amount, age=62):
    """One gross sale pass; returns the tax booked (negative = refund)."""
    _withdrawn, cost = pf._withdraw_single_pass(amount, your_age=age)
    return cost


def _ordinary(pf, amount, owner="you"):
    return pf.calculate_marginal_tax_on_income(amount, owner=owner, retirement=True)


# ---------------------------------------------------------------------------
# Starting basis: explicit preserved, unknown keeps the 50% assumption
# ---------------------------------------------------------------------------
class TestStartingBasis:
    @pytest.mark.parametrize("basis,expected", [
        (None, 50_000), (0, 0), (25_000, 25_000), (90_000, 90_000),
        (100_000, 100_000), (130_000, 130_000),  # underwater: kept, not clamped
    ])
    def test_explicit_basis_preserved(self, basis, expected):
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=basis)
        assert acct.cost_basis == expected

    def test_omitted_basis_is_unknown_default(self):
        assert Account("b", AccountType.TAXABLE, 100_000, "you").cost_basis == 50_000

    @pytest.mark.parametrize("basis", [-1, math.nan, math.inf, True])
    def test_invalid_basis_rejected(self, basis):
        with pytest.raises(ValueError):
            Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=basis)

    def test_basis_without_holdings_is_ignored(self):
        # A stale basis with a zero balance must not break the plan, and is
        # not kept (it would invent a loss on the first contribution's sale)
        # nor converted into an opening loss carryforward.
        acct = Account("b", AccountType.TAXABLE, 0, "you", cost_basis=10_000)
        assert acct.cost_basis == 0.0

    def test_negative_balance_rejected(self):
        with pytest.raises(ValueError):
            Account("b", AccountType.TAXABLE, -100, "you")

    def test_non_taxable_basis_ignored(self):
        acct = Account("r", AccountType.ROTH_IRA, 100_000, "you", cost_basis=90_000)
        assert acct.cost_basis == 0.0

    def test_config_basis_per_owner(self, monkeypatch):
        for key, value in {"PARTNER_AGE": 60, "YOUR_BROKERAGE": 100_000,
                           "YOUR_BROKERAGE_COST_BASIS": 10_000,
                           "PARTNER_BROKERAGE": 100_000,
                           "PARTNER_BROKERAGE_COST_BASIS": 90_000}.items():
            monkeypatch.setattr(cfg, key, value, raising=False)
        pf = sim.create_initial_portfolio()
        assert pf.accounts["your_brokerage"].cost_basis == 10_000
        assert pf.accounts["partner_brokerage"].cost_basis == 90_000

    def test_config_unknown_basis_keeps_default(self, monkeypatch):
        for key, value in {"PARTNER_AGE": 60, "YOUR_BROKERAGE": 100_000,
                           "YOUR_BROKERAGE_COST_BASIS": None,
                           "PARTNER_BROKERAGE": 40_000,
                           "PARTNER_BROKERAGE_COST_BASIS": None}.items():
            monkeypatch.setattr(cfg, key, value, raising=False)
        pf = sim.create_initial_portfolio()
        assert pf.accounts["your_brokerage"].cost_basis == 50_000
        assert pf.accounts["partner_brokerage"].cost_basis == 20_000

    def test_single_household_has_no_partner_brokerage(self, monkeypatch):
        monkeypatch.setattr(cfg, "PARTNER_AGE", 0, raising=False)
        monkeypatch.setattr(cfg, "PARTNER_BROKERAGE_COST_BASIS", 90_000, raising=False)
        assert "partner_brokerage" not in sim.create_initial_portfolio().accounts


# ---------------------------------------------------------------------------
# Realization: partial / full / repeated / small, contributions, returns
# ---------------------------------------------------------------------------
class TestRealization:
    @pytest.mark.parametrize("basis,gain,basis_left", [
        (50_000, 12_500, 37_500), (90_000, 2_500, 67_500), (0, 25_000, 0),
        (100_000, 0, 75_000),
    ])
    def test_partial_liquidation(self, monkeypatch, basis, gain, basis_left):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=basis)
        pf.accounts = {"b": acct}
        _sell(pf, 25_000)
        assert pf.year_investment_income == pytest.approx(gain)
        assert acct.balance == pytest.approx(75_000)
        assert acct.cost_basis == pytest.approx(basis_left)

    @pytest.mark.parametrize("basis,gain", [(50_000, 50_000), (100_000, 0),
                                            (130_000, -30_000)])
    def test_full_liquidation(self, monkeypatch, basis, gain):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=basis)
        pf.accounts = {"b": acct}
        _sell(pf, 100_000)
        assert pf.year_investment_income == pytest.approx(gain)
        assert acct.balance == 0 and acct.cost_basis == 0

    def test_repeated_sales_equal_one_sale(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=40_000)
        pf.accounts = {"b": acct}
        for _ in range(3):
            _sell(pf, 10_000)
        # 30% sold: gain 30,000 x 60% = 18,000; basis 40,000 x 70% = 28,000.
        assert pf.year_investment_income == pytest.approx(18_000)
        assert acct.cost_basis == pytest.approx(28_000)

    def test_basis_persists_across_years_income_resets(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=50_000)
        pf.accounts = {"b": acct}
        _sell(pf, 25_000)
        pf.reset_yearly_income()
        assert pf.year_investment_income == 0
        _sell(pf, 25_000)  # ratio unchanged: another 12,500 of gain
        assert pf.year_investment_income == pytest.approx(12_500)
        assert acct.cost_basis == pytest.approx(25_000)

    @pytest.mark.parametrize("balance,basis,sell,gain,basis_left", [
        (100, 0, 10, 10, 0),        # was: no tax booked, basis erased
        (80, 40, 40, 20, 20),       # was: basis zeroed by the $100 shortcut
        (100, 150, 100, -50, 0),    # small underwater account still loses
    ])
    def test_small_accounts(self, monkeypatch, balance, basis, sell, gain, basis_left):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, balance, "you", cost_basis=basis)
        pf.accounts = {"b": acct}
        _sell(pf, sell)
        assert pf.year_investment_income == pytest.approx(gain)
        assert acct.cost_basis == pytest.approx(basis_left)

    def test_contribution_and_return_blend_basis(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        acct = Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=50_000)
        pf.accounts = {"b": acct}
        pf.contribute("b", 50_000)      # new money is all basis
        assert (acct.balance, acct.cost_basis) == (150_000, 100_000)
        pf.apply_returns(0.10)          # growth is all gain
        assert acct.balance == pytest.approx(165_000)
        assert acct.cost_basis == pytest.approx(100_000)
        _sell(pf, 33_000)               # 20% sold: basis sold 20,000, gain 13,000
        assert pf.year_investment_income == pytest.approx(13_000)
        assert acct.cost_basis == pytest.approx(80_000)


# ---------------------------------------------------------------------------
# Losses: netting, the $3,000 limit, carryforward, per-return separation
# ---------------------------------------------------------------------------
class TestLosses:
    def test_loss_nets_against_same_year_gain(self, monkeypatch):
        """Ordinary 60,000 + gain 25,000 - loss 20,000 = net gain 5,000.
        Taxable ordinary 43,900 (tax 5,020); the 5,000 stacks to 48,900,
        inside the 0% band, so the whole year costs 5,020."""
        pf = _portfolio(monkeypatch)
        pf.accounts = {
            "gain": Account("gain", AccountType.TAXABLE, 50_000, "you", cost_basis=0),
            "loss": Account("loss", AccountType.TAXABLE, 80_000, "you", cost_basis=100_000),
        }
        booked = _ordinary(pf, 60_000)
        # Sell the gain account specifically (the waterfall itself now
        # sells lowest-gain-ratio first, i.e. the loss account).
        gain_acct = pf.accounts.pop("gain")
        pf.accounts = {"gain": gain_acct}
        booked += _sell(pf, 25_000)
        pf.accounts = {"loss": Account("loss", AccountType.TAXABLE, 80_000,
                                       "you", cost_basis=100_000)}
        booked += _sell(pf, 80_000)     # the full loss account: -20,000
        assert pf.year_investment_income == pytest.approx(5_000)
        assert booked == pytest.approx(5_020.0)

    def test_loss_limit_and_carryforward_across_years(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 80_000, "you",
                                    cost_basis=110_000)}
        # Year 1: ordinary 60,000, loss 30,000 -> deduct 3,000.
        # Taxable 60,000-3,000-16,100 = 40,900: 1,240 + 12% x 28,500 = 4,660.
        booked = _ordinary(pf, 60_000) + _sell(pf, 80_000)
        assert booked == pytest.approx(4_660.0)
        assert pf._household_magi() == pytest.approx(57_000)  # not 30,000
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(27_000)
        # Year 2: a 20,000 gain is sheltered; 7,000 of loss remains, deduct 3,000.
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 20_000, "you", cost_basis=0)}
        booked = _ordinary(pf, 60_000) + _sell(pf, 20_000)
        assert booked == pytest.approx(4_660.0)
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(4_000)
        # Year 3: gain 10,000 - carryforward 4,000 = 6,000 net, stacking
        # 43,900 -> 49,900: 450 over the 0% band at 15% = 67.50 over 5,020.
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 10_000, "you", cost_basis=0)}
        booked = _ordinary(pf, 60_000) + _sell(pf, 10_000)
        assert booked == pytest.approx(5_020.0 + 67.50)
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == 0

    def test_carryforward_shelters_home_sale_gain(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        # The carryforward alone already deducts 3,000 this year, so ordinary
        # 60,000 is taxed as 57,000 (4,660, as above) before any sale.
        booked = _ordinary(pf, 60_000)
        # The 20,000 home gain is fully sheltered and the remaining 10,000
        # loss still deducts the same 3,000: the sale itself books nothing.
        booked += pf._tax_home_sale_gain(20_000)
        assert booked == pytest.approx(4_660.0)

    def test_seeded_salary_gets_carryforward_credit(self, monkeypatch):
        # Salary tax prepaid outside marginal booking (working years): the
        # $3,000 deduction at 12% is a $360 credit, not consumed silently.
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 27_000
        pf.year_ordinary_income = 60_000
        assert pf._seeded_carryforward_credit({"you": 60_000}) == pytest.approx(360.0)
        assert pf.capital_loss_carryforward["you"] == 27_000  # restored

    def test_partner_loss_does_not_shelter_you_on_two_returns(self, monkeypatch):
        pf = _portfolio(monkeypatch, partner_age=60)  # Single + partner = two returns
        assert pf.two_returns
        pf.accounts = {
            "yours": Account("yours", AccountType.TAXABLE, 25_000, "you", cost_basis=0),
            "theirs": Account("theirs", AccountType.TAXABLE, 80_000, "partner",
                              cost_basis=100_000),
        }
        _sell(pf, 105_000)
        assert pf._effective_capital_income("you") == pytest.approx(25_000)
        assert pf._effective_capital_income("partner") == pytest.approx(-3_000)
        pf.reset_yearly_income()
        # The partner had no ordinary income this year, so none of the
        # $3,000 deduction was absorbed on their return: the whole $20,000
        # loss carries forward (it is not wasted in a no-tax year).
        assert pf.capital_loss_carryforward == {"you": 0.0, "partner": 20_000}

    def test_partner_loss_nets_on_a_joint_return(self, monkeypatch):
        pf = _portfolio(monkeypatch, status="MFJ", partner_age=62)
        assert not pf.two_returns
        pf.accounts = {
            "yours": Account("yours", AccountType.TAXABLE, 25_000, "you", cost_basis=0),
            "theirs": Account("theirs", AccountType.TAXABLE, 80_000, "partner",
                              cost_basis=100_000),
        }
        _sell(pf, 105_000)
        assert pf._effective_capital_income("you") == pytest.approx(5_000)


# ---------------------------------------------------------------------------
# Capital-gains tax, NIIT, state tax on the gain portion only
# ---------------------------------------------------------------------------
class TestGainTaxes:
    def test_deduction_shelters_explicit_basis_gain(self, monkeypatch):
        """Ordinary 10,000, gain 60,000 (sell 120,000 with 60,000 basis):
        deduction 16,100 shelters 10,000 ordinary + 6,100 gain; 53,900 taxed
        from 0: 4,450 over the 0% band at 15% = 667.50."""
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 120_000, "you",
                                    cost_basis=60_000)}
        booked = _ordinary(pf, 10_000) + _sell(pf, 120_000)
        assert booked == pytest.approx(667.50)

    def test_only_gain_portion_taxed_at_15_percent(self, monkeypatch):
        """Ordinary 100,000; sell 200,000 with 180,000 basis = 20,000 gain,
        all above the 0% band: 3,000 of LTCG tax, not 15% of proceeds."""
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 200_000, "you",
                                    cost_basis=180_000)}
        _ordinary(pf, 100_000)
        assert _sell(pf, 200_000) == pytest.approx(3_000.0)

    def test_niit_on_net_gain_over_threshold(self, monkeypatch):
        """Ordinary 190,000 + gain 100,000 (sell 400,000, basis 300,000):
        MAGI 290,000, NIIT 3.8% x min(100,000, 90,000) = 3,420."""
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 400_000, "you",
                                    cost_basis=300_000)}
        _ordinary(pf, 190_000)
        _sell(pf, 400_000)
        assert pf.total_niit_paid == pytest.approx(3_420.0)

    def test_return_of_basis_pays_no_niit(self, monkeypatch):
        """Ordinary 190,000; sell 1,000,000 with 990,000 basis = 10,000 gain.
        MAGI 200,000 is not over the threshold: no NIIT on the basis."""
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 1_000_000, "you",
                                    cost_basis=990_000)}
        _ordinary(pf, 190_000)
        _sell(pf, 1_000_000)
        assert pf.total_niit_paid == pytest.approx(0.0)

    def test_later_ordinary_income_brings_niit_onto_gains(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 100_000, "you", cost_basis=0)}
        _sell(pf, 100_000)
        assert pf.total_niit_paid == pytest.approx(0.0)
        _ordinary(pf, 150_000)  # MAGI 250,000: 3.8% x min(100,000, 50,000)
        assert pf.total_niit_paid == pytest.approx(1_900.0)

    @pytest.mark.parametrize("state", ["TX", "CA", "AR", "SC", "WI"])
    def test_state_tax_on_gain_share_only(self, monkeypatch, state):
        """Ordinary 60,000, then sell 200,000 with 100,000 basis (100,000
        gain): state tax is the whole-year state figure on ordinary plus the
        state's share of the gain (AR excludes 50%, SC 44%, WI 30%)."""
        pf = _portfolio(monkeypatch, state=state)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 200_000, "you",
                                    cost_basis=100_000)}
        _ordinary(pf, 60_000)
        before = pf.total_state_taxes_paid
        _sell(pf, 200_000)
        model = pf._state_model("you")
        share = pf._state_gain_share("you")
        expected = (model.calculate_tax(max(0.0, 60_000 + share * 100_000 - model.deduction))
                    - model.calculate_tax(max(0.0, 60_000 - model.deduction)))
        assert pf.total_state_taxes_paid - before == pytest.approx(expected)
        if state == "TX":
            assert expected == 0
        elif state == "AR":
            assert share == pytest.approx(0.5)

    def test_state_loss_deduction(self, monkeypatch):
        """CA: ordinary 100,000, loss 30,000 -> state base drops by the
        deductible 3,000 (federal-style limit, documented approximation)."""
        pf = _portfolio(monkeypatch, state="CA")
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 80_000, "you",
                                    cost_basis=110_000)}
        _ordinary(pf, 100_000)
        before = pf.total_state_taxes_paid
        _sell(pf, 80_000)
        model = pf._state_model("you")
        expected = (model.calculate_tax(max(0.0, 97_000 - model.deduction))
                    - model.calculate_tax(max(0.0, 100_000 - model.deduction)))
        assert expected < 0
        assert pf.total_state_taxes_paid - before == pytest.approx(expected)


# ---------------------------------------------------------------------------
# Persistence / widget sync / household clearing
# ---------------------------------------------------------------------------
class TestPersistence:
    def test_profile_round_trip_explicit_and_unknown(self):
        from utils.profile_io import deserialize_overrides, serialize_overrides
        ov = {"YOUR_BROKERAGE_COST_BASIS": 12_345, "PARTNER_BROKERAGE_COST_BASIS": None}
        back = deserialize_overrides(serialize_overrides(ov))
        assert back["YOUR_BROKERAGE_COST_BASIS"] == 12_345
        assert back["PARTNER_BROKERAGE_COST_BASIS"] is None

    def test_profile_negative_basis_dropped_not_crashed(self):
        from utils.profile_io import deserialize_overrides, serialize_overrides
        back = deserialize_overrides(serialize_overrides(
            {"YOUR_BROKERAGE_COST_BASIS": -5}))
        assert "YOUR_BROKERAGE_COST_BASIS" not in back

    def test_widget_sync_known_and_unknown(self):
        from utils.widget_sync import sync_widgets_from_overrides

        class FakeSt:
            pass
        st = FakeSt()
        st.session_state = {"user_overrides": {"YOUR_BROKERAGE_COST_BASIS": 12_345}}
        sync_widgets_from_overrides(st)
        assert st.session_state["ai_your_brk_basis"] == 12_345
        assert st.session_state["ai_your_brk_basis_known"] is True
        assert st.session_state["ai_partner_brk_basis_known"] is False
        st.session_state = {"user_overrides": {"YOUR_BROKERAGE_COST_BASIS": None}}
        sync_widgets_from_overrides(st)
        assert st.session_state["ai_your_brk_basis_known"] is False

    def test_clear_partner_clears_basis_to_unknown(self):
        from utils.household import clear_partner
        ov = {"PARTNER_AGE": 60, "PARTNER_BROKERAGE": 50_000,
              "PARTNER_BROKERAGE_COST_BASIS": 40_000}
        clear_partner(ov)
        assert ov["PARTNER_BROKERAGE"] == 0
        assert ov["PARTNER_BROKERAGE_COST_BASIS"] is None


def _accounts_script():
    import os
    import sys
    sys.path.insert(0, os.environ["BASIS_TEST_UI_DIR"])
    import streamlit as st
    from components import account_inputs
    account_inputs.render(st)


class TestAccountsUi:
    def _app(self, monkeypatch, **overrides):
        from streamlit.testing.v1 import AppTest
        monkeypatch.setenv("BASIS_TEST_UI_DIR",
                           os.path.join(os.path.dirname(os.path.dirname(
                               os.path.abspath(__file__))), "ui"))
        at = AppTest.from_function(_accounts_script, default_timeout=60)
        at.session_state["user_overrides"] = dict(overrides)
        at.run()
        assert not at.exception, at.exception
        return at

    def test_unknown_basis_stays_none_until_known(self, monkeypatch):
        at = self._app(monkeypatch, PARTNER_AGE=0, YOUR_BROKERAGE=100_000)
        assert at.session_state["user_overrides"]["YOUR_BROKERAGE_COST_BASIS"] is None
        assert "ai_your_brk_basis" not in [w.key for w in at.number_input]
        at.toggle(key="ai_your_brk_basis_known").set_value(True).run()
        # Seeded at half the balance, now explicit and editable.
        assert at.number_input(key="ai_your_brk_basis").value == 50_000
        at.number_input(key="ai_your_brk_basis").set_value(90_000).run()
        assert at.session_state["user_overrides"]["YOUR_BROKERAGE_COST_BASIS"] == 90_000
        at.toggle(key="ai_your_brk_basis_known").set_value(False).run()
        assert at.session_state["user_overrides"]["YOUR_BROKERAGE_COST_BASIS"] is None

    def test_explicit_basis_shows_and_partner_clears_when_single(self, monkeypatch):
        at = self._app(monkeypatch, PARTNER_AGE=0, YOUR_BROKERAGE=100_000,
                       YOUR_BROKERAGE_COST_BASIS=0,
                       PARTNER_BROKERAGE_COST_BASIS=40_000)
        assert at.toggle(key="ai_your_brk_basis_known").value is True
        assert at.number_input(key="ai_your_brk_basis").value == 0
        assert at.session_state["user_overrides"]["PARTNER_BROKERAGE_COST_BASIS"] is None
