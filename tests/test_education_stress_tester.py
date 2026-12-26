"""Portfolio Stress Tester: history, sequence order, allocation, MC.

Expected values are hand calculations or the historical data table
itself, never snapshots of the tool's output.
"""
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_TESTS)
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from education import stress_tester as st_tool  # noqa: E402

from retirement_sim import config as cfg  # noqa: E402
from retirement_sim.historical_returns import HISTORICAL_RETURNS  # noqa: E402


def test_simulate_sequence_hand_calculation():
    # 1000 -100 -> 900 x1.10 = 990; -100 -> 890 x0.50 = 445;
    # -100 -> 345 x1.20 = 414.
    result = st_tool.simulate_sequence(1000, 100, [0.10, -0.50, 0.20])
    assert result["balances"] == pytest.approx([1000, 990, 445, 414])
    assert result["total_withdrawn"] == 300
    assert result["depleted_year"] is None


def test_drawdown_and_recovery_hand_calculation():
    metrics = st_tool.path_metrics([100, 80, 60, 90, 110],
                                   [0, 0, 0, 0])
    assert metrics["max_drawdown"] == pytest.approx(0.40)
    assert metrics["peak_year"] == 0
    assert metrics["trough_year"] == 2
    assert metrics["recovery_year"] == 4
    assert metrics["recovery_years_from_peak"] == 4
    assert metrics["recovery_years_from_trough"] == 2
    assert metrics["lowest_balance"] == 60


def test_no_recovery_within_horizon():
    metrics = st_tool.path_metrics([100, 50, 60], [0, 0])
    assert metrics["recovery_year"] is None
    assert metrics["recovery_years_from_peak"] is None


def test_depletion_pays_partial_and_stops():
    result = st_tool.simulate_sequence(150, 100, [0.0, 0.0, 0.0])
    assert result["withdrawals"] == [100, 50, 0]
    assert result["depleted_year"] == 2
    assert result["ending_balance"] == 0


def test_nominal_withdrawal_falls_in_real_terms():
    result = st_tool.simulate_sequence(
        1_000_000, 50_000, [0.0, 0.0], withdrawal_mode="nominal",
        inflation=0.03)
    assert result["withdrawals"][0] == 50_000
    assert result["withdrawals"][1] == pytest.approx(50_000 / 1.03)


def test_historical_blend_matches_data_table():
    returns = st_tool.blended_historical_returns(
        2000, 3, (0.6, 0.35, 0.05), cash_real_return=0.0)
    for i, year in enumerate((2000, 2001, 2002)):
        stock, bond = HISTORICAL_RETURNS[year]
        assert returns[i] == pytest.approx(0.6 * stock + 0.35 * bond)


def test_historical_replay_refuses_past_the_data():
    with pytest.raises(ValueError):
        st_tool.historical_replay(2020, years=30)
    with pytest.raises(ValueError):
        st_tool.blended_historical_returns(1900, 5, (0.6, 0.4, 0.0))


def test_allocation_validation():
    with pytest.raises(ValueError):
        st_tool.validate_allocation((0.6, 0.6, 0.0))   # sums to 1.2
    with pytest.raises(ValueError):
        st_tool.validate_allocation((1.1, -0.1, 0.0))
    assert st_tool.validate_allocation((0.6, 0.35, 0.05)) == \
        (0.6, 0.35, 0.05)


def test_same_returns_different_order():
    returns = [-0.30, -0.10, 0.05, 0.10, 0.12, 0.12, 0.10, 0.08]
    result = st_tool.sequence_order_comparison(
        returns, starting_balance=1_000_000, annual_withdrawal=50_000)
    # Identical set: same average and compound growth either way.
    assert sorted(result["forward"]["returns"]) == \
        sorted(result["reverse"]["returns"])
    assert result["average_return"] == pytest.approx(
        sum(returns) / len(returns))
    # Without withdrawals both orders end identically (hand product).
    growth = 1.0
    for r in returns:
        growth *= 1 + r
    assert result["ending_without_withdrawals"] == pytest.approx(
        1_000_000 * growth)
    # With withdrawals, the early crash (forward) ends worse.
    assert result["forward"]["ending_balance"] < \
        result["reverse"]["ending_balance"]
    assert result["ending_difference"] > 0
    assert result["forward"]["total_withdrawn"] == \
        result["reverse"]["total_withdrawn"] == 400_000


