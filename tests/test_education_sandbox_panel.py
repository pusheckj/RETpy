"""Education Mode sandbox panel: edit/save/reset/compare + dashboard hook."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.sandbox import Sandbox  # noqa: E402
from education.sandbox_panel import (  # noqa: E402
    apply_panel_values,
    changed_inputs,
    comparison_rows,
    format_value,
)


def test_format_value_words_and_units():
    assert format_value("annual_expenses", 75_000) == "$75,000"
    assert format_value("stock_alloc", 0.6) == "60%"
    assert format_value("accounts", []) == "0 accounts, $0 total"
    assert format_value("accounts", [{"balance": 10}, {"balance": 5}]) == \
        "2 accounts, $15 total"
    assert format_value("pension", None) == "—"


def test_apply_panel_values_validates_and_reports_changes():
    sandbox = Sandbox.from_profile({"annual_expenses": 80_000})
    changed = apply_panel_values(
        sandbox, {"annual_expenses": 90_000, "stock_alloc": 0.5})
    assert changed == ["annual_expenses", "stock_alloc"]
    assert sandbox.get("annual_expenses") == 90_000
    assert apply_panel_values(sandbox, {"annual_expenses": 90_000}) == []
    for bad in ({"annual_expenses": -1}, {"stock_alloc": 1.5},
                {"pension": float("inf")}, {"accounts": []},
                {"pension": "lots"}):
        with pytest.raises(ValueError):
            apply_panel_values(sandbox, bad)
    assert sandbox.get("annual_expenses") == 90_000  # rejects wrote nothing new


def test_comparison_rows_side_by_side():
    sandbox = Sandbox.from_profile({"annual_expenses": 75_000})
    sandbox.save_scenario("base")
    sandbox.set("annual_expenses", 90_000)
    sandbox.save_scenario("spend more")
    rows = comparison_rows(sandbox, ["base", "spend more", "missing"])
    expenses = next(r for r in rows if r["Input"] == "Yearly expenses")
    assert expenses == {"Input": "Yearly expenses",
                        "Current practice": "$90,000",
                        "base": "$75,000", "spend more": "$90,000"}
    assert {r["Input"] for r in rows} >= {"Share in stocks", "Accounts listed"}
    no_current = comparison_rows(sandbox, ["base"], include_current=False)
    assert "Current practice" not in no_current[0]


def test_changed_inputs_against_current_and_scenario():
    sandbox = Sandbox.from_profile({"annual_expenses": 75_000})
    sandbox.save_scenario("base")
    sandbox.set("annual_expenses", 90_000)
    sandbox.set("stock_alloc", 0.4)
    sandbox.save_scenario("bolder")
    assert changed_inputs(sandbox, "base") == \
        ["Yearly expenses", "Share in stocks"]
    assert changed_inputs(sandbox, "bolder") == []
    assert changed_inputs(sandbox, "base", "bolder") == \
        ["Yearly expenses", "Share in stocks"]
    with pytest.raises(ValueError):
        changed_inputs(sandbox, "missing")


def _panel_app():
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.sandbox_panel import render_sandbox_panel
render_sandbox_panel()
"""
    return AppTest.from_string(script).run(timeout=60)


def _by_label(elements, label):
    return next(e for e in elements if e.label == label)


def test_panel_save_compare_reset_flow():
    at = _panel_app()
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Nothing in this practice area" in text
    assert "No saved versions yet" in " ".join(c.value for c in at.caption)

    # Save the seeded numbers as "base".
    _by_label(at.text_input, "Name for this version").set_value("base").run()
    _by_label(at.button, "Save scenario").click().run()
    assert not at.exception, at.exception
    sandbox = at.session_state["education_sandbox"]
    assert sandbox.scenario_names() == ["base"]
    assert sandbox.get("annual_expenses") == 75_000

    # Edit expenses, compare table + difference sentence appear.
    _by_label(at.number_input, "Yearly expenses").set_value(90_000.0).run()
    assert not at.exception, at.exception
    assert sandbox.get("annual_expenses") == 90_000
    assert at.table, "comparison table should render once a scenario exists"
    text = " ".join(m.value for m in at.markdown)
    assert "differs from your current practice numbers in: Yearly expenses" in text

    # Reset restores the seed and the widget shows it.
    _by_label(at.button, "Reset to original numbers").click().run()
    assert not at.exception, at.exception
    assert sandbox.get("annual_expenses") == 75_000
    assert _by_label(at.number_input, "Yearly expenses").value == 75_000

    # Load after another edit also restores; delete removes the scenario.
    _by_label(at.number_input, "Yearly expenses").set_value(60_000.0).run()
    _by_label(at.button, "Load").click().run()
    assert sandbox.get("annual_expenses") == 75_000
    _by_label(at.button, "Delete").click().run()
    assert not at.exception, at.exception
    assert sandbox.scenario_names() == []


def test_panel_save_requires_a_name():
    at = _panel_app()
    _by_label(at.button, "Save scenario").click().run()
    assert not at.exception, at.exception
    assert at.session_state["education_sandbox"].scenario_names() == []
    assert "Give the version a name first" in " ".join(
        w.value for w in at.warning)


def test_dashboard_surfaces_practice_area():
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
render_dashboard([])
"""
    at = AppTest.from_string(script).run(timeout=60)
    assert not at.exception, at.exception
    assert "Practice with scenarios" in [s.value for s in at.subheader]
    assert "Open the practice area" in [t.label for t in at.toggle]
    # Lazy: sandbox only builds once opened (perf: collapsed expander
    # bodies still execute every rerun).
    assert "education_sandbox" not in at.session_state
    at.toggle[0].set_value(True).run(timeout=60)
    assert "education_sandbox" in at.session_state
