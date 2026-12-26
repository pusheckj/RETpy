"""Education experiment laboratories (withdrawal / tax / crash)."""
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_TESTS)
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from education import labs  # noqa: E402


def test_registry_three_labs():
    assert set(labs.LABS) == {"withdrawal-strategies",
                              "tax-efficient-withdrawal",
                              "crash-and-recovery"}
    for spec in labs.LABS.values():
        assert spec.title and spec.prompt and spec.takeaway and spec.module
    with pytest.raises(ValueError):
        labs.get_lab("nope")


# -- withdrawal strategies --------------------------------------------------

def test_withdrawal_lab_fixed_matches_level_path():
    result = labs.withdrawal_strategy_lab(1_000_000, 40_000, years=30)
    fixed = result["by_path"]["expected"]["fixed"]
    assert fixed["withdrawals"] == [40_000.0] * 30
    assert fixed["total_withdrawn"] == 1_200_000
    assert result["initial_rate"] == pytest.approx(0.04)
    assert "before tax" in result["assumptions"]


def test_withdrawal_lab_percent_never_depletes_but_income_falls():
    result = labs.withdrawal_strategy_lab(500_000, 40_000, years=30)
    percent = result["by_path"]["early_crash"]["percent"]
    fixed = result["by_path"]["early_crash"]["fixed"]
    assert percent["depleted_year"] is None
    assert percent["lowest_annual"] < 40_000
    # Same crash, fixed spending ends no better than guardrails.
    guard = result["by_path"]["early_crash"]["guardrails"]
    assert guard["ending_balance"] >= fixed["ending_balance"]
    assert guard["lowest_annual"] < 40_000  # a cut actually happened


def test_withdrawal_lab_validation():
    with pytest.raises(ValueError):
        labs.withdrawal_strategy_lab(0, 40_000)
    with pytest.raises(ValueError):
        labs.withdrawal_strategy_lab(1_000_000, 40_000, stock_alloc=1.5)


# -- tax-efficient withdrawal ----------------------------------------------

def test_tax_lab_roth_only_pays_no_tax():
    result = labs.tax_withdrawal_lab(
        taxable=0, traditional=0, roth=2_000_000, annual_spending=60_000,
        other_income=0, years=10)
    for order in result["by_order"].values():
        assert order["total_tax"] == 0
        assert order["total_spent"] == pytest.approx(600_000, abs=20)
        assert order["shortfall_year"] is None


def test_tax_lab_order_changes_lifetime_tax():
    result = labs.tax_withdrawal_lab(years=25)
    taxes = {name: r["total_tax"] for name, r in result["by_order"].items()}
    assert result["tax_spread"] > 0
    assert taxes[result["lowest_tax_order"]] == min(taxes.values())
    # Spending is identical (net) across orders while solvent.
    for order in result["by_order"].values():
        assert order["total_spent"] == pytest.approx(25 * 60_000, abs=100)
    assert "2026 federal" in result["assumptions"]
    assert "No state tax" in result["assumptions"]


def test_tax_lab_deferred_tax_not_free():
    # Large traditional balance + modest other income: filling the low
    # brackets beats preserving traditional money into later years while
    # spending Roth first.
    result = labs.tax_withdrawal_lab(
        taxable=100_000, traditional=1_500_000, roth=300_000,
        annual_spending=70_000, other_income=20_000, years=25)
    # Roth-first posts the lowest tax only by deferring traditional tax
    # past the horizon; after the deferred-tax estimate it ends behind.
    assert (result["by_order"]["roth-first"]["deferred_tax_estimate"]
            > result["by_order"]["bracket-managed"]
            ["deferred_tax_estimate"])
    assert (result["by_order"]["bracket-managed"]
            ["ending_after_tax_estimate"]
            > result["by_order"]["roth-first"]
            ["ending_after_tax_estimate"])


def test_tax_lab_validation():
    with pytest.raises(ValueError):
        labs.tax_withdrawal_lab(taxable=0, traditional=0, roth=0)
    with pytest.raises(ValueError):
        labs.tax_withdrawal_lab(taxable_basis_share=1.2)


# -- crash and recovery -----------------------------------------------------

def test_crash_lab_responses():
    result = labs.crash_recovery_lab(years=30)
    hold = result["by_response"]["hold"]
    cut = result["by_response"]["cut-spending"]
    derisk = result["by_response"]["de-risk"]
    assert result["crash_return"] == pytest.approx(0.6 * -0.40 + 0.4 * 0.02)
    assert cut["ending_balance"] > hold["ending_balance"]
    assert cut["total_withdrawn"] < hold["total_withdrawn"]
    # De-risking after the crash locks in lower expected growth.
    assert derisk["ending_balance"] < hold["ending_balance"]
    assert "Past performance" in result["assumptions"]


def test_crash_lab_historical_replays():
    result = labs.crash_recovery_lab(years=30)
    assert set(result["historical"]) == {1973, 2000, 2007}
    for start, replay in result["historical"].items():
        assert replay["years"] == min(30, 2025 - start + 1)
        assert len(replay["balances"]) == replay["years"] + 1
        assert replay["worst_year_return"] < 0