def test_allocation_comparison_identical_conditions():
    result = st_tool.allocation_comparison(
        1973, years=20, starting_balance=1_000_000,
        annual_withdrawal=40_000)
    assert set(result) == set(st_tool.COMPARISON_MIXES)
    for replay in result.values():
        assert replay["start_year"] == 1973
        assert replay["years"] == 20
        assert replay["balances"][0] == 1_000_000
    # Growth mix swings harder than conservative through 1973-92.
    assert result["Growth 85/15/0"]["max_drawdown"] > \
        result["Conservative 30/60/10"]["max_drawdown"]


def test_monte_carlo_reproducible_and_labelled():
    kwargs = dict(years=30, n_simulations=200, seed=12345)
    first = st_tool.monte_carlo_stress(**kwargs)
    second = st_tool.monte_carlo_stress(**kwargs)
    assert first["success_rate"] == second["success_rate"]
    assert first["ending_percentiles"] == second["ending_percentiles"]
    assert first["n_simulations"] == 200
    assert 0.0 <= first["success_rate"] <= 1.0
    lo, hi = first["success_rate_ci95"]
    assert lo <= first["success_rate"] <= hi
    pcts = first["ending_percentiles"]
    assert pcts[10] <= pcts[50] <= pcts[90]
    paths = first["percentile_paths"]
    assert len(paths[50]) == 31
    assert paths[10][-1] <= paths[50][-1] <= paths[90][-1]
    params = cfg.get_return_parameters(cfg.ACTIVE_RETURN_SCENARIO)
    assert first["parameters"]["stock_return"] == params["stock_return"]
    assert "200 simulations" in first["assumptions"]
    assert "not a guarantee" in first["assumptions"]


def test_monte_carlo_all_cash_is_deterministic():
    result = st_tool.monte_carlo_stress(
        starting_balance=1_000_000, annual_withdrawal=40_000, years=10,
        allocation=(0.0, 0.0, 1.0), n_simulations=50)
    # 0% real cash: 1,000,000 - 10 x 40,000, every path.
    assert result["success_rate"] == 1.0
    assert result["ending_percentiles"][50] == pytest.approx(600_000)


def test_monte_carlo_validation():
    with pytest.raises(ValueError):
        st_tool.monte_carlo_stress(n_simulations=5)
    with pytest.raises(ValueError):
        st_tool.monte_carlo_stress(scenario="typo")


def test_stress_test_end_to_end_caps_history():
    result = st_tool.stress_test(years=30, historical_start=2000,
                                 n_simulations=100)
    # 2000-2025 is 26 years of data; Monte Carlo still runs 30.
    assert result["historical_years"] == 26
    assert result["chosen_period"]["end_year"] == 2025
    assert result["monte_carlo"]["years"] == 30
    assert set(result["historical"]) == set(st_tool.HISTORICAL_STARTS)
    assert "Your mix" in result["allocations"]
    seq = result["sequence"]
    assert seq["returns"] == result["chosen_period"]["returns"]
    assert "today's (real) dollars" in result["assumptions"].lower()
    assert result["interpretation"]


def test_higher_withdrawal_never_helps_monte_carlo():
    low = st_tool.monte_carlo_stress(annual_withdrawal=30_000,
                                     n_simulations=200, seed=7)
    high = st_tool.monte_carlo_stress(annual_withdrawal=80_000,
                                      n_simulations=200, seed=7)
    # Same seed/draws: more spending cannot fund more scenarios.
    assert high["success_rate"] <= low["success_rate"]
    assert high["ending_percentiles"][50] < \
        low["ending_percentiles"][50]
