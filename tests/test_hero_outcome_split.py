"""Regression tests for hero_metric 3-way outcome split bar wiring."""

from __future__ import annotations

from ui.components.hero_metric import _render_outcome_split


class _FakeSt:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    def markdown(self, body: str, unsafe_allow_html: bool = False) -> None:
        self.calls.append((body, unsafe_allow_html))


def test_render_outcome_split_renders_percentages_only() -> None:
    st = _FakeSt()
    primary = {
        "outcome_split": {
            "n": 100,
            "full_success_rate": 0.6,
            "reduced_success_rate": 0.25,
            "depleted_rate": 0.15,
        }
    }
    _render_outcome_split(st, primary)
    assert len(st.calls) == 1
    html, unsafe = st.calls[0]
    assert unsafe is True
    assert "60.0%" in html
    assert "25.0%" in html
    assert "15.0%" in html
    assert "$" not in html


def test_render_outcome_split_skips_when_missing_or_empty() -> None:
    for primary in ({}, {"outcome_split": None}, {"outcome_split": {"n": 0}}):
        st = _FakeSt()
        _render_outcome_split(st, primary)
        assert st.calls == []
