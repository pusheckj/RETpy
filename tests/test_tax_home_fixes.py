"""Tax/home fixes: stale brokerage basis, loss carryforwards in no-tax
years, home equity collected twice, and supplemental withdrawals credited
gross in the solvency test.

Hand figures use the 2026 Single tables (standard deduction $16,100 at 62)
in Texas unless a test says otherwise.
"""
import pytest

from retirement_sim import account_simulation as sim
from retirement_sim import config as cfg
from retirement_sim.account_simulation import Account, AccountPortfolio, AccountType


def _cfg(monkeypatch, **overrides):
    values = {"CURRENT_YEAR": 2026, "FILING_STATUS": "Single", "YOUR_AGE": 62,
              "PARTNER_AGE": 0, "STATE_CHOICE": "TX",
              "RETIREMENT_STATE_CHOICE": None, "CHILDREN": [],
              "HOME_VALUE": 0, "MORTGAGE_BALANCE": 0, "HOME_EQUITY": 0,
              "INCLUDE_SOCIAL_SECURITY": False}
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setattr(cfg, key, value, raising=False)


def _portfolio(monkeypatch, age=62, **overrides):
    _cfg(monkeypatch, YOUR_AGE=age, **overrides)
    pf = AccountPortfolio()
    pf.update_ages(age)
    pf.reset_yearly_income()
    pf.update_ages(age)
    pf.home_equity = 0.0
    return pf


