"""Portfolio Stress Tester — flagship Learn tool (topics 7-9).

Investing during retirement, sequence-of-returns risk, and inflation /
volatility / purchasing power, taught through analysis:

* historical replays (real stock/bond returns, 1926-2025) at a chosen
  stock/bond/cash allocation, rebalanced yearly;
* the same set of annual returns in forward vs reverse order, identical
  starting balance and withdrawals — the sequence-risk demonstration;
* allocation comparison over identical market conditions;
* Monte Carlo with the engine's return parameters and correlated
  stock/bond draws, reporting the simulation count, assumptions, a
  confidence interval, and percentile paths. A success rate is the
  share of modeled scenarios that funded every withdrawal; it is not
  a probability guarantee about the future.

All dollars are today's (real) dollars and withdrawals are level in
real terms unless ``withdrawal_mode="nominal"`` is chosen, in which
case the fixed nominal withdrawal is deflated by the stated inflation
rate. Before tax; no Social Security, pension, RMD, or fee modelling
beyond the engine fee in the Monte Carlo parameters. Cash has no
engine return series, so its real return is an explicit, adjustable
illustrative assumption (default 0%: keeps pace with inflation).
Nothing here reads or writes the user's plan; the renderer only seeds
its inputs from values the caller passes in.
"""
from __future__ import annotations

import math

from education.md import esc
from retirement_sim import config as cfg
from retirement_sim.account_simulation import _draw_blended_return, _wilson_ci95
from retirement_sim.historical_returns import HISTORICAL_RETURNS

TOOL_ID = "portfolio-stress-tester"
TOPICS = (7, 8, 9)
HISTORICAL_STARTS = (1929, 1966, 1973, 2000, 2007)
# label -> (stocks, bonds, cash); compared under identical conditions.
COMPARISON_MIXES = {
    "Conservative 30/60/10": (0.30, 0.60, 0.10),
    "Balanced 60/35/5": (0.60, 0.35, 0.05),
    "Growth 85/15/0": (0.85, 0.15, 0.0),
}
DEFAULT_SEED = 20261226


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------

def _positive(name, value):
    value = float(value)
    if value <= 0:
        raise ValueError(f"{name} must be more than zero, got {value}")
    return value


def _non_negative(name, value):
    value = float(value)
    if value < 0:
        raise ValueError(f"{name} must be zero or more, got {value}")
    return value


def _years(value, maximum=60):
    value = int(value)
    if not 1 <= value <= maximum:
        raise ValueError(f"years must be 1..{maximum}, got {value}")
    return value


def validate_allocation(allocation):
    """(stocks, bonds, cash) shares, each 0..1, summing to 1."""
    try:
        stocks, bonds, cash = (float(a) for a in allocation)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "allocation must be (stocks, bonds, cash)") from exc
    for name, share in (("stocks", stocks), ("bonds", bonds),
                        ("cash", cash)):
        if not 0.0 <= share <= 1.0:
            raise ValueError(f"{name} share must be 0..1, got {share}")
    if abs(stocks + bonds + cash - 1.0) > 1e-6:
        raise ValueError(
            f"allocation shares must sum to 1, got "
            f"{stocks + bonds + cash:.4f}")
    return stocks, bonds, cash


# --------------------------------------------------------------------------
# One path: withdrawals, then growth (same timing as exercises.py)
# --------------------------------------------------------------------------

