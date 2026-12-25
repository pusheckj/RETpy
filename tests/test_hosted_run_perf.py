"""Hosted-run performance guards (Dec 24, 2026: live app sat on
"Simulating 500 futures..." / "starting simulations").

The 500-sim primary batch is only ~1/8 of a full run's simulations: the
success-by-age scan (51 ages, 50-sim floor, 200 cap) added ~3,700 sims,
and pool progress fired only per chunk at 2 chunks/worker, so a hosted
2-worker container showed no progress for the first quarter of a
multi-minute run. These tests pin the hosted scan budget and the chunk
granularity that keeps progress moving.
"""
import concurrent.futures as cf
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from retirement_sim import mc_jobs  # noqa: E402
from utils import sim_runner as sr  # noqa: E402


@pytest.fixture(autouse=True)
def _no_disk_cache(monkeypatch):
    monkeypatch.setattr(sr, "_disk", lambda: None)
    sr.clear_cache(include_disk=False)
    yield
    sr.clear_cache(include_disk=False)


def _scan_args(plan):
    return [c[2] for c in plan.job["calls"] if c[0] == "scan"]


def test_hosted_scan_budget_is_capped(monkeypatch):
    monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "1")
    plan = sr.plan_full_analysis({}, 500, 55)
    args = _scan_args(plan)
    assert len(args) == 51                       # every age still scanned
    assert all(a[1] <= 100 for a in args)        # cap: 100 sims/age hosted
    assert all(a[4] == 25 and a[5] == 25 for a in args)   # early-stop floor/step


def test_local_scan_budget_unchanged(monkeypatch):
    monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "0")
    plan = sr.plan_full_analysis({}, 500, 55)
    args = _scan_args(plan)
    assert all(a[1] == 200 for a in args)
    assert all(a[4] == 50 and a[5] == 50 for a in args)


def test_hosted_and_local_scans_do_not_share_a_cache_key(monkeypatch):
    monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "1")
    hosted = sr.plan_full_analysis({}, 500, 55)
    monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "0")
    local = sr.plan_full_analysis({}, 500, 55)
    assert hosted.key != local.key


def test_scan_age_stops_at_hosted_floor_for_hopeless_age():
    # Retiring at 31 on the default plan is plainly hopeless: the hosted
    # floor lets it stop at 25 sims instead of 50.
    r = mc_jobs.scan_age(31, 100, 1, 0.80, min_n=25, step=25)
    assert r["n"] == 25


class _RecordingExecutor:
    _max_workers = 2

    def __init__(self):
        self.chunk_sizes = []

    def submit(self, fn, job, chunk):
        self.chunk_sizes.append(len(chunk))
        fut = cf.Future()
        fut.set_result([{"ok": True}] * len(chunk))
        return fut


def test_pool_chunks_are_small_enough_for_progress():
    job = {"base": mc_jobs.snapshot(), "patches": [],
           "calls": [["scan", -1, [55, 2, 1000, 0.8, 2, 2]]] * 59}
    ex = _RecordingExecutor()
    progress = []
    out = sr._run_calls(job, list(range(59)),
                        progress_callback=lambda f, m=None: progress.append(f),
                        executor=ex)
    assert len(out) == 59
    # 2 workers: at least 16 chunks, none holding more than 4 calls, so the
    # first progress update lands within the first few percent of the run
    # instead of after a quarter of it.
    assert len(ex.chunk_sizes) >= 16
    assert max(ex.chunk_sizes) <= 4
    assert progress and progress[0] <= 0.1
