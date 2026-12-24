"""Education Mode foundation: registry validation, progress, glossary."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ui"))

from education.glossary import Glossary
from education.progress import SESSION_KEY, Progress, load_progress, save_progress
from education.registry import ContentError, Registry, build_modules


def _lesson(lesson_id="m1-l1", **overrides):
    lesson = {
        "id": lesson_id, "title": "What you own", "minutes": 7,
        "covers": ["net worth"],
        "concept": "c", "why_it_matters": "w",
        "example": {"title": "t", "body": "b"},
        "visualization": {"kind": "bar", "title": "t", "description": "d",
                          "alt_text": "a"},
        "experiment": {"title": "t", "instructions": "i", "inputs": [],
                       "observe": "o"},
        "connect": {"prompt": "p", "profile_concepts": [], "fallback": "f"},
        "knowledge_checks": [{"question": "q?", "options": ["a", "b"],
                              "correct_index": 1, "explanation": "because"}],
        "summary": {"learned": "l", "why_it_matters": "w", "can_evaluate": "e"},
        "glossary_terms": ["Net worth"], "source_ids": ["irs-1"],
    }
    lesson.update(overrides)
    return lesson


def _module(**overrides):
    module = {
        "id": "understanding-your-money", "number": 1,
        "title": "Understanding Your Money", "tagline": "Start here",
        "learning_outcome": "Know what you own", "topics": ["net worth"],
        "lessons": [_lesson()],
    }
    module.update(overrides)
    return module


class _Content:
    MODULES = [_module()]
    GLOSSARY = [{"term": "Net worth", "definition": "Assets minus debts.",
                 "module_numbers": [1]}]
    SOURCES = [{"id": "irs-1", "publisher": "IRS", "title": "Pub",
                "url": "https://www.irs.gov", "applies": "2026"}]
    CONTENT_VERSION = "test"


def test_registry_builds_and_looks_up():
    registry = Registry.from_content(_Content)
    assert [m.number for m in registry.modules] == [1]
    lesson = registry.lesson("m1-l1")
    assert lesson.module_id == "understanding-your-money"
    assert list(lesson.steps)[:2] == ["concept", "why_it_matters"]
    assert registry.module("understanding-your-money").minutes == 7
    assert registry.source("irs-1")["publisher"] == "IRS"
    assert registry.next_lesson("m1-l1") is None
    assert registry.search("NET") == [lesson]
    assert registry.search("") == []


def test_registry_rejects_missing_step():
    bad = _module(lessons=[_lesson(concept="")])
    with pytest.raises(ContentError):
        build_modules([bad])


def test_registry_rejects_bad_check_and_uncovered_topic():
    bad_check = _lesson(knowledge_checks=[{
        "question": "q", "options": ["a"], "correct_index": 0,
        "explanation": "e"}])
    with pytest.raises(ContentError):
        build_modules([_module(lessons=[bad_check])])
    with pytest.raises(ContentError):
        build_modules([_module(topics=["net worth", "home equity"])])


def test_registry_rejects_duplicate_ids():
    with pytest.raises(ContentError):
        build_modules([_module(), _module(number=2)])


def test_empty_registry_is_safe():
    registry = Registry()
    assert registry.modules == () and registry.lessons == ()
    assert registry.lesson("nope") is None and registry.search("x") == []


def test_glossary_lookup_search_and_missing():
    glossary = Glossary.from_registry(Registry.from_content(_Content))
    assert len(glossary) == 1
    assert glossary.lookup("net worth").definition.startswith("Assets")
    assert glossary.search("debts")[0].term == "Net worth"
    assert glossary.for_module(1) and not glossary.for_module(2)
    assert glossary.missing_terms(["Net worth", "IRMAA"]) == ["IRMAA"]


def test_progress_round_trip_through_session_extra():
    progress = Progress()
    progress.mark_viewed("m1-l1")
    progress.mark_completed("m1-l1")
    progress.mark_exercise("withdrawal-rate")
    progress.record_check("m1-l1", True)
    progress.remember_scenario("Crash at 70")
    state = {}
    save_progress(state, progress)
    assert isinstance(state[SESSION_KEY], str)  # scalar extra persist mirrors
    assert SESSION_KEY.startswith("le_")
    restored = load_progress(state)
    assert restored.lessons_completed == {"m1-l1"}
    assert restored.checks_answered == {"m1-l1": True}
    assert restored.saved_scenarios == ["Crash at 70"]
    assert restored.last_lesson_id == "m1-l1"


def test_progress_tolerates_damaged_data():
    assert load_progress({SESSION_KEY: "not json"}).lessons_viewed == set()
    assert Progress.from_dict({"lessons_viewed": "x", "checks_answered": []}).checks_answered == {}
    assert load_progress({}).summary(Registry())["lessons_total"] == 0


def test_progress_summary_and_continue():
    registry = Registry.from_content(_Content)
    progress = Progress()
    assert progress.module_status(registry.modules[0]) == "not_started"
    assert progress.continue_lesson(registry).id == "m1-l1"
    progress.mark_viewed("m1-l1")
    assert progress.module_status(registry.modules[0]) == "in_progress"
    progress.mark_completed("m1-l1")
    summary = progress.summary(registry)
    assert summary["modules_completed"] == 1
    assert summary["lessons_completed"] == 1
    assert progress.continue_lesson(registry) is None


def test_progress_scenario_cap_and_dedupe():
    progress = Progress()
    for i in range(25):
        progress.remember_scenario(f"s{i}")
    progress.remember_scenario("s24")
    assert len(progress.saved_scenarios) == 20
    assert progress.saved_scenarios[-1] == "s24"
    progress.forget_scenario("s24")
    assert "s24" not in progress.saved_scenarios


def test_real_content_if_present():
    """When curriculum content is integrated, it must validate cleanly."""
    try:
        from education import content_mvp
    except ImportError:
        pytest.skip("content_mvp not integrated yet")
    registry = Registry.from_content(content_mvp)
    assert [m.number for m in registry.modules] == [1, 2, 3, 4, 5]
    glossary = Glossary.from_registry(registry)
    referenced = {t for lesson in registry.lessons for t in lesson.glossary_terms}
    assert glossary.missing_terms(sorted(referenced)) == []
    for lesson in registry.lessons:
        assert 5 <= lesson.minutes <= 10
        for source_id in lesson.source_ids:
            assert registry.source(source_id) is not None
