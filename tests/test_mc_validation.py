"""Monte Carlo input validation, seed handling, CRN helpers, and denominators.

Regression tests for the verified audit defects: out-of-range seeds crashing
paths (and shrinking success denominators), correlation outside [-1, 1]
drawing NaN bond returns, unknown scenario/sequence names silently running
the wrong mode, n_simulations=0, allocations that do not sum to 1, Wald
confidence intervals leaving [0, 1], and the library comparison helpers
running without common random numbers.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from retirement_sim import account_simulation as sim  # noqa: E402
from retirement_sim import config as cfg  # noqa: E402
from retirement_sim import mc_jobs, mc_parallel  # noqa: E402


# --------------------------------------------------------------------- seeds

@pytest.mark.parametrize("bad", [-1, 2 ** 32, 1.5, "7", True])
def test_invalid_seed_raises_before_any_path(bad):
    with pytest.raises(ValueError):
        sim._validate_seed(bad)
    with pytest.raises(ValueError):
        sim.run_monte_carlo_detailed(55, n_simulations=1, random_seed=bad)
    with pytest.raises(ValueError):
        mc_parallel.sim_task((55, 1, 0, bad))
    with pytest.raises(ValueError):
        mc_jobs.scan_age(55, 1, bad, 0.8)


def test_path_seed_wraps_instead_of_overflowing():
    assert sim.path_seed(1000, 5) == 1005                    # unchanged in range
    assert sim.path_seed(sim.SEED_MAX - 1, 5) == 3           # wraps, no crash
    assert sim.path_seed(None, 5) is None
    with pytest.raises(ValueError):
        sim.path_seed(1000, -1)


def test_split_batch_at_seed_boundary_matches_unsplit():
    base = sim.SEED_MAX - 1
    whole = mc_parallel.sim_task((60, 4, 0, base))
    head = mc_parallel.sim_task((60, 2, 0, base))
    tail = mc_parallel.sim_task((60, 2, 0, sim.path_seed(base, 2)))
    assert whole["errors"] == 0 and whole["n"] == whole["requested_n"] == 4
    assert whole["finals"] == head["finals"] + tail["finals"]
    assert whole["successes"] == head["successes"] + tail["successes"]


def test_parallel_pool_matches_serial():
    chunks = [(60, 3, 0, 1000), (60, 3, 0, 1003)]
    serial = [mc_parallel.sim_task(c) for c in chunks]
    with ProcessPoolExecutor(max_workers=2) as pool:
        parallel = list(pool.map(mc_parallel.sim_task, chunks))
    assert [r["finals"] for r in parallel] == [r["finals"] for r in serial]
    assert [r["successes"] for r in parallel] == [r["successes"] for r in serial]


# ------------------------------------------------------- return assumptions

@pytest.mark.parametrize("key,value", [
    ("STOCK_BOND_CORRELATION", 1.2),
    ("STOCK_BOND_CORRELATION", -1.2),
    ("STOCK_BOND_CORRELATION", float("nan")),
    ("STOCK_VOLATILITY", -0.1),
    ("BOND_VOLATILITY", float("inf")),
    ("EXPECTED_STOCK_RETURN", float("nan")),
])
def test_invalid_return_assumptions_raise_without_drawing(monkeypatch, key, value):
    monkeypatch.setattr(cfg, key, value)
    np.random.seed(9)
    with pytest.raises(ValueError):
        sim.generate_correlated_returns()
    # A rejected call consumes no random numbers.
    assert np.random.standard_normal() == pytest.approx(
        np.random.RandomState(9).standard_normal())
    with pytest.raises(ValueError):
        mc_parallel.sim_task((55, 1, 0, 1000))


@pytest.mark.parametrize("stock,bond", [(1.0, 0.2), (0.8, 0.1), (-0.1, 1.1),
                                        (1.2, -0.2), (float("nan"), 0.2)])
def test_allocations_must_sum_to_one(stock, bond):
    with pytest.raises(ValueError):
        sim.calculate_blended_return(stock, bond)


def test_extreme_correlation_and_zero_volatility_are_deterministic(monkeypatch):
    monkeypatch.setattr(cfg, "STOCK_VOLATILITY", 0.0)
    monkeypatch.setattr(cfg, "BOND_VOLATILITY", 0.0)
    for rho in (-1.0, 0.0, 1.0):
        monkeypatch.setattr(cfg, "STOCK_BOND_CORRELATION", rho)
        np.random.seed(3)
        stock, bond = sim.generate_correlated_returns()
        assert stock == pytest.approx(cfg.EXPECTED_STOCK_RETURN - cfg.INVESTMENT_FEE_RATE)
        assert bond == pytest.approx(cfg.EXPECTED_BOND_RETURN - cfg.INVESTMENT_FEE_RATE)


def test_config_defaults_match_active_scenario():
    params = cfg.get_return_parameters()          # ACTIVE_RETURN_SCENARIO
    assert cfg.ACTIVE_RETURN_SCENARIO == "historical"
    assert cfg.EXPECTED_STOCK_RETURN == params["stock_return"]
    assert cfg.EXPECTED_BOND_RETURN == params["bond_return"]
    assert cfg.STOCK_VOLATILITY == params["stock_volatility"]
    assert cfg.BOND_VOLATILITY == params["bond_volatility"]


# ---------------------------------------------- unknown names / zero counts

def test_unknown_scenario_raises_before_simulating(monkeypatch):
    calls = []
    monkeypatch.setattr(sim, "create_initial_portfolio",
                        lambda: calls.append(1))
    with pytest.raises(ValueError, match="unknown return scenario"):
        sim.run_monte_carlo_with_scenario(55, "typo", 2, random_seed=1)
    assert calls == []
    with pytest.raises(ValueError):
        cfg.get_return_parameters("typo")
    with pytest.raises(ValueError):
        sim.generate_correlated_returns_for_scenario("typo")


def test_unknown_historical_sequence_raises_and_leaves_rng_untouched():
    np.random.seed(11)
    with pytest.raises(ValueError, match="unknown historical_sequence"):
        sim.run_detailed_simulation(55, historical_sequence="typo", random_seed=1)
    assert np.random.standard_normal() == pytest.approx(
        np.random.RandomState(11).standard_normal())
    with pytest.raises(ValueError):
        cfg.get_historical_returns_for_sequence("typo")


@pytest.mark.parametrize("n", [0, -3, 2.5, True])
def test_nonpositive_simulation_counts_raise(n):
    with pytest.raises(ValueError):
        sim.run_monte_carlo_detailed(55, n_simulations=n, random_seed=1)
    with pytest.raises(ValueError):
        sim.run_monte_carlo_networth(1_000_000, n_simulations=n, random_seed=1)
    with pytest.raises(ValueError):
        sim.run_monte_carlo_with_scenario(55, "historical", n, random_seed=1)
    with pytest.raises(ValueError):
        sim.compare_return_scenarios([55], n_simulations=n)
    with pytest.raises(ValueError):
        sim.run_sequence_of_returns_analysis(55, n_simulations=n)


# ---------------------------------------------------------------- statistics

def test_wilson_ci_stays_inside_unit_interval():
    lo, hi = sim._wilson_ci95(0, 100)
    assert lo == 0.0 and 0.0 < hi < 0.05
    lo, hi = sim._wilson_ci95(100, 100)
    assert hi == pytest.approx(1.0) and 0.95 < lo < 1.0
    stats = sim._success_stats(80, 100)
    assert stats["successes"] == 80 and stats["n_simulations"] == 100
    assert stats["success_rate"] == pytest.approx(0.8)
    assert stats["success_rate_ci95"][0] < 0.8 < stats["success_rate_ci95"][1]


def test_batch_reports_denominator_and_home_equity_reliance():
    r = mc_parallel.sim_task((60, 4, 0, 1000))
    assert r["requested_n"] == 4
    assert r["n"] + r["errors"] == r["requested_n"]
    assert 0 <= r["paths_using_home_equity"] <= r["n"]
    assert r["median_home_equity_used"] >= 0.0
    scan = mc_jobs.scan_age(60, 4, 1000, 0.8, min_n=4)
    assert scan["requested_n"] == 4
    assert scan["n"] + scan["errors"] <= scan["requested_n"]


def test_detailed_result_reports_counts_and_home_equity():
    r = sim.run_monte_carlo_detailed(60, n_simulations=3, random_seed=5)
    assert r["n_simulations"] == 3 and 0 <= r["successes"] <= 3
    assert r["success_rate"] == pytest.approx(r["successes"] / 3)
    assert 0 <= r["paths_using_home_equity"] <= 3
    assert r["median_home_equity_used"] >= 0.0


# ------------------------------------------------------- common random numbers

def test_compare_return_scenarios_replays_one_seed(monkeypatch):
    seen = []

    def fake(age, scenario, n, random_seed=None):
        seen.append((age, scenario, random_seed))
        return {"success_rate": 0.5}

    monkeypatch.setattr(sim, "run_monte_carlo_with_scenario", fake)
    sim.compare_return_scenarios([50, 55], n_simulations=10, random_seed=4242)
    assert seen and all(seed == 4242 for _age, _scen, seed in seen)
    assert {scen for _age, scen, _seed in seen} == set(cfg.RETURN_SCENARIOS)


def test_sequence_analysis_replays_one_seed(monkeypatch):
    seen = []

    class _PF:
        def get_total_balance(self):
            return 123.0

    def fake_detailed(
        age,
        verbose=False, 
        historical_sequence=None, 
        random_seed=None,
        record_history=False,
    ):
        assert record_history is False
        seen.append((historical_sequence, random_seed))
        return True, _PF()

    monkeypatch.setattr(sim, "run_detailed_simulation", fake_detailed)
    monkeypatch.setattr(sim, "run_monte_carlo_detailed",
                        lambda age, n, random_seed=None: seen.append(("baseline", random_seed))
                        or {"success_rate": 0.5, "median_final": 1.0, "percentile_10": 0.0})
    results = sim.run_sequence_of_returns_analysis(55, n_simulations=3, random_seed=77)
    assert ("baseline", 77) in seen
    for seq in cfg.SEQUENCE_TESTS:
        assert [seed for name, seed in seen if name == seq] == [77, 78, 79]
        assert results[seq]["n_simulations"] == 3
        assert results[seq]["successes"] == 3


# ------------------------------------------------------------------ inflation

def test_inflation_general_factor_stays_pinned_in_real_frame():
    factors = {"general": 1.0, "healthcare": 1.0, "childcare": 1.0}
    np.random.seed(5)
    for _ in range(30):
        sim.update_inflation_factors(factors)
    assert factors["general"] == 1.0
    # Healthcare/childcare grow at their real-excess premiums (1.75% / 1.25%).
    assert factors["healthcare"] > 1.3
    assert 1.1 < factors["childcare"] < factors["healthcare"]


def test_inflation_validation_precedes_mutation(monkeypatch):
    monkeypatch.setattr(cfg, "INFLATION_VOLATILITY", -0.01)
    factors = {"general": 1.0, "healthcare": 1.0, "childcare": 1.0}
    with pytest.raises(ValueError):
        sim.update_inflation_factors(factors)
    assert factors == {"general": 1.0, "healthcare": 1.0, "childcare": 1.0}
