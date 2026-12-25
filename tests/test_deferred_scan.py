"""Deferred success-by-age scan: primary renders first, scan fills in after."""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from utils import sim_runner as sr  # noqa: E402


@pytest.fixture(autouse=True)
def _no_disk_cache(monkeypatch):
    monkeypatch.setattr(sr, "_disk", lambda: None)
    sr.clear_cache(include_disk=False)
    yield
    sr.clear_cache(include_disk=False)


def test_primary_plan_has_no_scan_calls():
    plan = sr.plan_primary_analysis({}, 500, 55)
    assert plan.job["calls"]
    assert all(c[0] != "scan" for c in plan.job["calls"])


def test_scan_plan_has_only_scan_calls_and_same_key_as_full():
    full = sr.plan_full_analysis({}, 500, 55)
    scan = sr.plan_age_scan({}, 500, 55, primary_success_rate=0.9)
    assert len(scan.job["calls"]) == 51
    assert all(c[0] == "scan" for c in scan.job["calls"])
    full_scans = [c for c in full.job["calls"] if c[0] == "scan"]
    assert scan.job["calls"] == full_scans


def test_primary_result_pending_and_not_served_as_full():
    res = sr.execute_plan(sr.plan_primary_analysis({}, 40, 55, (54, 57, 1)))
    assert res["scan_pending"] is True
    assert res["success_rate_by_age"] == {}
    assert res["earliest_retirement_age"] is None
    # A later full plan must not get the scanless result from cache.
    full = sr.plan_full_analysis({}, 40, 55, (54, 57, 1))
    assert full.result is None
    assert any(c[0] == "scan" for c in full.job["calls"])


def test_deferred_scan_merges_to_same_numbers_as_full():
    primary = sr.execute_plan(sr.plan_primary_analysis({}, 40, 55, (54, 57, 1)))
    scan = sr.execute_plan(sr.plan_age_scan(
        {}, 40, 55, primary_success_rate=primary["primary_result"]["success_rate"],
        scan_age_range=(54, 57, 1)))
    merged = {**primary, **scan}
    full = sr.execute_plan(sr.plan_full_analysis({}, 40, 55, (54, 57, 1)))
    assert merged["scan_pending"] is False
    assert merged["success_rate_by_age"] == full["success_rate_by_age"]
    assert merged["earliest_retirement_age"] == full["earliest_retirement_age"]


def test_scan_cache_shared_with_full_plan():
    sr.execute_plan(sr.plan_age_scan({}, 40, 55, scan_age_range=(54, 57, 1)))
    full = sr.plan_full_analysis({}, 40, 55, (54, 57, 1))
    assert all(c[0] != "scan" for c in full.job["calls"])  # scans from cache
