"""Tests for age-scan early stopping (mc_jobs.scan_ages)."""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from retirement_sim import mc_jobs  # noqa: E402


def _fake_scan(rates):
    """Build a deterministic scan_age stub recording every evaluated age."""
    called = []

    def _fn(age, max_n, seed, target, min_n=50, step=50, z=2.576, margin=0.05):
        called.append(age)
        rate = rates[age]
        n = 100
        successes = round(rate * n)
        return {
            "age": int(age),
            "n": n,
            "requested_n": int(max_n),
            "successes": successes,
            "errors": 0,
            "first_error": None,
        }

    return _fn, called


def test_early_stop_matches_full_scan_and_evaluates_fewer_ages(monkeypatch):
    rates = {50: 0.40, 55: 0.72, 60: 0.85, 65: 0.92, 70: 0.98}
    ages = list(rates.keys())

    fn_full, called_full = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn_full)
    full = mc_jobs.scan_ages(ages, 100, 1, 0.80, stop_at_target=False)

    fn_early, called_early = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn_early)
    early = mc_jobs.scan_ages(ages, 100, 1, 0.80, stop_at_target=True)

    assert full["earliest_retirement_age"] == 60
    assert early["earliest_retirement_age"] == full["earliest_retirement_age"]
    assert called_full == [50, 55, 60, 65, 70]
    assert called_early == [50, 55, 60]
    assert early["evaluated_ages"] == 3
    assert early["total_ages"] == 5
    assert early["stopped_early"] is True
    assert full["stopped_early"] is False
    assert set(full["success_rate_by_age"].keys()) == {50, 55, 60, 65, 70}


def test_no_age_qualifies(monkeypatch):
    rates = {50: 0.20, 55: 0.50, 60: 0.79}
    fn, called = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn)

    res = mc_jobs.scan_ages(list(rates.keys()), 100, 1, 0.80, stop_at_target=True)
    assert res["earliest_retirement_age"] is None
    assert called == [50, 55, 60]
    assert res["evaluated_ages"] == 3
    assert res["total_ages"] == 3
    assert res["stopped_early"] is False


def test_first_age_qualifies(monkeypatch):
    rates = {50: 0.90, 55: 0.95, 60: 0.99}
    fn, called = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn)

    res = mc_jobs.scan_ages(list(rates.keys()), 100, 1, 0.80, stop_at_target=True)
    assert res["earliest_retirement_age"] == 50
    assert called == [50]
    assert res["evaluated_ages"] == 1
    assert res["total_ages"] == 3
    assert res["stopped_early"] is True


def test_last_age_qualifies(monkeypatch):
    rates = {50: 0.30, 55: 0.60, 60: 0.80}
    fn, called = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn)

    res = mc_jobs.scan_ages(list(rates.keys()), 100, 1, 0.80, stop_at_target=True)
    assert res["earliest_retirement_age"] == 60
    assert called == [50, 55, 60]
    assert res["evaluated_ages"] == 3
    assert res["total_ages"] == 3
    assert res["stopped_early"] is False


@pytest.mark.parametrize(
    "rate,expected",
    [
        (0.79, 60),
        (0.80, 55),
        (0.81, 55),
    ],
)
def test_boundary_success_rate(monkeypatch, rate, expected):
    rates = {50: 0.40, 55: rate, 60: 0.95}
    fn, called = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn)

    res = mc_jobs.scan_ages(list(rates.keys()), 100, 1, 0.80, stop_at_target=True)
    assert res["earliest_retirement_age"] == expected
    if expected == 55:
        assert called == [50, 55]
        assert res["stopped_early"] is True
    else:
        assert called == [50, 55, 60]
        assert res["stopped_early"] is False


def test_unsorted_duplicate_ages_and_non_monotonic_curve(monkeypatch):
    # Curve dips below target at 60 after qualifying at 55.
    rates = {50: 0.50, 55: 0.82, 60: 0.70, 65: 0.95}
    ages = [65, 55, 60, 55, 50, 65]

    fn_full, called_full = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn_full)
    full = mc_jobs.scan_ages(ages, 100, 1, 0.80, stop_at_target=False)

    fn_early, called_early = _fake_scan(rates)
    monkeypatch.setattr(mc_jobs, "scan_age", fn_early)
    early = mc_jobs.scan_ages(ages, 100, 1, 0.80, stop_at_target=True)

    assert full["earliest_retirement_age"] == 55
    assert early["earliest_retirement_age"] == 55
    assert called_full == [50, 55, 60, 65]
    assert called_early == [50, 55]
    assert early["stopped_early"] is True


def test_empty_ages(monkeypatch):
    fn, called = _fake_scan({})
    monkeypatch.setattr(mc_jobs, "scan_age", fn)

    res = mc_jobs.scan_ages([], 100, 1, 0.80, stop_at_target=True)
    assert res == {
        "earliest_retirement_age": None,
        "success_rate_by_age": {},
        "scans": [],
        "evaluated_ages": 0,
        "total_ages": 0,
        "stopped_early": False,
    }
    assert called == []
