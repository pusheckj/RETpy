"""Pure-function annual double-entry and conservation audit checks.

Each check evaluates a single accounting identity strictly from keys already
present in ``year_row``. Missing fields are never fabricated; checks whose
required inputs are absent (or ``None``) are skipped gracefully.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

CheckStatus = Literal["pass", "warn", "fail", "skip"]

NON_NEGATIVE_BALANCE_KEYS: tuple[str, ...] = (
    "beginning_balance",
    "ending_balance",
    "taxable_balance",
    "traditional_balance",
    "roth_balance",
    "hsa_balance",
    "cash_balance",
)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Structured outcome of a single annual audit check.

    Attributes:
        id: Stable machine-readable identifier for the check.
        label: Human-readable title describing the identity checked.
        status: Outcome status (``"pass"``, ``"warn"``, ``"fail"``, or ``"skip"``).
        delta: Signed discrepancy (``actual - expected``), most-negative balance
            for non-negativity checks, or ``None`` when not applicable.
        note: Short plain-language explanation of the result.
    """

    id: str
    label: str
    status: CheckStatus
    delta: float | None = None
    note: str = ""


def _as_float(value: Any) -> float | None:
    """Convert a numeric value to ``float``, rejecting booleans and ``None``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _extract_required(
    year_row: Mapping[str, Any],
    keys: tuple[str, ...],
) -> dict[str, float] | None:
    """Return numeric values for ``keys`` if every key is present and numeric."""
    extracted: dict[str, float] = {}
    for key in keys:
        if key not in year_row:
            return None
        numeric = _as_float(year_row[key])
        if numeric is None:
            return None
        extracted[key] = numeric
    return extracted


def _classify_delta(delta: float, tolerance: float) -> CheckStatus:
    """Classify an accounting discrepancy against ``tolerance``.

    Discrepancies within ``tolerance`` pass, discrepancies within
    ``10 * tolerance`` warn (unless ``tolerance == 0``), and larger or
    non-finite discrepancies fail.
    """
    if not math.isfinite(delta):
        return "fail"
    abs_delta = abs(delta)
    if abs_delta <= tolerance:
        return "pass"
    if tolerance > 0.0 and abs_delta <= tolerance * 10.0:
        return "warn"
    return "fail"


def _check_identity(
    *,
    check_id: str,
    label: str,
    actual: float,
    expected: float,
    tolerance: float,
    formula: str,
) -> CheckResult:
    """Build a ``CheckResult`` comparing ``actual`` against ``expected``."""
    if not (math.isfinite(actual) and math.isfinite(expected)):
        return CheckResult(
            id=check_id,
            label=label,
            status="fail",
            delta=None,
            note=f"Non-finite value encountered while checking {formula}.",
        )
    delta = actual - expected
    status = _classify_delta(delta, tolerance)
    if status == "pass":
        note = f"Balanced within tolerance ({tolerance:.2f}): {formula}."
    else:
        note = (
            f"Discrepancy of {delta:+.2f} "
            f"(actual={actual:.2f}, expected={expected:.2f}) for {formula}."
        )
    return CheckResult(
        id=check_id,
        label=label,
        status=status,
        delta=delta,
        note=note,
    )


def _check_net_cash_flow(
    year_row: Mapping[str, Any],
    tolerance: float,
) -> CheckResult | None:
    """Check ``inflows - outflows == net_cash_flow``."""
    values = _extract_required(year_row, ("inflows", "outflows", "net_cash_flow"))
    if values is None:
        return None
    expected = values["inflows"] - values["outflows"]
    return _check_identity(
        check_id="net_cash_flow",
        label="Net cash-flow identity",
        actual=values["net_cash_flow"],
        expected=expected,
        tolerance=tolerance,
        formula="inflows - outflows == net_cash_flow",
    )


def _check_ending_balance_reconciliation(
    year_row: Mapping[str, Any],
    tolerance: float,
) -> CheckResult | None:
    """Check ``beginning_balance + contributions + growth - withdrawals == ending_balance``."""
    keys = (
        "beginning_balance",
        "contributions",
        "growth",
        "withdrawals",
        "ending_balance",
    )
    values = _extract_required(year_row, keys)
    if values is None:
        return None
    expected = (
        values["beginning_balance"]
        + values["contributions"]
        + values["growth"]
        - values["withdrawals"]
    )
    return _check_identity(
        check_id="ending_balance_reconciliation",
        label="Ending balance reconciliation",
        actual=values["ending_balance"],
        expected=expected,
        tolerance=tolerance,
        formula="beginning_balance + contributions + growth - withdrawals == ending_balance",
    )


def _check_non_negative_balances(
    year_row: Mapping[str, Any],
    tolerance: float,
) -> CheckResult | None:
    """Check that any provided account balances are non-negative."""
    present: dict[str, float] = {}
    for key in NON_NEGATIVE_BALANCE_KEYS:
        if key not in year_row:
            continue
        numeric = _as_float(year_row[key])
        if numeric is not None:
            present[key] = numeric
    if not present:
        return None

    non_finite_keys = sorted(k for k, v in present.items() if not math.isfinite(v))
    if non_finite_keys:
        joined = ", ".join(non_finite_keys)
        return CheckResult(
            id="non_negative_balances",
            label="Non-negative balances",
            status="fail",
            delta=None,
            note=f"Non-finite balance values found for: {joined}.",
        )

    negative_keys = {k: v for k, v in present.items() if v < 0.0}
    if not negative_keys:
        return CheckResult(
            id="non_negative_balances",
            label="Non-negative balances",
            status="pass",
            delta=0.0,
            note=f"All {len(present)} provided balance field(s) are non-negative.",
        )

    worst_key, worst_val = min(negative_keys.items(), key=lambda item: item[1])
    status: CheckStatus = "warn" if abs(worst_val) <= tolerance else "fail"
    joined = ", ".join(f"{k}={v:.2f}" for k, v in sorted(negative_keys.items()))
    return CheckResult(
        id="non_negative_balances",
        label="Non-negative balances",
        status=status,
        delta=worst_val,
        note=f"Negative balance(s) detected ({joined}); worst is {worst_key}.",
    )


def _check_tax_component_sum(
    year_row: Mapping[str, Any],
    tolerance: float,
) -> CheckResult | None:
    """Check ``federal_tax + state_tax + fica_tax == total_tax``."""
    values = _extract_required(
        year_row,
        ("federal_tax", "state_tax", "fica_tax", "total_tax"),
    )
    if values is None:
        return None
    expected = values["federal_tax"] + values["state_tax"] + values["fica_tax"]
    return _check_identity(
        check_id="tax_component_sum",
        label="Tax component sum",
        actual=values["total_tax"],
        expected=expected,
        tolerance=tolerance,
        formula="federal_tax + state_tax + fica_tax == total_tax",
    )


def _check_tax_withholding_consistency(
    year_row: Mapping[str, Any],
    tolerance: float,
) -> CheckResult | None:
    """Check ``tax_withheld + tax_due - tax_refund == total_tax``."""
    values = _extract_required(
        year_row,
        ("tax_withheld", "tax_due", "tax_refund", "total_tax"),
    )
    if values is None:
        return None
    expected = values["tax_withheld"] + values["tax_due"] - values["tax_refund"]
    return _check_identity(
        check_id="tax_withholding_consistency",
        label="Tax and withholding consistency",
        actual=values["total_tax"],
        expected=expected,
        tolerance=tolerance,
        formula="tax_withheld + tax_due - tax_refund == total_tax",
    )


def run_annual_audit_checks(
    year_row: dict[str, Any],
    *,
    tolerance: float = 1.0,
) -> list[CheckResult]:
    """Run applicable annual accounting checks for a single simulation year row.

    Checks are executed only when every required key is present and numeric in
    ``year_row``; missing inputs are never fabricated.

    Args:
        year_row: Mapping of annual simulation metrics (e.g., inflows, outflows,
            balances, and tax totals).
        tolerance: Non-negative rounding tolerance for equality checks. Deltas
            within ``tolerance`` pass; deltas up to ``10 * tolerance`` warn
            when ``tolerance > 0``; larger discrepancies fail.

    Returns:
        Ordered list of ``CheckResult`` instances for all applicable checks.

    Raises:
        ValueError: If ``tolerance`` is negative or non-finite.
    """
    if not math.isfinite(tolerance) or tolerance < 0.0:
        raise ValueError("tolerance must be a finite non-negative number.")

    checks = (
        _check_net_cash_flow,
        _check_ending_balance_reconciliation,
        _check_non_negative_balances,
        _check_tax_component_sum,
        _check_tax_withholding_consistency,
    )
    results: list[CheckResult] = []
    for check_fn in checks:
        result = check_fn(year_row, tolerance)
        if result is not None:
            results.append(result)
    return results


def summarize_audit_checks(results: Iterable[CheckResult]) -> dict[str, int]:
    """Count check outcomes across a sequence of ``CheckResult`` entries.

    Args:
        results: Iterable of ``CheckResult`` objects to summarize.

    Returns:
        Dictionary with integer counts for ``passed``, ``warned``, ``failed``,
        and ``skipped``.
    """
    counts: dict[str, int] = {
        "passed": 0,
        "warned": 0,
        "failed": 0,
        "skipped": 0,
    }
    status_map = {
        "pass": "passed",
        "warn": "warned",
        "fail": "failed",
        "skip": "skipped",
    }
    for result in results:
        bucket = status_map.get(result.status)
        if bucket is None:
            raise ValueError(f"Unknown check status: {result.status!r}")
        counts[bucket] += 1
    return counts
