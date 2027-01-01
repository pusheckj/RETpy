"""Auditable, read-only Form 1040 summary formatter.

Maps already-computed simulation fields from a single year row into structured
Form 1040 summary lines and formats them as read-only Markdown. This module
performs zero tax calculations: it applies no brackets, rates, thresholds, or
deduction rules and never fabricates missing or unmodeled amounts.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

MASKED_AMOUNT = "****"

# (line_id, label, candidate_keys_in_priority_order)
_FORM1040_LINE_SPECS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("1a", "Wages, salaries, tips", ("wages", "earned_income", "salary")),
    ("2b", "Taxable interest", ("taxable_interest", "interest_income")),
    ("3b", "Ordinary dividends", ("ordinary_dividends", "dividend_income", "dividends")),
    (
        "4b",
        "Taxable IRA distributions",
        ("taxable_ira_distributions", "ira_distributions", "rmd_income", "rmd"),
    ),
    (
        "5b",
        "Taxable pensions and annuities",
        ("taxable_pensions", "pension_income", "pension"),
    ),
    (
        "6b",
        "Taxable Social Security benefits",
        ("taxable_social_security", "ss_taxable", "taxable_ss"),
    ),
    (
        "7",
        "Capital gain or (loss)",
        ("capital_gains", "capital_gain", "net_capital_gain", "ltcg"),
    ),
    (
        "8",
        "Other income (e.g. conversions)",
        ("other_income", "roth_conversion_income", "roth_conversion"),
    ),
    ("9", "Total income", ("total_income", "gross_income")),
    ("10", "Adjustments to income", ("adjustments", "adjustments_to_income")),
    ("11", "Adjusted gross income (AGI)", ("agi", "adjusted_gross_income")),
    (
        "12",
        "Standard or itemized deduction",
        ("deduction", "standard_deduction", "itemized_deduction"),
    ),
    ("13", "Qualified business income deduction", ("qbi_deduction",)),
    ("15", "Taxable income", ("taxable_income",)),
    (
        "16",
        "Tax (before credits)",
        ("federal_tax_before_credits", "tax_before_credits", "income_tax", "tax"),
    ),
    (
        "19",
        "Child tax credit or other dependents",
        ("child_tax_credit", "ctc"),
    ),
    (
        "20",
        "Other nonrefundable credits",
        ("other_credits", "tax_credits", "credits"),
    ),
    ("24", "Total tax", ("total_tax", "federal_tax", "federal_income_tax")),
    ("25d", "Federal income tax withheld", ("tax_withheld", "withholding")),
    ("33", "Total payments", ("total_payments",)),
)


@dataclass(frozen=True)
class Form1040Line:
    """Single auditable row in a read-only Form 1040 summary.

    Attributes:
        line: Form 1040 line identifier (for example, ``"1a"`` or ``"11"``).
        label: Human-readable line description.
        amount: Pre-computed dollar amount copied directly from the caller's
            mapping, or ``None`` when masked or unavailable.
        source_note: Short audit note naming the source field (and masking or
            tax-year context) without inventing calculations.
    """

    line: str
    label: str
    amount: float | None
    source_note: str


def _coerce_finite_float(value: Any) -> float | None:
    """Return a finite float if ``value`` is a real number, else ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    return None


def _format_amount(amount: float | None, *, hide_amounts: bool) -> str:
    """Format a dollar amount for display, masking raw values when hidden."""
    if hide_amounts:
        return MASKED_AMOUNT
    if amount is None:
        return "Not modeled"
    if amount < 0:
        return f"-${abs(amount):,.2f}"
    return f"${amount:,.2f}"


def _escape_md_cell(text: str) -> str:
    """Escape pipe characters so Markdown table cells stay aligned."""
    return text.replace("|", "\\|")


def build_form1040_summary(
    year_row: Mapping[str, Any],
    *,
    tax_year: int | None = None,
    hide_amounts: bool = False,
) -> list[Form1040Line]:
    """Map already-computed ``year_row`` fields to auditable Form 1040 lines.

    Only fields present with finite numeric values in ``year_row`` are emitted;
    missing or unmodeled fields are omitted rather than estimated or zero-filled.

    Args:
        year_row: Mapping of simulation output keys to pre-computed values.
        tax_year: Optional tax year label recorded in each line's source note.
        hide_amounts: When ``True``, omit raw numeric amounts (set ``amount``
            to ``None``) so callers never leak financial values.

    Returns:
        Ordered list of :class:`Form1040Line` entries for present fields.
    """
    if not isinstance(year_row, Mapping):
        raise TypeError("year_row must be a mapping")

    year_suffix = f" (tax year {tax_year})" if tax_year is not None else ""
    summary_lines: list[Form1040Line] = []

    for line_id, label, candidate_keys in _FORM1040_LINE_SPECS:
        matched_key: str | None = None
        matched_amount: float | None = None
        for key in candidate_keys:
            if key not in year_row:
                continue
            numeric = _coerce_finite_float(year_row[key])
            if numeric is not None:
                matched_key = key
                matched_amount = numeric
                break

        if matched_key is None or matched_amount is None:
            continue

        note = f"Mapped from `{matched_key}`{year_suffix}; read-only."
        if hide_amounts:
            note = f"Mapped from `{matched_key}`{year_suffix}; amount masked."

        summary_lines.append(
            Form1040Line(
                line=line_id,
                label=label,
                amount=None if hide_amounts else matched_amount,
                source_note=note,
            )
        )

    return summary_lines


def format_form1040_markdown(
    lines: Sequence[Form1040Line],
    *,
    tax_year: int | None = None,
    hide_amounts: bool = False,
) -> str:
    """Render Form 1040 summary lines as a read-only Markdown table.

    Args:
        lines: Sequence of :class:`Form1040Line` rows to display.
        tax_year: Optional tax year included in the section heading.
        hide_amounts: When ``True``, mask every displayed amount regardless of
            whether ``line.amount`` is populated.

    Returns:
        Markdown string suitable for display or read-only export.
    """
    heading = (
        f"### Form 1040 Summary (Tax Year {tax_year}) — Read-Only"
        if tax_year is not None
        else "### Form 1040 Summary — Read-Only"
    )
    disclaimer = (
        "Read-only display of pre-computed fields. Missing or unmodeled lines "
        "are omitted and are never calculated or fabricated."
    )

    if not lines:
        parts = [
            heading,
            "",
            disclaimer,
            "",
            "_No mappable Form 1040 fields were present in this year row._",
        ]
        return "\n".join(parts)

    table_rows = [
        heading,
        "",
        disclaimer,
        "",
        "| Line | Description | Amount | Source note |",
        "| --- | --- | ---: | --- |",
    ]
    for entry in lines:
        amount_text = _format_amount(entry.amount, hide_amounts=hide_amounts)
        line_text = _escape_md_cell(entry.line)
        label_text = _escape_md_cell(entry.label)
        note_text = _escape_md_cell(entry.source_note)
        table_rows.append(
            f"| {line_text} | {label_text} | {amount_text} | {note_text} |"
        )

    return "\n".join(table_rows)


__all__ = [
    "MASKED_AMOUNT",
    "Form1040Line",
    "build_form1040_summary",
    "format_form1040_markdown",
]