# ---------------------------------------------------------------------------
# (25) Brokerage basis with a zero balance must not break the plan
# ---------------------------------------------------------------------------
class TestZeroBalanceBasis:
    def test_basis_with_no_holdings_is_ignored_not_raised(self):
        acct = Account("b", AccountType.TAXABLE, 0, "you", cost_basis=90_000)
        assert acct.balance == 0
        assert acct.cost_basis == 0.0

    def test_first_contribution_invents_no_loss(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.accounts = {"b": Account("b", AccountType.TAXABLE, 0, "you",
                                    cost_basis=90_000)}
        pf.contribute("b", 10_000)
        pf._withdraw_single_pass(10_000, your_age=62)
        # Sold for exactly its (real) basis: no gain, and no invented loss
        # from the stale $90,000.
        assert pf.year_investment_income == pytest.approx(0.0)

    def test_plan_with_zero_brokerage_and_stale_basis_runs(self, monkeypatch):
        _cfg(monkeypatch, PARTNER_AGE=60, YOUR_BROKERAGE=0,
             YOUR_BROKERAGE_COST_BASIS=90_000, PARTNER_BROKERAGE=0,
             PARTNER_BROKERAGE_COST_BASIS=40_000)
        pf = sim.create_initial_portfolio()
        assert pf.accounts["your_brokerage"].cost_basis == 0.0
        assert pf.accounts["partner_brokerage"].cost_basis == 0.0
        # Not converted into an opening loss carryforward either: a stale
        # basis is not evidence of a realized loss.
        assert pf.capital_loss_carryforward == {"you": 0.0, "partner": 0.0}


# ---------------------------------------------------------------------------
# (23) Saved losses are not wasted in years with no taxable income
# ---------------------------------------------------------------------------
class TestCarryforwardInNoTaxYears:
    def test_no_income_year_preserves_the_whole_loss(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        pf.year_ordinary_income = 0.0
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(30_000)

    def test_income_below_the_deduction_preserves_it(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        pf.year_ordinary_income = 10_000  # under the $16,100 deduction
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(30_000)

    def test_only_the_absorbed_part_is_consumed(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        # $17,100 of ordinary income is $1,000 over the deduction, so only
        # $1,000 of the $3,000 deduction shelters anything.
        pf.year_ordinary_income = 17_100
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(29_000)

    def test_taxable_year_still_consumes_the_full_limit(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        pf.year_ordinary_income = 60_000
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(27_000)

    def test_new_loss_in_a_no_tax_year_carries_whole(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.year_investment_income = -30_000
        pf.year_ordinary_income = 0.0
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(30_000)

    def test_gain_sheltering_counts_but_the_rest_is_preserved(self, monkeypatch):
        pf = _portfolio(monkeypatch)
        pf.capital_loss_carryforward["you"] = 30_000
        pf.year_investment_income = 20_000  # sheltered by the carryforward
        pf.year_ordinary_income = 0.0
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward["you"] == pytest.approx(10_000)

    def test_each_return_is_judged_on_its_own_income(self, monkeypatch):
        pf = _portfolio(monkeypatch, PARTNER_AGE=60)  # Single + partner
        assert pf.two_returns
        pf.capital_loss_carryforward = {"you": 10_000.0, "partner": 10_000.0}
        pf.year_ordinary_income = 60_000   # all yours; partner has none
        pf.year_partner_income = 0.0
        pf.reset_yearly_income()
        assert pf.capital_loss_carryforward == {"you": 7_000.0,
                                                "partner": 10_000.0}


# ---------------------------------------------------------------------------
# (21) Home equity drawn as a backstop is not collected again at the sale
# ---------------------------------------------------------------------------
class TestHomeEquityCollectedOnce:
    def _owner(self, monkeypatch):
        pf = _portfolio(monkeypatch, HOME_VALUE=500_000, HOME_EQUITY=500_000,
                        TRACK_HOME_EQUITY_PAYDOWN=True, USE_HOME_AS_BACKUP=True)
        pf.add_account(Account("your_cash", AccountType.CASH, 0, "you"))
        pf.home_value = 500_000.0
        pf.mortgage_balance = 0.0
        pf.home_cost_basis = None
        pf.home_equity = 500_000 * cfg.HOME_EQUITY_ACCESSIBLE_PCT
        return pf

    def test_draw_is_settled_out_of_sale_proceeds(self, monkeypatch):
        pf = self._owner(monkeypatch)
        withdrawn, _cost = pf.withdraw_tax_efficient(100_000, your_age=62)
        assert withdrawn == pytest.approx(100_000)
        assert pf.home_equity_outstanding == pytest.approx(100_000)
        pf._sell_home(62, 0.06)
        # 500,000 - 30,000 selling costs - 100,000 already drawn, no tax
        # (basis unknown = value). Not the full 470,000 a second time.
        assert pf.accounts["your_cash"].balance == pytest.approx(370_000)
        assert pf.home_equity == 0.0
        assert pf.home_equity_outstanding == 0.0
        # The lifetime total stays for paths_using_home_equity reporting.
        assert pf.home_equity_used == pytest.approx(100_000)

    def test_settled_draw_does_not_net_against_the_next_home(self, monkeypatch):
        pf = self._owner(monkeypatch)
        pf.withdraw_tax_efficient(100_000, your_age=62)
        pf._sell_home(62, 0.06)
        pf._buy_home(62, {"price": 400_000, "loan": 300_000, "costs": 0,
                          "monthly": 1_800, "years": 30, "rate": 0.06})
        pf.refresh_home_equity()
        # New home: (400,000 - 300,000) x 85% accessible, undiminished by
        # the draw that was settled at the old home's sale.
        assert pf.home_equity == pytest.approx(85_000)

    def test_shortfall_is_paid_from_savings_not_the_sold_home(self, monkeypatch):
        pf = self._owner(monkeypatch)
        pf.home_value = 100_000.0
        pf.accounts["your_cash"].balance = 50_000.0
        pf.home_equity = 0.0
        pf.home_equity_used = 100_000.0
        pf.home_equity_outstanding = 100_000.0
        pf._sell_home(62, 0.06)
        # Proceeds 94,000 settle only part of the 100,000 draw; the 6,000
        # remainder comes out of cash, not a fresh draw on the sold home.
        assert pf.accounts["your_cash"].balance == pytest.approx(44_000)
        assert pf.home_equity_used == pytest.approx(100_000)
        assert pf.home_equity_outstanding == 0.0


# ---------------------------------------------------------------------------
# (4) Supplemental SS-tax / premium withdrawals count net, not gross
# ---------------------------------------------------------------------------
class TestSupplementalWithdrawalsNet:
    def _fund(self, monkeypatch, pf, **kwargs):
        true_premium = kwargs.pop("true_premium", 0.0)
        # Age 70: the whole true premium is the Medicare part.
        monkeypatch.setattr(pf, "quote_health_insurance_parts",
                            lambda *a, **k: (true_premium, 0.0))
        args = dict(your_age=70, adjusted_expenses=0.0, health_insurance=0.0,
                    ltc_cost=0.0, car_cost=0.0, ss_income=0.0, ss_tax=0.0,
                    rmd_total=0.0, rmd_tax=0.0, college_529_withdrawn=0.0,
                    healthcare_factor=1.0)
        args.update(kwargs)
        return sim._fund_net_expenses(pf, **args)

    def test_premium_supplemental_counts_net(self, monkeypatch):
        pf = _portfolio(monkeypatch, age=70)
        pf.add_account(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                               10_000, "you"))
        pf.year_ordinary_income = 100_000  # supplemental draw is taxed
        # True premium $10,000 vs $0 provisional: the whole $10,000 account
        # is withdrawn gross, its tax leaves net cash under the $10,000
        # need, so the year is not solvent. Crediting the gross amount
        # reported it solvent.
        ok, _rmd, _surplus = self._fund(monkeypatch, pf, true_premium=10_000.0)
        assert pf.get_total_balance() == pytest.approx(0.0)
        assert not ok

    def test_ss_tax_supplemental_counts_net(self, monkeypatch):
        pf = _portfolio(monkeypatch, age=70, INCLUDE_SOCIAL_SECURITY=True)
        pf.year_ordinary_income = 100_000
        # $40,000 of SS at this income is 85% taxable; the provisional quote
        # was $0, so the whole real SS tax is the supplemental need.
        ss_tax = pf.quote_marginal_tax_on_income(
            34_000, is_state_taxable=False, owner="you")
        assert ss_tax > 0
        # The account holds exactly the gross need; after tax on the draw
        # it delivers less, so the year fails.
        pf.add_account(Account("your_trad_ira", AccountType.TRADITIONAL_IRA,
                               ss_tax, "you"))
        ok, _rmd, _surplus = self._fund(
            monkeypatch, pf, adjusted_expenses=40_000.0, ss_income=40_000.0,
            ss_tax=0.0)
        assert pf.get_total_balance() == pytest.approx(0.0)
        assert not ok

    def test_fully_funded_supplemental_still_passes(self, monkeypatch):
        pf = _portfolio(monkeypatch, age=70)
        pf.add_account(Account("your_cash", AccountType.CASH, 50_000, "you"))
        ok, _rmd, _surplus = self._fund(monkeypatch, pf, true_premium=10_000.0)
        assert ok
        assert pf.get_total_balance() == pytest.approx(40_000)
