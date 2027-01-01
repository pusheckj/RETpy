"""Unit tests for retirement_sim.form1040_summary."""

from __future__ import annotations

import pathlib
import unittest

from retirement_sim.form1040_summary import (
    MASKED_AMOUNT,
    Form1040Line,
    build_form1040_summary,
    format_form1040_markdown,
)


class TestForm1040Summary(unittest.TestCase):
    """Tests for building and formatting auditable Form 1040 summaries."""

    def test_maps_present_fields_without_fabricating_missing(self) -> None:
        year_row = {
            "wages": 80000,
            "taxable_interest": 1250.5,
            "agi": 81250.5,
            "standard_deduction": 15000,
            "taxable_income": 66250.5,
            "federal_tax": 9500.0,
        }

        lines = build_form1040_summary(year_row, tax_year=2026)
        by_line = {entry.line: entry for entry in lines}

        self.assertEqual(
            list(by_line.keys()),
            ["1a", "2b", "11", "12", "15", "24"],
        )
        self.assertEqual(by_line["1a"].amount, 80000.0)
        self.assertEqual(by_line["2b"].amount, 1250.5)
        self.assertEqual(by_line["11"].amount, 81250.5)
        self.assertEqual(by_line["12"].amount, 15000.0)
        self.assertEqual(by_line["15"].amount, 66250.5)
        self.assertEqual(by_line["24"].amount, 9500.0)
        self.assertIn("`wages`", by_line["1a"].source_note)
        self.assertIn("tax year 2026", by_line["1a"].source_note)

    def test_missing_none_bool_and_non_finite_fields_omitted(self) -> None:
        year_row = {
            "wages": None,
            "taxable_interest": True,
            "ordinary_dividends": float("nan"),
            "capital_gains": float("inf"),
            "other_income": "not-a-number",
            "agi": 42000,
        }

        lines = build_form1040_summary(year_row)

        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].line, "11")
        self.assertEqual(lines[0].amount, 42000.0)

    def test_empty_year_row_returns_empty_summary_and_markdown_note(self) -> None:
        lines = build_form1040_summary({})
        self.assertEqual(lines, [])

        md = format_form1040_markdown(lines, tax_year=2026)
        self.assertIn("Tax Year 2026", md)
        self.assertIn("No mappable Form 1040 fields", md)
        self.assertIn("never calculated or fabricated", md)

    def test_hide_amounts_masks_values_in_builder_and_markdown(self) -> None:
        year_row = {
            "wages": 123456.78,
            "agi": 123456.78,
            "total_tax": 18765.43,
        }

        masked_lines = build_form1040_summary(
            year_row, tax_year=2026, hide_amounts=True
        )
        self.assertEqual(len(masked_lines), 3)
        for entry in masked_lines:
            self.assertIsNone(entry.amount)
            self.assertIn("amount masked", entry.source_note)
            self.assertNotIn("123456", entry.source_note)
            self.assertNotIn("18765", entry.source_note)

        md_from_masked = format_form1040_markdown(
            masked_lines, tax_year=2026, hide_amounts=True
        )
        self.assertIn(MASKED_AMOUNT, md_from_masked)
        self.assertNotIn("123,456.78", md_from_masked)
        self.assertNotIn("18,765.43", md_from_masked)

        # Even when given unmasked Form1040Line objects, hide_amounts masks output.
        unmasked_lines = [
            Form1040Line("1a", "Wages, salaries, tips", 98765.0, "Mapped from `wages`.")
        ]
        md_forced_mask = format_form1040_markdown(unmasked_lines, hide_amounts=True)
        self.assertIn(MASKED_AMOUNT, md_forced_mask)
        self.assertNotIn("98,765", md_forced_mask)

    def test_markdown_formatting_and_tax_year_header(self) -> None:
        lines = build_form1040_summary(
            {"wages": 50000, "capital_gains": -3000.25}, tax_year=2026
        )
        md_with_year = format_form1040_markdown(lines, tax_year=2026)
        self.assertTrue(
            md_with_year.startswith("### Form 1040 Summary (Tax Year 2026)")
        )
        self.assertIn("| Line | Description | Amount | Source note |", md_with_year)
        self.assertIn("$50,000.00", md_with_year)
        self.assertIn("-$3,000.25", md_with_year)

        md_without_year = format_form1040_markdown(lines)
        self.assertTrue(md_without_year.startswith("### Form 1040 Summary — Read-Only"))

    def test_rejects_non_mapping_year_row(self) -> None:
        with self.assertRaises(TypeError):
            build_form1040_summary(["not", "a", "dict"])  # type: ignore[arg-type]

    def test_source_and_test_files_respect_line_length_limit(self) -> None:
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        targets = [
            repo_root / "retirement_sim" / "form1040_summary.py",
            pathlib.Path(__file__).resolve(),
        ]
        for path in targets:
            for line_no, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertLessEqual(
                    len(text),
                    100,
                    f"{path.name}:{line_no} exceeds 100 characters ({len(text)})",
                )


if __name__ == "__main__":
    unittest.main()
