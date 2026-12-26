import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from education.challenge import CLAIM_FACTOR, HOUSEHOLD, simulate  # noqa: E402


def test_default_runs_30_years_with_events():
    r = simulate()
    assert len(r["rows"]) == 30
    assert r["rows"][0]["age"] == 65 and r["rows"][-1]["age"] == 94
    assert any(row["event"] == "Market fall" for row in r["rows"])
    assert r["ss_annual"] == round(HOUSEHOLD["pia"] * CLAIM_FACTOR[67])


def test_decisions_change_outcomes():
    late = simulate({"claim_age": 70})
    early = simulate({"claim_age": 62})
    assert late["ss_annual"] > early["ss_annual"]
    frugal = simulate({"spending": 50_000})
    lavish = simulate({"spending": 110_000})
    assert frugal["ending_balance"] > lavish["ending_balance"]
    trim = simulate({"crash_response": "trim"})
    more = simulate({"crash_response": "spend_more"})
    assert trim["ending_balance"] > more["ending_balance"]


def test_deterministic_and_isolated_inputs():
    d = {"spending": 80_000}
    assert simulate(d) == simulate(d)
    assert d == {"spending": 80_000}  # caller dict untouched
    assert "Fictional" in simulate()["assumptions"]
