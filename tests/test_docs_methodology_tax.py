"""Documentation-consistency pins for METHODOLOGY.md and TAX_MODEL.md.

The early-access strategies (Rule of 55, SEPP, Roth ladder), the 50%
starting taxable basis and the retirement-state switch were implemented
long before the docs described them; TAX_MODEL.md even denied that the
exceptions existed. These tests keep the two documents describing the
engine as it is on main, so a future edit cannot quietly reintroduce the
stale claims. They read text only -- no simulation runs.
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
    assert "household-pooled" in TAX_MODEL
    assert "entire starting Roth balance" in TAX_MODEL
    assert "Qualified-distribution clock — not tracked" in TAX_MODEL
    assert "ROTH_CONVERSION_STOP_AGE" in TAX_MODEL
    assert "ROTH_CONVERSION_STOP_AGE" in METHODOLOGY
    # Ladder-off default is named as the optimistic simplification it is.
    assert "optimistic simplification" in METHODOLOGY


def test_taxable_basis_assumption_is_documented():
    assert "DEFAULT_COST_BASIS_RATIO" in TAX_MODEL
    assert "50% cost basis" in TAX_MODEL
    assert "Embedded losses are never realized" in TAX_MODEL
    assert "Short-term gains, tax lots, holding" in TAX_MODEL
    assert "DEFAULT_COST_BASIS_RATIO" in METHODOLOGY


def test_state_residency_and_mfs_are_documented():
    assert "RETIREMENT_STATE_CHOICE" in TAX_MODEL
    assert "HOME_EVENTS" in TAX_MODEL
    assert "part-year" in TAX_MODEL
    # MFS is unsupported and the silent MFJ fallback is warned about.
    assert "Married filing separately" in TAX_MODEL
    assert "silently to MFJ" in TAX_MODEL
    assert "silently to MFJ" in METHODOLOGY


def test_healthcare_limits_are_documented():
    # IRMAA timing approximation and its companions.
    assert "two years earlier" in TAX_MODEL
    assert "SSA-44" in TAX_MODEL
    assert "split evenly" in TAX_MODEL
    # ACA MAGI known understatement (nontaxable Social Security omitted).
    assert "nontaxable Social Security" in TAX_MODEL
    assert "known optimistic" in TAX_MODEL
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