def path_metrics(balances, withdrawals, depleted_year=None):
    """Drawdown / recovery / longevity metrics for one balance path.

    ``balances[0]`` is the starting balance; ``balances[t]`` is the
    balance after year ``t``. Maximum drawdown is the largest
    peak-to-trough fall in the balance itself, so withdrawals deepen
    it — it is not a pure market drawdown. Recovery is the first year
    the balance regains the pre-drawdown peak (``None`` if it never
    does within the horizon).
    """
    peak, peak_year = balances[0], 0
    worst = {"max_drawdown": 0.0, "peak_year": 0, "trough_year": 0,
             "peak_balance": balances[0], "trough_balance": balances[0]}
    for year, balance in enumerate(balances):
        if balance > peak:
            peak, peak_year = balance, year
        drawdown = 1.0 - balance / peak if peak > 0 else 0.0
        if drawdown > worst["max_drawdown"]:
            worst = {"max_drawdown": drawdown, "peak_year": peak_year,
                     "trough_year": year, "peak_balance": peak,
                     "trough_balance": balance}
    recovery_year = None
    if worst["max_drawdown"] > 0:
        for year in range(worst["trough_year"] + 1, len(balances)):
            if balances[year] >= worst["peak_balance"]:
                recovery_year = year
                break
    lowest_year = min(range(len(balances)), key=lambda y: balances[y])
    return {
        "ending_balance": balances[-1],
        "total_withdrawn": sum(withdrawals),
        "lowest_balance": balances[lowest_year],
        "lowest_year": lowest_year,
        "depleted_year": depleted_year,
        **worst,
        "recovery_year": recovery_year,
        "recovery_years_from_peak": (
            None if recovery_year is None
            else recovery_year - worst["peak_year"]),
        "recovery_years_from_trough": (
            None if recovery_year is None
            else recovery_year - worst["trough_year"]),
    }


def simulate_sequence(starting_balance, annual_withdrawal, returns,
                      withdrawal_mode="real", inflation=0.03):
    """Fixed withdrawals over an explicit real-return sequence.

    Withdrawal at the start of each year, remainder grows. ``real``
    keeps the withdrawal level in today's dollars (inflation-adjusted
    spending); ``nominal`` fixes the nominal amount, so its real value
    falls by ``inflation`` each year. A balance that cannot cover a
    full withdrawal pays what remains and is depleted that year.
    """
    balance = _positive("starting_balance", starting_balance)
    withdrawal = _non_negative("annual_withdrawal", annual_withdrawal)
    if withdrawal_mode not in ("real", "nominal"):
        raise ValueError(
            f"withdrawal_mode must be 'real' or 'nominal', "
            f"got {withdrawal_mode!r}")
    inflation = float(inflation)
    if inflation <= -1:
        raise ValueError(f"inflation must exceed -100%, got {inflation}")
    returns = [float(r) for r in returns]
    if not returns:
        raise ValueError("returns needs at least one year")
    if any(r <= -1 for r in returns):
        raise ValueError("each return must exceed -100%")
    balances, withdrawals = [balance], []
    depleted_year = None
    for year, ret in enumerate(returns, start=1):
        due = withdrawal if withdrawal_mode == "real" else \
            withdrawal / (1 + inflation) ** (year - 1)
        take = min(due, balance)
        if take < due and depleted_year is None:
            depleted_year = year
        withdrawals.append(take)
        balance = max(0.0, (balance - take) * (1 + ret))
        balances.append(balance)
    return {"balances": balances, "withdrawals": withdrawals,
            "returns": returns,
            **path_metrics(balances, withdrawals, depleted_year)}


# --------------------------------------------------------------------------
# Historical replays and allocation comparison
# --------------------------------------------------------------------------

def blended_historical_returns(start_year, years, allocation,
                               cash_real_return=0.0):
    """Yearly rebalanced real returns for one allocation from history.

    Raises rather than wrapping or inventing returns past the data
    (1926-2025); callers cap ``years`` and say so.
    """
    stocks, bonds, cash = validate_allocation(allocation)
    years = _years(years, maximum=len(HISTORICAL_RETURNS))
    start_year = int(start_year)
    missing = [y for y in range(start_year, start_year + years)
               if y not in HISTORICAL_RETURNS]
    if missing:
        raise ValueError(
            f"no historical data for {missing}; available "
            f"{min(HISTORICAL_RETURNS)}-{max(HISTORICAL_RETURNS)}")
    return [stocks * HISTORICAL_RETURNS[y][0]
            + bonds * HISTORICAL_RETURNS[y][1]
            + cash * float(cash_real_return)
            for y in range(start_year, start_year + years)]


