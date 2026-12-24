"""Per-age percentile denominators in the primary Monte Carlo assembly.

Regression tests for two denominator defects found in the Dec 2026 Monte
Carlo validation:

1. ``networth_by_year`` / median-p10-p90 trajectories were percentiles over
   the ``detail_k`` trajectory sample (capped at 300 paths however large
   ``n_simulations`` is), while final-balance percentiles and the success
   rate used every path -- and the chart caption said "all simulated
   paths". Chunks now carry ``balances_by_age`` for every path and the
   assembly prefers it.
2. ``spending_by_year`` / ``health_by_year`` silently became
   survivor-conditional at older ages (a depleted path stops logging
   spending), while balances counted the same path as $0. The assembly now
   pads a depleted path as $0 funded spending, so every age has the same
   denominator: the paths that ran.
"""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UI = os.path.join(_ROOT, "ui")
for _p in (_ROOT, _UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from retirement_sim import config as cfg
from retirement_sim import mc_parallel
from utils import sim_runner as sr


def test_sim_task_collect_balances_covers_every_path_and_age():
    r = mc_parallel.sim_task((60, 6, 2, 1000, True))
    assert r["n"] == 6 and r["errors"] == 0
    ages = list(range(int(cfg.YOUR_AGE), int(cfg.plan_end_age()) + 1))
    assert sorted(r["balances_by_age"]) == ages
    # Every path contributes at every age (depleted paths as $0), unlike the
    # detail sample, which is capped at detail_k=2 here.
    assert all(len(r["balances_by_age"][a]) == 6 for a in ages)
    assert len(r["details"]) == 2
    # The last age is the final balance of every path, in run order.
    assert r["balances_by_age"][ages[-1]] == r["finals"] or \
        sorted(r["balances_by_age"][ages[-1]]) == sorted(r["finals"])


def test_sim_task_balances_are_opt_in():
    r = mc_parallel.sim_task((60, 3, 0, 1000))
    assert r["balances_by_age"] == {}


def _chunk(finals, balances_by_age, spending_by_age, details=None):
    n = len(finals)
    return {"finals": finals, "successes": n, "n": n, "details": details or [],
            "spending_by_age": spending_by_age, "health_by_age": {},
            "balances_by_age": balances_by_age, "cuts_by_run": [[] for _ in range(n)],
            "errors": 0, "first_error": None}


def test_assembly_networth_percentiles_use_all_paths_not_detail_sample():
    # 100 paths: 90 end at $0, 10 at $1M. The single detail trajectory is a
    # lucky one; percentiles over it would claim p10 = $1M.
    finals = [0.0] * 90 + [1e6] * 10
    balances = {90: finals, 95: finals}
    detail = {"trajectory": [(90, 1e6), (95, 1e6)], "success": True,
              "withdrawal_log": [], "bytype": []}
    primary = sr._assemble_primary_from_chunks(
        60, [_chunk(finals, balances, {}, details=[detail])])
    rows = {r["age"]: r for r in primary["networth_by_year"]}
    assert rows[95]["n"] == 100
    assert rows[95]["p10"] == 0.0 and rows[95]["p50"] == 0.0
    assert rows[95]["p90"] == float(np.percentile(finals, 90))
    # Median trajectory agrees with the all-paths percentiles, and with the
    # final-balance median over the same population.
    assert dict(primary["median_trajectory"])[95] == primary["median_final"] == 0.0


def test_assembly_spending_percentiles_pad_depleted_paths_as_zero():
    # 100 paths, but only 60 still log spending at age 90 (40 ran out).
    finals = [0.0] * 40 + [1e6] * 60
    spending = {60: [50_000.0] * 100, 90: [50_000.0] * 60}
    primary = sr._assemble_primary_from_chunks(
        60, [_chunk(finals, {}, spending)])
    rows = {r["age"]: r for r in primary["spending_by_year"]}
    assert rows[90]["n"] == 100
    # Unconditional: 40% at $0 puts p10/p25 at $0; the median is still the
    # survivors' spending. Survivor-conditional rows would show p10=$50k.
    assert rows[90]["p10"] == 0.0 and rows[90]["p25"] == 0.0
    assert rows[90]["p50"] == 50_000.0
    assert rows[60]["p10"] == 50_000.0
