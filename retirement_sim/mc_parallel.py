"""Parallel Monte Carlo workers (process-pool).

Kept ENGINE-SIDE and deliberately UI-FREE: spawned workers import only this
module + the fast engine (``account_simulation`` / ``config`` / numpy), never
Streamlit/Plotly — otherwise per-worker startup would dwarf the speedup.

The parent process fully configures ``config`` (applies user overrides +
recomputes derived constants), snapshots its plain-data attributes, and hands
that snapshot to each worker's ``worker_init`` so the worker's ``config`` is an
exact replica — no re-derivation logic (and thus no UI imports) needed in the
worker.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from retirement_sim import account_simulation as sim
from retirement_sim import config as cfg
from retirement_sim.outcome_split import classify_path_outcome

def cfg_snapshot() -> Dict[str, Any]:
    """Flat dict of ``config``'s plain-data module attributes (for pickling to
    workers). Skips dunders and non-data objects (functions, modules)."""
    snap: Dict[str, Any] = {}
    for k, v in vars(cfg).items():
        if k.startswith("__"):
            continue
        if isinstance(v, (int, float, str, bool, list, dict, tuple)) or v is None:
            snap[k] = v
    return snap


def worker_init(snapshot: Dict[str, Any]) -> None:
    """Pool initializer: replicate the parent's fully-configured ``config`` state
    onto this worker's ``config`` module."""
    for k, v in snapshot.items():
        try:
            setattr(cfg, k, v)
        except Exception:
            pass


