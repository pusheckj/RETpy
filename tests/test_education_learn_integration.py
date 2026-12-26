"""Learn rebuild integration: flagship tools in the topic template,
seeding in both entry orders, and isolation from the saved plan."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

OVERRIDES = {
    "YOUR_401K": 400_000, "YOUR_ROTH_IRA": 200_000,
    "YOUR_BROKERAGE": 150_000, "YOUR_CASH": 50_000,
    "HOME_VALUE": 600_000, "MORTGAGE_BALANCE": 200_000,
    "YOUR_SS_MONTHLY_FRA": 2_500, "YOUR_PENSION_MONTHLY": 1_000,
    "CURRENT_ANNUAL_EXPENSES": 72_000, "STOCK_ALLOCATION": 0.7,
    "EXPECTED_INFLATION": 0.03, "YOUR_AGE": 67, "PLAN_UNTIL_AGE": 95,
}

SCRIPT = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
render_dashboard()
"""


def _run(at):
    at.run(timeout=180)
    assert not at.exception, at.exception
    return {w.key: w for w in at.number_input}


def test_topic8_renders_stress_tester_and_plan_untouched():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(SCRIPT)
    at.session_state["user_overrides"] = copy.deepcopy(OVERRIDES)
    at.session_state["education-subject"] = "Investing"
    at.session_state["education-topic"] = "8. Sequence-of-returns risk"
    by_key = _run(at)
    # Stress Tester seeded from entered values (800k investable).
    assert by_key["stress-balance"].value == 800_000
    assert at.session_state["user_overrides"] == OVERRIDES
    text = " ".join(m.value for m in at.markdown)
    assert "Sequence-of-returns" in text or at.header


def test_flagship_seeding_both_entry_orders():
    from streamlit.testing.v1 import AppTest

    # Profile first: overview inputs start from entered values.
    at = AppTest.from_string(SCRIPT)
    at.session_state["user_overrides"] = copy.deepcopy(OVERRIDES)
    by_key = _run(at)
    assert by_key["income-overview-traditional"].value == 400_000
    assert by_key["income-overview-home_value"].value == 600_000

    # Learn first (generic), then profile loads: unedited inputs reseed,
    # an edited input keeps the visitor's value, plan never changes.
    at = AppTest.from_string(SCRIPT)
    by_key = _run(at)
    generic = by_key["income-overview-traditional"].value
    assert generic != 400_000
    by_key["income-overview-cash"].set_value(12_345)
    at.session_state["user_overrides"] = copy.deepcopy(OVERRIDES)
    by_key = _run(at)
    assert by_key["income-overview-traditional"].value == 400_000
    assert by_key["income-overview-cash"].value == 12_345
    assert at.session_state["user_overrides"] == OVERRIDES


def test_all_five_tools_registered_and_topics_covered():
    from education.dashboard import _register_flagship_tools
    from education.topics import TOPICS, tool_renderer

    _register_flagship_tools()
    for topic in TOPICS:
        assert tool_renderer(topic.tool_id) is not None, topic.id
