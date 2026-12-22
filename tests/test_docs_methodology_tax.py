"""Documentation-consistency pins for METHODOLOGY.md and TAX_MODEL.md.

These tests keep the two documents describing the engine as built
(per-owner Roth ledgers, explicit taxable basis with loss carryforwards,
IRMAA two-year lookback, per-return ACA, MFS rejection), so a future edit
cannot quietly reintroduce stale claims. Text only -- no simulation runs.
"""
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(_ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


METHODOLOGY = _read("docs", "METHODOLOGY.md")
TAX_MODEL = _read("docs", "TAX_MODEL.md")
BOTH = METHODOLOGY + "\n" + TAX_MODEL


def test_stale_denials_are_gone():
    """The claims that contradicted the engine must not come back."""
    assert "separation-from-service exceptions are not modeled" not in BOTH
    assert "5-year rule per conversion is not modeled" not in BOTH
    assert "separate 5-year rule for each conversion" not in BOTH
    assert "stop** in the year the household reaches `SS_CLAIM_AGE`" not in BOTH
    assert "Not typically touched by the withdrawal waterfall" not in BOTH


def test_early_access_switches_are_documented():
    for switch in ("RULE_OF_55_ENABLED", "SEPP_72T_ENABLED",
                   "ROTH_LADDER_ENABLED"):
        assert switch in TAX_MODEL, switch
        assert switch in METHODOLOGY, switch
    # Default-off and the shape of each exception.
    assert "all default off" in TAX_MODEL
    assert "never applies to an IRA" in TAX_MODEL
    assert "fixed-amortization" in TAX_MODEL
    assert "notional ledger" in TAX_MODEL
    assert "Other §72(t) exceptions are not modeled" in TAX_MODEL


def test_roth_basis_and_clocks_are_documented():
    assert "per owner" in TAX_MODEL
    assert "household-pooled" not in BOTH
    assert "Qualified-distribution clock — tracked per owner" in TAX_MODEL
    assert "YOUR_ROTH_IRA_CONTRIBUTION_BASIS" in TAX_MODEL
    assert "Unknown opening history is explicit" in TAX_MODEL
    assert "ROTH_CONVERSION_STOP_AGE" in TAX_MODEL
    assert "ROTH_CONVERSION_STOP_AGE" in METHODOLOGY
    # Ladder-off default is named as the optimistic simplification it is.
    assert "optimistic simplification" in METHODOLOGY


def test_taxable_basis_assumption_is_documented():
    assert "DEFAULT_COST_BASIS_RATIO" in TAX_MODEL
    assert "YOUR_BROKERAGE_COST_BASIS" in TAX_MODEL
    assert "carries forward" in TAX_MODEL
    assert "Embedded losses are never realized" not in BOTH
    assert "Short-term capital gains, tax-lot selection, wash sales" in TAX_MODEL
    assert "DEFAULT_COST_BASIS_RATIO" in METHODOLOGY


def test_state_residency_and_mfs_are_documented():
    assert "RETIREMENT_STATE_CHOICE" in TAX_MODEL
    assert "HOME_EVENTS" in TAX_MODEL
    assert "part-year" in TAX_MODEL
    # MFS is unsupported and rejected, never silently MFJ.
    assert "Married filing separately" in TAX_MODEL
    assert "silently becoming MFJ" in TAX_MODEL
    assert "silently to MFJ" not in BOTH


def test_healthcare_limits_are_documented():
    # IRMAA timing approximation and its companions.
    assert "two years earlier" in TAX_MODEL
    assert "SSA-44" in TAX_MODEL
    assert "split evenly" not in BOTH
    assert "current-year MAGI instead" not in BOTH
    # ACA MAGI includes nontaxable Social Security, per tax household.
    assert "nontaxable Social Security" in TAX_MODEL
    assert "two tax households" in TAX_MODEL
    assert "nontaxable Social Security" in METHODOLOGY
    # Medicare scope limits.
    assert "Medicare Advantage" in TAX_MODEL
    assert "late-enrollment penalties" in TAX_MODEL


def test_withdrawal_order_matches_engine():
    """Medical HSA is second, not last; Roth step is the whole balance."""
    assert "HSA\nsecond" in METHODOLOGY or "HSA second" in METHODOLOGY
    assert "whole balance" in METHODOLOGY
    # RMDs and SEPP precede conversions within a retirement year.
    assert "RMDs first, then any SEPP" in METHODOLOGY


def test_monte_carlo_reporting_is_documented():
    assert "Wilson score interval" in METHODOLOGY
    assert "success_rate_ci95" in METHODOLOGY
    assert "paths_using_home_equity" in METHODOLOGY
