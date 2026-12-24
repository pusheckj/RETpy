"""Education Mode integration: content, exercises, explain, persist, render."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui"))
sys.path.insert(0, str(ROOT))

from education.content_mvp import MODULES
from education.exercises import EXERCISES
from education.explain import EXPLANATIONS
from education.lesson_view import LESSON_EXERCISES
from education.progress import load_progress
from education.registry import get_registry


def test_registry_validates_real_content():
    registry = get_registry(reload=True)
    assert [m.number for m in registry.modules] == [1, 2, 3, 4, 5]
    assert len(registry.lessons) == sum(len(m["lessons"]) for m in MODULES)


def test_lesson_exercise_mapping_resolves():
    lesson_ids = {l["id"] for m in MODULES for l in m["lessons"]}
    for lesson_id, exercise_id in LESSON_EXERCISES.items():
        assert lesson_id in lesson_ids
        assert exercise_id in EXERCISES


def test_explanations_link_to_real_lessons():
    registry = get_registry(reload=True)
    for item in EXPLANATIONS.values():
        assert registry.lesson(item["lesson_id"]) is not None
        assert registry.module(item["module_id"]) is not None


def test_persist_carries_education_progress():
    from utils import persist

    state = {
        "app_mode": "education",
        "user_overrides": {"YOUR_AGE": 67},
        "le_education_progress": '{"lessons_completed":["l1"]}',
    }
    tab, _device, _prefs = persist.build_payload(state)
    assert tab["mode"] == "education"
    assert tab["extra"]["le_education_progress"] == state["le_education_progress"]
    assert tab["full"]  # plan carried untouched


def test_dashboard_real_content_and_progress_persistence():
    from streamlit.testing.v1 import AppTest

    script = """
import sys
sys.path.insert(0, "ui")
from education.dashboard import render_dashboard
render_dashboard()
"""
    at = AppTest.from_string(script).run(timeout=120)
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Understanding Your Money" in text or at.title
    # First lesson rendered with its experiment; viewing was recorded.
    progress = load_progress({"le_education_progress": at.session_state["le_education_progress"]})
    assert progress.lessons_viewed
    # Mark complete -> persisted JSON updates.
    buttons = [b for b in at.button if "Mark this lesson complete" in (b.label or "")]
    assert buttons
    buttons[0].click().run(timeout=120)
    assert not at.exception, at.exception
    progress = load_progress({"le_education_progress": at.session_state["le_education_progress"]})
    assert progress.lessons_completed
