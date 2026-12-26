"""Every lesson has a live interactive element; calculators are sane."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.content_mvp import MODULES as MODULES_1
from education.content_mvp2 import MODULES as MODULES_2
from education.interactive import COMPUTE, compute
from education.lesson_view import LESSON_EXERCISES

LESSONS = [lesson for module in MODULES_1 + MODULES_2
           for lesson in module["lessons"]]


def test_every_lesson_is_interactive():
    for lesson in LESSONS:
        assert lesson["id"] in LESSON_EXERCISES or lesson["id"] in COMPUTE, \
            lesson["id"]


def test_calculators_run_on_content_defaults():
    for lesson in LESSONS:
        if lesson["id"] not in COMPUTE:
            continue
        values = {i["name"]: i["default"]
                  for i in lesson["experiment"]["inputs"]}
        result = compute(lesson["id"], values)
        assert result["metrics"] and result["note"]
        assert all(isinstance(v, str) and v for _, v in result["metrics"])


def test_known_values():
    r = compute("net-worth-balance-sheet",
                {"home_value": 500000, "investable_assets": 700000,
                 "cash_savings": 50000, "total_debts": 210000})
    assert r["metrics"][0] == ("Net worth", "$1,040,000")
    r = compute("required-minimum-distributions",
                {"traditional_balance": 530000, "age": 73})
    assert r["metrics"][0][1] == "$20,000"  # 530k / 26.5
    r = compute("claiming-early-versus-late",
                {"full_benefit_monthly": 2000, "claiming_age": 62,
                 "life_expectancy_age": 90, "annual_spending": 70000})
    assert r["metrics"][0][1] == "$16,800"  # 70% of $24k


def test_inputs_change_results():
    base = {"balance": 500000, "years": 25, "gross_return": 6,
            "expense_ratio": 0.1}
    low = compute("funds-etfs-index-fees", base)
    high = compute("funds-etfs-index-fees", {**base, "expense_ratio": 1.0})
    assert low["metrics"][2][1] == "$0"
    assert high["metrics"][2][1] != "$0"
