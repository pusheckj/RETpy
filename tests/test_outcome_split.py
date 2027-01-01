"""Unit tests for retirement_sim.outcome_split."""

from __future__ import annotations

import pytest

from retirement_sim.outcome_split import (
    classify_path_outcome,
    has_qualifying_cut,
    summarize_outcome_split,
)


def test_classify_all_three_outcomes() -> None:
    assert classify_path_outcome(True, []) == "full_success"
    assert classify_path_outcome(True, None) == "full_success"
    assert classify_path_outcome(True, [[250.0, 0]]) == "reduced_success"
    assert classify_path_outcome(False, []) == "depleted"
    assert classify_path_outcome(False, [[500.0, 1]]) == "depleted"


def test_min_cut_threshold_matches_run_cuts() -> None:
    assert has_qualifying_cut([[0.99, 1]]) is False
    assert has_qualifying_cut([[1.0, 0]]) is True
    assert classify_path_outcome(True, [[0.5, 0]]) == "full_success"
    assert classify_path_outcome(True, [[1.0, 0]]) == "reduced_success"


def test_deep_only_distinguishes_deep_vs_loss_year_trims() -> None:
    loss_year_only = [[300.0, 0]]
    with_deep_cut = [[100.0, 0], [450.0, 1]]

    assert classify_path_outcome(True, loss_year_only, deep_only=False) == "reduced_success"
    assert classify_path_outcome(True, loss_year_only, deep_only=True) == "full_success"
    assert classify_path_outcome(True, with_deep_cut, deep_only=True) == "reduced_success"


def test_summarize_counts_and_rates_partition_paths() -> None:
    outcomes = [True, True, True, False, False]
    cuts_by_run = [
        [],
        [[200.0, 0]],
        [[400.0, 1]],
        [],
        [[600.0, 1]],
    ]
    summary = summarize_outcome_split(outcomes, cuts_by_run)
    assert summary["n"] == 5
    assert summary["full_success"] == 1
    assert summary["reduced_success"] == 2
    assert summary["depleted"] == 2
    assert summary["full_success"] + summary["reduced_success"] + summary["depleted"] == 5
    assert summary["full_success_rate"] == pytest.approx(0.2)
    assert summary["reduced_success_rate"] == pytest.approx(0.4)
    assert summary["depleted_rate"] == pytest.approx(0.4)
    assert summary["success_rate"] == pytest.approx(0.6)


def test_summarize_deep_only() -> None:
    outcomes = [True, True, False]
    cuts_by_run = [
        [[200.0, 0]],
        [[400.0, 1]],
        [[600.0, 1]],
    ]
    summary = summarize_outcome_split(outcomes, cuts_by_run, deep_only=True)
    assert summary["full_success"] == 1
    assert summary["reduced_success"] == 1
    assert summary["depleted"] == 1
    assert summary["success_rate"] == pytest.approx(2 / 3)


def test_summarize_empty_inputs() -> None:
    summary = summarize_outcome_split([], [])
    assert summary == {
        "n": 0,
        "full_success": 0,
        "reduced_success": 0,
        "depleted": 0,
        "full_success_rate": 0.0,
        "reduced_success_rate": 0.0,
        "depleted_rate": 0.0,
        "success_rate": 0.0,
    }


def test_summarize_mismatched_lengths_raises() -> None:
    with pytest.raises(ValueError, match="Length mismatch"):
        summarize_outcome_split([True, False], [[]])