def historical_replay(start_year, years=30, allocation=(0.6, 0.35, 0.05),
                      starting_balance=1_000_000.0,
                      annual_withdrawal=50_000.0, cash_real_return=0.0,
                      withdrawal_mode="real", inflation=0.03):
    returns = blended_historical_returns(
        start_year, years, allocation, cash_real_return)
    result = simulate_sequence(starting_balance, annual_withdrawal,
                               returns, withdrawal_mode, inflation)
    return {"start_year": int(start_year),
            "end_year": int(start_year) + len(returns) - 1,
            "years": len(returns),
            "allocation": validate_allocation(allocation),
            "worst_year_return": min(returns),
            "best_year_return": max(returns),
            "average_return": sum(returns) / len(returns),
            **result}


def allocation_comparison(start_year, years=30, mixes=None,
                          starting_balance=1_000_000.0,
                          annual_withdrawal=50_000.0,
                          cash_real_return=0.0, withdrawal_mode="real",
                          inflation=0.03):
    """Several mixes through the identical historical period."""
    mixes = dict(COMPARISON_MIXES if mixes is None else mixes)
    if not mixes:
        raise ValueError("mixes must not be empty")
    return {label: historical_replay(
                start_year, years, alloc, starting_balance,
                annual_withdrawal, cash_real_return, withdrawal_mode,
                inflation)
            for label, alloc in mixes.items()}


# --------------------------------------------------------------------------
# Same returns, different order
# --------------------------------------------------------------------------

def sequence_order_comparison(returns, starting_balance=1_000_000.0,
                              annual_withdrawal=50_000.0,
                              withdrawal_mode="real", inflation=0.03):
    """Forward vs reverse order of the identical return set.

    Identical starting balance, withdrawals, and returns — only the
    order differs. Without withdrawals both orders end identically
    (multiplication commutes); withdrawals break that symmetry, which
    is the whole lesson.
    """
    returns = [float(r) for r in returns]
    if len(returns) < 2:
        raise ValueError("returns needs at least two years")
    forward = simulate_sequence(starting_balance, annual_withdrawal,
                                returns, withdrawal_mode, inflation)
    reverse = simulate_sequence(starting_balance, annual_withdrawal,
                                list(reversed(returns)),
                                withdrawal_mode, inflation)
    no_withdrawal = simulate_sequence(starting_balance, 0.0, returns)
    growth = math.prod(1 + r for r in returns)
    return {
        "returns": returns,
        "years": len(returns),
        "average_return": sum(returns) / len(returns),
        "compound_growth_factor": growth,
        "forward": forward,
        "reverse": reverse,
        "ending_difference": (reverse["ending_balance"]
                              - forward["ending_balance"]),
        "ending_without_withdrawals": no_withdrawal["ending_balance"],
        "assumptions": (
            "Both orders use exactly the same annual returns, starting "
            "balance, and withdrawals; only the order changes. Without "
            "withdrawals both end at the same balance. Today's dollars, "
            "before tax."),
    }


# --------------------------------------------------------------------------
# Monte Carlo (engine parameters and correlated draws)
# --------------------------------------------------------------------------

def _percentile(sorted_values, pct):
    if not sorted_values:
        return 0.0
    rank = pct / 100.0 * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return sorted_values[int(rank)]
    return (sorted_values[low] * (high - rank)
            + sorted_values[high] * (rank - low))


