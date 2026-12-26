"""Flagship Tax/Healthcare/Resilience tools: independent expectations."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.flagship_tax_health import (  # noqa: E402
    healthcare_longevity_planner,
    resilience_analyzer,
    tax_withdrawal_lab,
)

from retirement_sim import config as cfg  # noqa: E402


def test_rmd_forced_at_start_age_and_uniform_table():
    # Age 75, born 1951 (2026-75) -> start 73; RMD = balance/24.6 at 75.
    r = tax_withdrawal_lab(taxable=0, traditional=246_000, roth=500_000,
                           annual_spending=10_000, ss_income=0,
                           other_income=0, years=1, ages=(75, 75),
                           strategies=("roth-first",))
    row = r["by_strategy"]["roth-first"]["rows"][0]
    assert row["rmd"] == 246_000 / cfg.RMD_TABLE[75]
    assert row["withdrawals"]["traditional"] >= row["rmd"]


def test_no_rmd_before_start_and_conversion_only_before():
    r = tax_withdrawal_lab(ages=(67, 67), years=3,
                           strategies=("roth-conversion",))
    path = r["by_strategy"]["roth-conversion"]
    assert path["total_rmd"] == 0
    assert path["total_converted"] > 0
    assert path["rows"][0]["conversion"] <= 100_000


def test_ss_taxation_and_irmaa_lookback_present():
    r = tax_withdrawal_lab(ages=(67, 67), years=3, ss_income=60_000,
                           prior_magi=300_000,
                           strategies=("taxable-first",))
    rows = r["by_strategy"]["taxable-first"]["rows"]
    assert 0 < rows[0]["ss_taxable"] <= 0.85 * 60_000
    # Year-1 premiums price off prior MAGI (high tier), not year-1 MAGI.
    assert rows[0]["irmaa_premiums"] == cfg.calculate_medicare_irmaa(
        300_000, enrollees=2, status="MFJ")


def test_strategies_same_spending_different_tax_proportional():
    r = tax_withdrawal_lab(years=10)
    assert set(r["by_strategy"]) == {
        "taxable-first", "traditional-first", "roth-first", "proportional",
        "bracket-managed", "roth-conversion"}
    taxes = {s: v["total_tax"] for s, v in r["by_strategy"].items()}
    assert len({round(t) for t in taxes.values()}) > 2
    assert "not a tax return" in r["assumptions"]
    assert "Omitted" in r["assumptions"]


def test_state_tax_adds_cost():
    kw = dict(years=5, annual_spending=150_000,
              strategies=("traditional-first",))
    base = tax_withdrawal_lab(**kw)
    taxed = tax_withdrawal_lab(state="CA", **kw)
    assert (taxed["by_strategy"]["traditional-first"]["total_tax"]
            > base["by_strategy"]["traditional-first"]["total_tax"])


def test_healthcare_horizons_and_ltc_scenario():
    r = healthcare_longevity_planner(end_ages=(85, 95))
    assert r["horizons"][95]["total_healthcare"] > \
        r["horizons"][85]["total_healthcare"]
    # LTC 85,86,87 at $120k inside the to-95 horizon.
    assert r["horizons"][95]["total_ltc"] == 360_000
    assert r["horizons"][85]["total_ltc"] == 120_000
    assert "not a success probability" in r["assumptions"]


def test_resilience_survivor_income_and_shocks():
    r = resilience_analyzer()
    # Larger SS $30k + half pension $6k + other $0 = $36k; lost $18k.
    assert r["survivor_income"] == 36_000
    assert r["income_lost_at_survivor"] == 18_000
    base = r["scenarios"]["baseline"]["ending_balance"]
    for name in ("one-time-expense", "asset-loss", "long-term-care",
                 "survivor"):
        assert r["scenarios"][name]["ending_balance"] < base
    ill = r["survivor_tax_illustration"]
    assert ill["tax_single"] >= ill["tax_mfj"]


def test_padded_series_equal_lengths_for_line_chart():
    # Unequal horizon series transposed in st.line_chart (pad UI check).
    from education.flagship_tax_health import _padded_series
    out = _padded_series({"To age 85": [1, 2], "To age 95": [1, 2, 3, 4]})
    assert out == [{"To age 85": 1, "To age 95": 1},
                   {"To age 85": 2, "To age 95": 2},
                   {"To age 85": None, "To age 95": 3},
                   {"To age 85": None, "To age 95": 4}]
    assert _padded_series({}) == []
