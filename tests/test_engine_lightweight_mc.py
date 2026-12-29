"""Aggregate Monte Carlo runs skip per-year logs they discard.

Results must be identical to a fully-recorded run: only log
construction is skipped (record_year's mortgage side effect stays).
"""
from retirement_sim import account_simulation as sim


def test_lightweight_run_identical_results():
    ok_full, full = sim.run_detailed_simulation(65, random_seed=42)
    ok_lite, lite = sim.run_detailed_simulation(
        65, random_seed=42, record_history=False)
    assert ok_full == ok_lite
    assert lite.get_total_balance() == full.get_total_balance()
    assert lite.total_taxes_paid == full.total_taxes_paid
    assert lite.home_equity == full.home_equity
    assert lite.yearly_history == []
    assert lite.spending_log == [] and lite.withdrawal_log == []
    assert full.yearly_history and full.spending_log


def test_state_tax_memo_exact():
    model = sim._select_state_tax_brackets("MFJ")
    first = model.calculate_tax(120_000.0)
    assert model.calculate_tax(120_000.0) == first
    model.seniors = 2
    assert model.calculate_tax(120_000.0) != first or first == 0