def monte_carlo_stress(starting_balance=1_000_000.0,
                       annual_withdrawal=50_000.0, years=30,
                       allocation=(0.6, 0.35, 0.05), scenario=None,
                       n_simulations=1000, seed=DEFAULT_SEED,
                       cash_real_return=0.0, withdrawal_mode="real",
                       inflation=0.03):
    """Monte Carlo over the engine's correlated stock/bond draws.

    Each year draws one blended stock/bond return with the engine's
    moment-matched clamp (``_draw_blended_return``) at the scenario's
    arithmetic means, volatilities, and correlation, less the engine
    fee; the cash share earns the stated fixed real return. Seeded,
    so the same inputs reproduce the same result; the global RNG
    state is restored afterwards. Success = every withdrawal funded
    in full for the whole horizon.
    """
    import numpy as np

    balance = _positive("starting_balance", starting_balance)
    withdrawal = _non_negative("annual_withdrawal", annual_withdrawal)
    years = _years(years)
    stocks, bonds, cash = validate_allocation(allocation)
    n = int(n_simulations)
    if not 10 <= n <= 20000:
        raise ValueError(f"n_simulations must be 10..20000, got {n}")
    params = cfg.get_return_parameters(scenario)  # raises on unknown
    rho = params.get("stock_bond_correlation", cfg.STOCK_BOND_CORRELATION)
    invested = stocks + bonds
    state = np.random.get_state()
    try:
        np.random.seed(int(seed) % (2 ** 32))
        paths = []
        for _ in range(n):
            returns = []
            for _year in range(years):
                if invested > 0:
                    drawn = _draw_blended_return(
                        stocks / invested, bonds / invested,
                        params["stock_return"] - cfg.INVESTMENT_FEE_RATE,
                        params["bond_return"] - cfg.INVESTMENT_FEE_RATE,
                        params["stock_volatility"],
                        params["bond_volatility"], rho)
                else:
                    drawn = 0.0
                returns.append(invested * drawn
                               + cash * float(cash_real_return))
            paths.append(simulate_sequence(
                balance, withdrawal, returns, withdrawal_mode, inflation))
    finally:
        np.random.set_state(state)
    successes = sum(1 for p in paths if p["depleted_year"] is None)
    endings = sorted(p["ending_balance"] for p in paths)
    percentile_paths = {
        pct: [_percentile(sorted(p["balances"][t] for p in paths), pct)
              for t in range(years + 1)]
        for pct in (10, 50, 90)}
    drawdowns = sorted(p["max_drawdown"] for p in paths)
    scenario_name = scenario or cfg.ACTIVE_RETURN_SCENARIO
    return {
        "n_simulations": n,
        "seed": int(seed),
        "scenario": scenario_name,
        "years": years,
        "allocation": (stocks, bonds, cash),
        "parameters": {
            "stock_return": params["stock_return"],
            "bond_return": params["bond_return"],
            "stock_volatility": params["stock_volatility"],
            "bond_volatility": params["bond_volatility"],
            "stock_bond_correlation": rho,
            "fee": cfg.INVESTMENT_FEE_RATE,
            "cash_real_return": float(cash_real_return),
        },
        "successes": successes,
        "success_rate": successes / n,
        "success_rate_ci95": _wilson_ci95(successes, n),
        "ending_percentiles": {pct: _percentile(endings, pct)
                               for pct in (10, 25, 50, 75, 90)},
        "percentile_paths": percentile_paths,
        "median_max_drawdown": _percentile(drawdowns, 50),
        "depleted_share": 1.0 - successes / n,
        "assumptions": (
            f"{n:,} simulations, {years} years, today's dollars, before "
            f"tax. Annual real stock/bond returns are drawn from the "
            f"engine's '{scenario_name}' scenario (stocks "
            f"{params['stock_return']:.1%} average, "
            f"{params['stock_volatility']:.0%} volatility; bonds "
            f"{params['bond_return']:.1%}, "
            f"{params['bond_volatility']:.0%}; correlation {rho:.2f}; "
            f"fee {cfg.INVESTMENT_FEE_RATE:.2%}), rebalanced yearly; "
            f"cash earns {float(cash_real_return):.1%} real. Success "
            "means every withdrawal was funded in full. The success "
            "rate is the share of these modeled scenarios that worked "
            "— not a guarantee, and not a probability about your "
            "actual future. Taxes, Social Security, pensions, and "
            "spending changes are not modeled here; the planner "
            "models those."),
    }


