"""Unit tests for ``retirement_sim.audit_checks``."""

from __future__ import annotations

import math
import unittest

from retirement_sim.audit_checks import (
    CheckResult,
    run_annual_audit_checks,
    summarize_audit_checks,
)


def _by_id(results: list[CheckResult]) -> dict[str, CheckResult]:
    return {item.id: item for item in results}


class TestAnnualAuditChecks(unittest.TestCase):
    """Verify conservation checks, graceful skipping, and summary counts."""

    def test_empty_row_skips_all_checks(self) -> None:
        results = run_annual_audit_checks({})
        self.assertEqual(results, [])
        self.assertEqual(
            summarize_audit_checks(results),
            {"passed": 0, "warned": 0, "failed": 0, "skipped": 0},
        )

    def test_partial_keys_skip_incomplete_checks(self) -> None:
        row = {"inflows": 1000.0, "outflows": 800.0}
        self.assertEqual(run_annual_audit_checks(row), [])

    def test_none_and_bool_values_are_skipped(self) -> None:
        row = {
            "inflows": 1000.0,
            "outflows": None,
            "net_cash_flow": 200.0,
            "beginning_balance": True,
            "ending_balance": 500.0,
        }
        results = _by_id(run_annual_audit_checks(row))
        self.assertEqual(list(results.keys()), ["non_negative_balances"])
        self.assertEqual(results["non_negative_balances"].status, "pass")

    def test_negative_or_non_finite_tolerance_raises(self) -> None:
        with self.assertRaises(ValueError):
            run_annual_audit_checks({}, tolerance=-0.01)
        with self.assertRaises(ValueError):
            run_annual_audit_checks({}, tolerance=math.nan)
        with self.assertRaises(ValueError):
            run_annual_audit_checks({}, tolerance=math.inf)

    def test_all_identities_pass_when_balanced(self) -> None:
        row = {
            "inflows": 120_000.0,
            "outflows": 90_000.0,
            "net_cash_flow": 30_000.0,
            "beginning_balance": 500_000.0,
            "contributions": 20_000.0,
            "growth": 35_000.0,
            "withdrawals": 10_000.0,
            "ending_balance": 545_000.0,
            "taxable_balance": 145_000.0,
            "traditional_balance": 250_000.0,
            "roth_balance": 150_000.0,
            "federal_tax": 12_000.0,
            "state_tax": 4_000.0,
            "fica_tax": 5_000.0,
            "total_tax": 21_000.0,
            "tax_withheld": 20_500.0,
            "tax_due": 500.0,
            "tax_refund": 0.0,
        }
        results = run_annual_audit_checks(row, tolerance=1.0)
        self.assertEqual(len(results), 5)
        self.assertTrue(all(r.status == "pass" for r in results))
        self.assertEqual(
            summarize_audit_checks(results),
            {"passed": 5, "warned": 0, "failed": 0, "skipped": 0},
        )

    def test_net_cash_flow_warn_and_fail(self) -> None:
        warn_row = {"inflows": 1000.0, "outflows": 600.0, "net_cash_flow": 405.0}
        warn_res = _by_id(run_annual_audit_checks(warn_row, tolerance=1.0))["net_cash_flow"]
        self.assertEqual(warn_res.status, "warn")
        self.assertAlmostEqual(warn_res.delta or 0.0, 5.0)

        fail_row = {"inflows": 1000.0, "outflows": 600.0, "net_cash_flow": 450.0}
        fail_res = _by_id(run_annual_audit_checks(fail_row, tolerance=1.0))["net_cash_flow"]
        self.assertEqual(fail_res.status, "fail")
        self.assertAlmostEqual(fail_res.delta or 0.0, 50.0)

    def test_zero_tolerance_fails_immediately_on_nonzero_delta(self) -> None:
        row = {"inflows": 100.0, "outflows": 40.0, "net_cash_flow": 60.5}
        res = _by_id(run_annual_audit_checks(row, tolerance=0.0))["net_cash_flow"]
        self.assertEqual(res.status, "fail")
        self.assertAlmostEqual(res.delta or 0.0, 0.5)

    def test_ending_balance_reconciliation_detects_drift(self) -> None:
        row = {
            "beginning_balance": 100_000.0,
            "contributions": 10_000.0,
            "growth": 5_000.0,
            "withdrawals": 2_000.0,
            "ending_balance": 112_900.0,
        }
        results = _by_id(run_annual_audit_checks(row, tolerance=1.0))
        recon = results["ending_balance_reconciliation"]
        self.assertEqual(recon.status, "fail")
        self.assertAlmostEqual(recon.delta or 0.0, -100.0)
        self.assertEqual(results["non_negative_balances"].status, "pass")

    def test_non_negative_balances_warn_and_fail(self) -> None:
        warn_res = _by_id(run_annual_audit_checks({"cash_balance": -0.5}, tolerance=1.0))
        self.assertEqual(warn_res["non_negative_balances"].status, "warn")
        self.assertAlmostEqual(warn_res["non_negative_balances"].delta or 0.0, -0.5)

        fail_res = _by_id(
            run_annual_audit_checks(
                {"taxable_balance": -250.0, "roth_balance": 1000.0},
                tolerance=1.0,
            )
        )
        self.assertEqual(fail_res["non_negative_balances"].status, "fail")
        self.assertAlmostEqual(fail_res["non_negative_balances"].delta or 0.0, -250.0)
        self.assertIn("taxable_balance", fail_res["non_negative_balances"].note)

    def test_tax_component_sum_and_withholding_consistency(self) -> None:
        row = {
            "federal_tax": 10_000.0,
            "state_tax": 3_000.0,
            "fica_tax": 2_000.0,
            "total_tax": 15_000.0,
            "tax_withheld": 16_000.0,
            "tax_due": 0.0,
            "tax_refund": 1_000.0,
        }
        results = _by_id(run_annual_audit_checks(row, tolerance=1.0))
        self.assertEqual(results["tax_component_sum"].status, "pass")
        self.assertEqual(results["tax_withholding_consistency"].status, "pass")

        bad_row = dict(row, tax_refund=800.0)
        bad_results = _by_id(run_annual_audit_checks(bad_row, tolerance=1.0))
        self.assertEqual(bad_results["tax_withholding_consistency"].status, "fail")
        self.assertAlmostEqual(bad_results["tax_withholding_consistency"].delta or 0.0, -200.0)

    def test_non_finite_values_fail_cleanly(self) -> None:
        row = {"inflows": math.nan, "outflows": 10.0, "net_cash_flow": 5.0}
        res = _by_id(run_annual_audit_checks(row))["net_cash_flow"]
        self.assertEqual(res.status, "fail")
        self.assertIsNone(res.delta)

        bal_res = _by_id(run_annual_audit_checks({"ending_balance": math.inf}))
        self.assertEqual(bal_res["non_negative_balances"].status, "fail")
        self.assertIsNone(bal_res["non_negative_balances"].delta)

    def test_summarize_counts_all_statuses_and_rejects_invalid(self) -> None:
        results = [
            CheckResult(id="a", label="A", status="pass", delta=0.0),
            CheckResult(id="b", label="B", status="warn", delta=2.0),
            CheckResult(id="c", label="C", status="fail", delta=50.0),
            CheckResult(id="d", label="D", status="skip", delta=None),
        ]
        self.assertEqual(
            summarize_audit_checks(results),
            {"passed": 1, "warned": 1, "failed": 1, "skipped": 1},
        )
        with self.assertRaises(ValueError):
            summarize_audit_checks(
                [CheckResult(id="x", label="X", status="unknown")]  # type: ignore[arg-type]
            )


if __name__ == "__main__":
    unittest.main()
