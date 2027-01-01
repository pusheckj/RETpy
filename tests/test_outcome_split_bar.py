"""Unit tests for ui/components/outcome_split_bar.py."""

from __future__ import annotations

import math
import pathlib
import re
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ui.components.outcome_split_bar import (  # noqa: E402
    build_outcome_split_html,
    normalize_outcome_split,
    render_outcome_split_bar,
)


def _extract_aria_label(markup: str) -> str:
    match = re.search(r'role="img"\s+aria-label="([^"]*)"', markup)
    assert match is not None, "Expected role='img' with aria-label in output HTML"
    return match.group(1)


class _FakeStreamlit:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    def markdown(self, body: str, *, unsafe_allow_html: bool = False) -> None:
        self.calls.append((body, unsafe_allow_html))


def test_normalize_exact_sum_and_proportions() -> None:
    shares = normalize_outcome_split(70.0, 20.0, 10.0)
    assert shares == (70.0, 20.0, 10.0)
    assert math.isclose(sum(shares), 100.0, abs_tol=1e-9)


def test_normalize_rounding_thirds_sums_to_100() -> None:
    shares = normalize_outcome_split(1.0, 1.0, 1.0)
    assert all(val >= 0.0 for val in shares)
    assert round(sum(shares), 1) == 100.0
    assert shares == (33.4, 33.3, 33.3)


def test_normalize_arbitrary_scale() -> None:
    shares = normalize_outcome_split(150.0, 30.0, 20.0)
    assert shares == (75.0, 15.0, 10.0)
    assert math.isclose(sum(shares), 100.0, abs_tol=1e-9)


def test_normalize_zero_and_negative_edge_cases() -> None:
    assert normalize_outcome_split(0.0, 0.0, 0.0) == (0.0, 0.0, 0.0)
    assert normalize_outcome_split(-10.0, -5.0, -1.0) == (0.0, 0.0, 0.0)
    assert normalize_outcome_split(-10.0, 60.0, 40.0) == (0.0, 60.0, 40.0)


@pytest.mark.parametrize(
    "bad_val",
    [float("nan"), float("inf"), float("-inf"), None, True, False, "invalid"],
)
def test_normalize_non_finite_and_invalid_inputs(bad_val: object) -> None:
    result = normalize_outcome_split(bad_val, 50.0, 50.0)  # type: ignore[arg-type]
    assert result == (0.0, 50.0, 50.0)


def test_build_html_aria_label_and_legend() -> None:
    markup = build_outcome_split_html(72.0, 18.0, 10.0, title="Plan outcomes")
    aria = _extract_aria_label(markup)
    assert "Plan outcomes" in aria
    assert "Full spending 72.0%" in aria
    assert "Reduced spending 18.0%" in aria
    assert "Depleted 10.0%" in aria
    assert "Full spending" in markup
    assert "Reduced spending" in markup
    assert "Depleted" in markup
    # Small segment (10.0% < 14.0%) omits inline bar text to avoid clipping.
    assert '<span aria-hidden="true">10.0%</span>' not in markup
    assert '<span aria-hidden="true">72.0%</span>' in markup
    assert '<span aria-hidden="true">18.0%</span>' in markup


def test_build_html_empty_state() -> None:
    markup = build_outcome_split_html(0.0, 0.0, 0.0, title="Empty run")
    aria = _extract_aria_label(markup)
    assert "no outcome data available" in aria.lower()
    assert "No outcome data available" in markup


def test_build_html_escapes_title_and_quotes() -> None:
    malicious = '<script>alert("xss")</script> & \'test\''
    markup = build_outcome_split_html(50.0, 30.0, 20.0, title=malicious)
    assert "<script>" not in markup
    assert "&lt;script&gt;" in markup
    assert "&amp;" in markup
    assert "&quot;xss&quot;" in markup


def test_build_html_no_dollar_amounts_and_uses_theme_vars() -> None:
    markup = build_outcome_split_html(60.0, 25.0, 15.0)
    assert "$" not in markup
    assert "var(--mc-tile" in markup
    assert "var(--mc-ink" in markup
    assert "var(--mc-muted" in markup
    assert "var(--mc-teal-strong" in markup
    assert "prefers-reduced-motion" in markup
    assert "@media (max-width: 480px)" in markup


def test_module_does_not_import_streamlit_eagerly() -> None:
    src = (REPO_ROOT / "ui" / "components" / "outcome_split_bar.py").read_text(encoding="utf-8")
    top_level = src.split("def render_outcome_split_bar", maxsplit=1)[0]
    assert "import streamlit" not in top_level


def test_render_outcome_split_bar_uses_markdown_unsafe_html() -> None:
    fake_st = _FakeStreamlit()
    markup = render_outcome_split_bar(60.0, 25.0, 15.0, title="Test", st_module=fake_st)
    assert len(fake_st.calls) == 1
    body, unsafe = fake_st.calls[0]
    assert unsafe is True
    assert body == markup
    assert 'role="img"' in body


def test_source_and_test_lines_at_most_100_chars() -> None:
    for rel in (
        "ui/components/outcome_split_bar.py",
        "tests/test_outcome_split_bar.py",
    ):
        path = REPO_ROOT / rel
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            assert len(line) <= 100, f"{rel}:{line_no} exceeds 100 chars ({len(line)})"