# --------------------------------------------------------------------------
# The whole tool in one call
# --------------------------------------------------------------------------

def stress_test(starting_balance=1_000_000.0, annual_withdrawal=50_000.0,
                years=30, allocation=(0.6, 0.35, 0.05),
                historical_start=2000, scenario=None, n_simulations=1000,
                seed=DEFAULT_SEED, cash_real_return=0.0,
                withdrawal_mode="real", inflation=0.03):
    """Historical + sequence + allocation + Monte Carlo, one input set.

    Historical sections cap at the end of the data (2025) and report
    the years actually replayed; Monte Carlo always runs the full
    horizon.
    """
    years = _years(years)
    allocation = validate_allocation(allocation)
    available = max(HISTORICAL_RETURNS) - int(historical_start) + 1
    if available < 1:
        raise ValueError(
            f"historical_start {historical_start} is past the data "
            f"({min(HISTORICAL_RETURNS)}-{max(HISTORICAL_RETURNS)})")
    hist_years = min(years, available)
    common = dict(starting_balance=starting_balance,
                  annual_withdrawal=annual_withdrawal,
                  cash_real_return=cash_real_return,
                  withdrawal_mode=withdrawal_mode, inflation=inflation)
    historical = {start: historical_replay(
                      start, min(years, max(HISTORICAL_RETURNS) - start + 1),
                      allocation, **common)
                  for start in HISTORICAL_STARTS}
    chosen = historical_replay(historical_start, hist_years, allocation,
                               **common)
    mixes = {"Your mix": allocation, **COMPARISON_MIXES}
    return {
        "starting_balance": _positive("starting_balance",
                                      starting_balance),
        "annual_withdrawal": _non_negative("annual_withdrawal",
                                           annual_withdrawal),
        "years": years,
        "allocation": allocation,
        "historical_start": int(historical_start),
        "historical_years": hist_years,
        "historical": historical,
        "chosen_period": chosen,
        "sequence": sequence_order_comparison(
            chosen["returns"], starting_balance, annual_withdrawal,
            withdrawal_mode, inflation),
        "allocations": allocation_comparison(
            historical_start, hist_years, mixes, **common),
        "monte_carlo": monte_carlo_stress(
            years=years, allocation=allocation, scenario=scenario,
            n_simulations=n_simulations, seed=seed, **common),
        "assumptions": (
            "Today's (real) dollars, before tax, rebalanced yearly. "
            "Historical returns are actual real S&P 500 / 10-year "
            f"Treasury returns ({min(HISTORICAL_RETURNS)}-"
            f"{max(HISTORICAL_RETURNS)}); cash is assumed to earn "
            f"{float(cash_real_return):.1%} real. Withdrawals are "
            + ("level in today's dollars (inflation-adjusted)."
               if withdrawal_mode == "real" else
               f"fixed nominal, so their real value falls at "
               f"{float(inflation):.1%} inflation.")
            + " Past performance does not guarantee future results."),
        "interpretation": (
            "Compare the lowest balance and drawdown, not just the "
            "ending balance: a plan that nearly empties mid-way leaves "
            "no room for a second surprise. The sequence comparison "
            "shows why early returns matter more once withdrawals "
            "begin, and the Monte Carlo spread shows how much of the "
            "outcome is luck of timing rather than the average return."),
    }


# --------------------------------------------------------------------------
# Streamlit renderer (lazy import; pure functions above stay testable)
# --------------------------------------------------------------------------

def _money(value):
    return f"${value:,.0f}"