def _trajectory_from_portfolio(portfolio) -> List[Tuple[int, float]]:
    out: List[Tuple[int, float]] = []
    for record in (getattr(portfolio, "yearly_history", None) or []):
        try:
            out.append((int(record["age"]), float(record["total"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _bytype_from_portfolio(portfolio) -> List[Dict[str, float]]:
    """Per-year balance by account category (AccountType.value keys) — needed for
    the bridge-years / accessible-balance analysis. The engine already stores
    ``record['by_type']``; this just surfaces it (plain floats, picklable)."""
    out: List[Dict[str, float]] = []
    for record in (getattr(portfolio, "yearly_history", None) or []):
        try:
            bt = record.get("by_type") or {}
            row: Dict[str, float] = {"age": int(record["age"])}
            for k, v in bt.items():
                row[str(k)] = float(v)
            # The partner's own balances, as "partner_<category>" (bridge to 59½).
            for k, v in (record.get("partner_by_type") or {}).items():
                row["partner_" + str(k)] = float(v)
            if record.get("roth_penalty_free") is not None:
                row["roth_penalty_free"] = float(record["roth_penalty_free"])
            out.append(row)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def run_cuts(spending_log) -> List[list]:
    """``[dollars, deep]`` for each retirement year of one run that had a trim of at
    least a dollar, in age order. ``dollars`` is what the spending rules trimmed
    (today's dollars); ``deep`` is 1 when the portfolio rule was part of it, 0 when
    only the loss-year rule trimmed."""
    return [[round(float(r["cut"]), 2), 1 if r.get("deep") else 0]
            for r in (spending_log or []) if float(r.get("cut", 0.0) or 0.0) >= 1.0]


def sim_task(args) -> Dict[str, Any]:
    """Run a batch of ``n_sims`` detailed simulations at ``age``.

    ``args = (age, n_sims, detail_k, seed[, collect_balances])``. Returns
    aggregate scalars for all sims plus full per-path detail (trajectory +
    withdrawal_log as plain dicts) for up to ``detail_k`` of them — everything
    picklable, no portfolio objects.

    With ``collect_balances`` the batch also returns ``balances_by_age``:
    every sim's total balance at each age from ``cfg.YOUR_AGE`` to the plan
    end, with a depleted path counting as $0 after its last recorded year.
    Per-age balance percentiles must use this all-paths series, not the
    ``detail_k`` trajectory sample: at the default 1,000 sims the sample is
    300 paths (300 of 25,000 at the largest setting), so percentiles taken
    over it were far noisier than the final-balance percentiles and the
    success rate they were shown beside, despite captions saying "all
    simulated paths". It is opt-in because it is one float per sim per age;
    sweep batches that only need finals do not pay for it.

    Path ``i`` is seeded ``seed + i`` (``account_simulation.path_seed``), so
    a run split into batches -- each seeded with the base seed plus the index
    of its first path -- simulates exactly the paths of one unsplit batch, and
    no path's draws depend on the paths before it.

    ``spending_by_age`` is every sim's guardrail-adjusted living spending by age
    (``{age: [dollars, ...]}``), so the spending-range chart covers the same
    runs as the success rate rather than only the ``detail_k`` sample.
    ``health_by_age`` is the same for the health-insurance premium the engine
    pays on top of it (``spending_log["health"]``), for the spending chart.
    ``cuts_by_run`` lists, for every sim in run order, the yearly dollars the
    spending rules trimmed in each retirement year with a trim (``run_cuts``).

    ``aca_cliff_by_age`` has, for each year somebody is on the marketplace, one entry per
    run: the credit lost (dollars) if that run's income was over the 400% FPL cliff, else None.

    A simulation that RAISES is dropped from both ``successes`` and ``finals``,
    which silently shrinks the denominator the caller divides by — a config that
    made 30% of paths crash would report a confident success rate over the
    surviving 70%. The batch therefore also reports ``errors`` (how many runs
    raised) and ``first_error`` (repr of the first exception) so the caller can
    surface a warning instead of quietly reporting a biased rate.
    """
    age, n_sims, detail_k, seed = args[:4]
    collect_balances = bool(args[4]) if len(args) > 4 else False
    # A bad batch definition (n < 1, seed out of range, return assumptions
    # that draw NaNs, allocations that do not sum to 1) raises here, once,
    # instead of failing every path and reporting a rate over zero survivors.
    n_sims = sim._validate_n_simulations(n_sims, "n_sims")
    sim._validate_seed(seed, "seed")
    sim.validate_monte_carlo_config(age)
    successes = 0
    errors = 0
    first_error = None
    finals: List[float] = []
    home_equity_used: List[float] = []
    details: List[dict] = []
    spending_by_age: Dict[int, List[float]] = {}
    health_by_age: Dict[int, List[float]] = {}
    balances_by_age: Dict[int, List[float]] = {}
    cuts_by_run: List[List[float]] = []
    outcome_counts = {"full_success": 0, "reduced_success": 0, "depleted": 0}
    aca_cliff_by_age: Dict[int, List[Any]] = {}
    for i in range(int(n_sims)):
        try:
            success, portfolio = sim.run_detailed_simulation(
                age, verbose=False, random_seed=sim.path_seed(seed, i))
        except Exception as exc:  # noqa: BLE001 - a crashed path must not kill the batch
            errors += 1
            if first_error is None:
                first_error = repr(exc)
            continue
        if success:
            successes += 1
        fb = float(portfolio.get_total_balance())
        finals.append(fb)
        home_equity_used.append(float(getattr(portfolio, "home_equity_used", 0.0) or 0.0))
        for row in (getattr(portfolio, "spending_log", None) or []):
            spending_by_age.setdefault(int(row["age"]), []).append(float(row.get("living", 0.0)))
            health_by_age.setdefault(int(row["age"]), []).append(float(row.get("health", 0.0)))
            if "aca_over" in row:      # a marketplace year: the credit lost if income cleared the cliff
                aca_cliff_by_age.setdefault(int(row["age"]), []).append(
                    float(row["aca_lost"]) if row["aca_over"] else None)
        path_cuts = run_cuts(getattr(portfolio, "spending_log", None))
        cuts_by_run.append(path_cuts)
        outcome_counts[classify_path_outcome(bool(success), path_cuts)] += 1
        if collect_balances:
            # One entry per sim at every age on the plan axis, so the
            # caller's per-age percentiles have the same denominator (the
            # paths that ran) at every age. A path that ran out stops
            # recording; it counts as $0 from the year after its last
            # record, matching _percentile_trajectories' alignment.
            by_age = {a: v for a, v in _trajectory_from_portfolio(portfolio)}
            for a in range(int(cfg.YOUR_AGE), int(cfg.plan_end_age()) + 1):
                balances_by_age.setdefault(a, []).append(float(by_age.get(a, 0.0)))
        if len(details) < detail_k:
            traj = _trajectory_from_portfolio(portfolio)
            if traj:
                details.append({
                    "success": bool(success),
                    "final": fb,
                    "trajectory": traj,
                    "bytype": _bytype_from_portfolio(portfolio),
                    "withdrawal_log": [dict(r) for r in (getattr(portfolio, "withdrawal_log", None) or [])],
                })
    home_sorted = sorted(home_equity_used)
    median_home = (home_sorted[len(home_sorted) // 2] if len(home_sorted) % 2
                   else (home_sorted[len(home_sorted) // 2 - 1]
                         + home_sorted[len(home_sorted) // 2]) / 2) if home_sorted else 0.0
    return {"age": age, "n": len(finals), "requested_n": int(n_sims),
            "successes": successes, "finals": finals,
            # Success may be funded by the home-equity backstop while finals
            # exclude the house; surface the reliance with the rate.
            "paths_using_home_equity": sum(1 for v in home_equity_used if v > 0),
            "median_home_equity_used": float(median_home),
            "details": details, "spending_by_age": spending_by_age,
            "health_by_age": health_by_age, "balances_by_age": balances_by_age,
            "cuts_by_run": cuts_by_run,
            "outcome_counts": outcome_counts,
            "aca_cliff_by_age": aca_cliff_by_age,
            "errors": errors, "first_error": first_error}
