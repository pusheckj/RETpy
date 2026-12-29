"""Education Mode UX: progress math, lesson structure, explanations, render."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.dashboard import (
    ACCESSIBILITY_CSS,
    empty_progress,
    module_progress,
    next_lesson,
    overall_progress,
    progress_sentence,
    search_glossary,
)
from education.explain import EXPLANATIONS, get_explanation
from education.lesson_view import check_answer, lesson_sections, summary_lines

MODULES = [
    {"id": "m1", "number": 1, "title": "Money", "lessons": [
        {"id": "l1", "title": "Net worth", "minutes": 7},
        {"id": "l2", "title": "Cash flow", "minutes": 6},
    ]},
    {"id": "m2", "number": 2, "title": "Income", "lessons": [
        {"id": "l3", "title": "Sources", "minutes": 8},
    ]},
]


def test_progress_math_and_next_lesson():
    progress = empty_progress()
    assert overall_progress(MODULES, progress) == (0, 3, 0.0)
    assert next_lesson(MODULES, progress)[1]["id"] == "l1"
    progress["completed_lessons"] = ["l1", "l3"]
    assert module_progress(MODULES[0], progress) == (1, 2)
    done, total, frac = overall_progress(MODULES, progress)
    assert (done, total) == (2, 3) and abs(frac - 2 / 3) < 1e-9
    assert next_lesson(MODULES, progress)[1]["id"] == "l2"
    progress["completed_lessons"] = ["l1", "l2", "l3"]
    assert next_lesson(MODULES, progress) is None
    assert "All 3 lessons complete" in progress_sentence(MODULES, progress)


def test_progress_sentence_words_not_color():
    assert "no required order" in progress_sentence(MODULES, empty_progress())
    p = {"completed_lessons": ["l1"]}
    assert "1 of 3 lessons (33%)" in progress_sentence(MODULES, p)


def test_lesson_sections_follow_teaching_order():
    lesson = {"summary": "s", "concept": "c", "example": "e", "title": "T"}
    assert [k for k, _, _ in lesson_sections(lesson)] == ["concept", "example", "summary"]
    assert lesson_sections({}) == []


def test_check_answer_feedback_explains_both_ways():
    check = {"options": ["a", "b"], "correct_index": 1, "explanation": "Because b."}
    assert check_answer(check, 1) == (True, "Correct. Because b.")
    assert check_answer(check, 0) == (False, "Not quite. Because b.")
    try:
        check_answer(check, 5)
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-range choice must raise")


def test_summary_lines_labeled():
    lines = summary_lines({"learned": "X", "can_evaluate": "Y"})
    assert lines == ["**What you learned:** X", "**You can now evaluate:** Y"]
    assert summary_lines("plain") == ["plain"]


def test_explanations_complete_and_linked():
    for topic, item in EXPLANATIONS.items():
        for field in ("question", "short", "expanded", "example", "lesson_id", "module_id"):
            assert item[field], (topic, field)
    assert get_explanation("success-rate")["question"].endswith("?")
    try:
        get_explanation("nope")
    except KeyError as exc:
        assert "success-rate" in str(exc)
    else:
        raise AssertionError("unknown topic must raise")


def test_glossary_search():
    glossary = [
        {"term": "Bond", "definition": "A loan."},
        {"term": "Roth IRA", "definition": "After-tax account."},
    ]
    assert search_glossary(glossary, "") == glossary
    assert search_glossary(glossary, "loan") == [glossary[0]]
    assert search_glossary(glossary, "ROTH") == [glossary[1]]
    assert search_glossary(glossary, "zzz") == []


def test_accessibility_css_large_type_and_controls():
    # Scoped px scale (2026-12-25: unscoped rem rules rendered huge).
    assert "font-size: 17px" in ACCESSIBILITY_CSS  # desktop body
    assert "font-size: 16px" in ACCESSIBILITY_CSS  # phone body
    assert "min-height: 3rem" in ACCESSIBILITY_CSS  # large controls
    assert "line-height: 1.6" in ACCESSIBILITY_CSS


def test_dashboard_and_lesson_render():
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
modules = [{"id": "m1", "number": 1, "title": "Understanding Your Money",
  "tagline": "What you own.", "learning_outcome": "Categorize accounts.",
  "lessons": [{"id": "l1", "title": "Net worth", "minutes": 7,
    "concept": "Assets minus liabilities.", "why_it_matters": "Spendable pool.",
    "example": "$1M example.",
    "visualization": {"title": "Bars", "description": "Three labeled bars.",
                      "alt_text": "Assets $1.25M."},
    "experiment": {"title": "Categorize", "instructions": "Sort items."},
    "connect": "Your accounts.",
    "knowledge_checks": [{"question": "Most liquid?",
      "options": ["House", "Savings"], "correct_index": 1,
      "explanation": "Savings converts immediately."}],
    "summary": {"learned": "Net worth.", "why_it_matters": "Pool.",
                "can_evaluate": "Categorize."},
    "glossary_terms": ["Asset"]}]}]
render_dashboard(modules)
"""
    at = AppTest.from_string(script)
    at.session_state["education-library-open"] = True  # lazy section
    at.run(timeout=60)
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Retirement, understood." in " ".join(t.value for t in at.title)
    assert "Assets minus liabilities" in text
    assert "Three labeled bars" in text  # visualization described in words
    assert "Hypothetical exercise" in " ".join(c.value for c in at.caption)


def test_dashboard_lazy_sections_not_rendered_until_opened():
    """Perf regression: collapsed expander bodies execute every rerun,
    so sandbox/Challenge/library/glossary must not render by default."""
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
render_dashboard()
"""
    at = AppTest.from_string(script).run(timeout=120)
    assert not at.exception, at.exception
    assert "education_sandbox" not in at.session_state
    assert len(at.markdown) < 60  # was 136 with everything rendered
    labels = [t.label for t in at.toggle]
    assert any("Retirement Challenge" in (x or "") for x in labels)
    assert any("Reference library" in (x or "") for x in labels)