def _clamp(value, lo, hi, fallback):
    try:
        return min(hi, max(lo, float(value)))
    except (TypeError, ValueError):
        return float(fallback)


def _seeded(st, name, default):
    key = f"stress-{name}"
    try:
        from education.profile_context import sync_seeded_widget
        return key, sync_seeded_widget(st.session_state, key, default)
    except Exception:
        return key, default


def _number(st, name, label, default, lo, hi, step):
    key, _value = _seeded(st, name, _clamp(default, lo, hi, default))
    # sync_seeded_widget already set session_state[key]; passing
    # value= too makes Streamlit show a warning box in the tool.
    return st.number_input(label, float(lo), float(hi),
                           step=float(step), key=key)


def _metrics_row(st, result):
    cols = st.columns(4)
    cols[0].metric("Ending balance", _money(result["ending_balance"]))
    cols[1].metric("Lowest balance", _money(result["lowest_balance"]),
                   f"year {result['lowest_year']}")
    cols[2].metric("Maximum drawdown",
                   f"{result['max_drawdown']:.0%}",
                   f"years {result['peak_year']}–{result['trough_year']}")
    cols[3].metric("Recovery",
                   ("not within horizon"
                    if result["recovery_year"] is None
                    else f"year {result['recovery_year']}"),
                   ("" if result["recovery_years_from_peak"] is None
                    else f"{result['recovery_years_from_peak']} yrs "
                         "from peak"))


def _path_table(rows):
    return [{
        "Scenario": label,
        "Ending": _money(r["ending_balance"]),
        "Total withdrawn": _money(r["total_withdrawn"]),
        "Lowest": _money(r["lowest_balance"]),
        "Max drawdown": f"{r['max_drawdown']:.0%}",
        "Recovery": ("—" if r["recovery_year"] is None
                     else f"year {r['recovery_year']}"),
        "Runs out": ("no" if r["depleted_year"] is None
                     else f"year {r['depleted_year']}"),
    } for label, r in rows]


