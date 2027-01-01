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

def test_assemble_primary_aggregates_outcome_counts() -> None:
    from ui.utils.sim_runner import _assemble_primary_from_chunks

    chunks = [
        {
            "age": 60,
            "n": 2,
            "successes": 2,
            "finals": [100.0, 200.0],
            "cuts_by_run": [[], [[150.0, 0]]],
            "outcome_counts": {"full_success": 1, "reduced_success": 1, "depleted": 0},
        },
        {
            "age": 60,
            "n": 2,
            "successes": 1,
            "finals": [50.0, 0.0],
            "cuts_by_run": [[], [[300.0, 1]]],
            "outcome_counts": {"full_success": 1, "reduced_success": 0, "depleted": 1},
        },
    ]
    res = _assemble_primary_from_chunks(60, chunks)
    split = res["outcome_split"]
    assert split is not None
    assert split["n"] == 4
    assert split["full_success"] == 2
    assert split["reduced_success"] == 1
    assert split["depleted"] == 1
    assert split["success_rate"] == 0.75


def test_assemble_primary_skips_split_when_chunk_missing_counts() -> None:
    from ui.utils.sim_runner import _assemble_primary_from_chunks

    chunks = [
        {
            "age": 60,
            "n": 1,
            "successes": 1,
            "finals": [100.0],
            "cuts_by_run": [[]],
        }
    ]
    res = _assemble_primary_from_chunks(60, chunks)
    assert res["outcome_split"] is None