def render_stress_tester(defaults=None):
    """Render the tool. ``defaults`` seeds inputs from entered values;
    rendering never writes planner/profile state."""
    import streamlit as st

    defaults = dict(defaults or {})
    facts = defaults.get("_facts") or {}
    st.subheader("Portfolio Stress Tester")
    st.write(esc(
        "How exposed is the plan to unfavorable markets? Replay real "
        "history, reverse the order of the same returns, compare "
        "allocations, and see the Monte Carlo spread — identical "
        "starting conditions throughout."))
    st.caption("Hypothetical analysis in today's dollars, before tax — "
               "changing these numbers does not change your plan.")

    cols = st.columns(3)
    with cols[0]:
        balance = _number(st, "balance", "Starting portfolio",
                          defaults.get("starting_balance", 1_000_000),
                          1_000, 50_000_000, 10_000)
        withdrawal = _number(st, "withdrawal", "Annual withdrawal",
                             defaults.get("annual_withdrawal", 50_000),
                             0, 1_000_000, 1_000)
        years = int(_number(st, "years", "Years", 30, 5, 50, 1))
    with cols[1]:
        stock_pct = _number(
            st, "stocks", "Stocks (%)",
            (facts.get("stock_allocation") or 0.6) * 100, 0, 100, 5)
        cash_pct = _number(st, "cash", "Cash (%)", 5, 0, 100, 5)
        start = int(_number(st, "start", "Historical start year", 2000,
                            min(HISTORICAL_RETURNS),
                            max(HISTORICAL_RETURNS) - 4, 1))
    with cols[2]:
        scenario = st.selectbox(
            "Monte Carlo return scenario",
            list(cfg.RETURN_SCENARIOS),
            index=list(cfg.RETURN_SCENARIOS).index(
                cfg.ACTIVE_RETURN_SCENARIO),
            key="stress-scenario")
        n_sims = int(st.selectbox("Simulations", [500, 1000, 2000],
                                  index=1, key="stress-n"))
        mode_label = st.radio(
            "Withdrawals", ["Inflation-adjusted (level real)",
                            "Fixed nominal"], key="stress-mode")
    if stock_pct + cash_pct > 100:
        st.warning("Stocks plus cash cannot exceed 100%; bonds are the "
                   "remainder. Lower one of them.")
        return
    allocation = (stock_pct / 100, (100 - stock_pct - cash_pct) / 100,
                  cash_pct / 100)
    st.caption(esc(
        f"Allocation: {allocation[0]:.0%} stocks / "
        f"{allocation[1]:.0%} bonds / {allocation[2]:.0%} cash "
        "(cash assumed to keep pace with inflation)."))
    result = stress_test(
        balance, withdrawal, years, allocation, historical_start=start,
        scenario=scenario, n_simulations=n_sims,
        withdrawal_mode=("real" if mode_label.startswith("Inflation")
                         else "nominal"))
    chosen = result["chosen_period"]
    st.markdown(esc(
        f"**{start} replay** ({result['historical_years']} years of "
        f"data): worst year {chosen['worst_year_return']:.0%}, "
        f"average {chosen['average_return']:.1%} real."))
    _metrics_row(st, chosen)

    tab_hist, tab_seq, tab_alloc, tab_mc = st.tabs([
        "Historical periods", "Same returns, different order",
        "Allocation comparison", "Monte Carlo"])
    with tab_hist:
        st.line_chart({f"Retired {s}": r["balances"]
                       for s, r in result["historical"].items()})
        st.table(_path_table(
            [(f"Retired {s} ({r['years']} yrs)", r)
             for s, r in result["historical"].items()]))
        st.write(esc("Earlier starts replay more years when data "
                     "allows. " + result["assumptions"]))
    with tab_seq:
        seq = result["sequence"]
        st.line_chart({
            f"{start} order (as it happened)":
                seq["forward"]["balances"],
            "Same returns, reverse order":
                seq["reverse"]["balances"]})
        st.table(_path_table([("As it happened", seq["forward"]),
                              ("Reverse order", seq["reverse"])]))
        st.write(esc(
            f"Identical returns (average {seq['average_return']:.1%}), "
            f"identical withdrawals; ending difference "
            f"{_money(abs(seq['ending_difference']))}. Without "
            f"withdrawals both orders end at "
            f"{_money(seq['ending_without_withdrawals'])}. "
            + seq["assumptions"]))
    with tab_alloc:
        st.line_chart({label: r["balances"]
                       for label, r in result["allocations"].items()})
        st.table(_path_table(list(result["allocations"].items())))
        st.write(esc(
            f"Every mix faces the identical {start}-"
            f"{chosen['end_year']} market. More stocks usually raise "
            "the ending balance and deepen the worst drawdown; cash "
            "dampens both. " + result["assumptions"]))
    with tab_mc:
        mc = result["monte_carlo"]
        lo, hi = mc["success_rate_ci95"]
        cols = st.columns(3)
        cols[0].metric(
            f"Funded every withdrawal ({mc['n_simulations']:,} sims)",
            f"{mc['success_rate']:.0%}", f"95% CI {lo:.0%}–{hi:.0%}")
        cols[1].metric("Median ending balance",
                       _money(mc["ending_percentiles"][50]))
        cols[2].metric("Median max drawdown",
                       f"{mc['median_max_drawdown']:.0%}")
        st.line_chart({
            "10th percentile": mc["percentile_paths"][10],
            "Median": mc["percentile_paths"][50],
            "90th percentile": mc["percentile_paths"][90]})
        st.table([{"Ending balance percentile": f"{pct}th",
                   "Balance": _money(value)}
                  for pct, value in mc["ending_percentiles"].items()])
        st.write(esc(mc["assumptions"]))
    st.info(esc("What to examine: " + result["interpretation"]))
