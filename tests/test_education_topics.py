"""Learn rebuild architecture: catalog, template, tool layout, dashboard.

Independent expectations come from the product specification: 6 sections,
15 numbered topics, 5 flagship tools with the stated topic coverage,
dashboard subjects, standard topic template, no gating/scoring.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui"))


def test_catalog_matches_specification():
    from education.topics import (
        NUMBERED_TOPICS,
        SECTIONS,
        SUBJECTS,
        TOOLS,
        TOPICS,
        topics_for_subject,
        validate_catalog,
    )

    validate_catalog()
    assert [s.number for s in SECTIONS] == [1, 2, 3, 4, 5, 6]
    assert [t.number for t in NUMBERED_TOPICS] == list(range(1, 16))
    # Section 6 protection subjects are unnumbered reference topics.
    protection = [t for t in TOPICS if t.section_id == "protecting-wealth"]
    assert len(protection) == 5
    assert all(t.number is None for t in protection)
    # Five flagship tools; coverage per spec table (topic 3 via overview).
    assert [t.id for t in TOOLS] == [
        "income-planner", "stress-tester", "tax-withdrawal-lab",
        "healthcare-longevity-planner", "resilience-analyzer"]
    by_id = {t.id: t for t in TOOLS}
    assert set(by_id["stress-tester"].topic_numbers) == {7, 8, 9}
    assert set(by_id["tax-withdrawal-lab"].topic_numbers) == {10, 11, 12}
    assert set(by_id["healthcare-longevity-planner"].topic_numbers) == {13, 14}
    assert by_id["resilience-analyzer"].topic_numbers == (15,)
    assert by_id["resilience-analyzer"].supports_protection
    assert {1, 2, 4, 5, 6} <= set(by_id["income-planner"].topic_numbers)
    # Dashboard subjects: five doors plus the full library.
    assert [name for name, _b, _s in SUBJECTS] == [
        "Income planning", "Investing", "Taxes", "Healthcare",
        "Financial protection", "All topics"]
    assert len(topics_for_subject("All topics")) == len(TOPICS)
    assert {t.number for t in topics_for_subject("Taxes")} == {10, 11, 12}


def test_every_legacy_lesson_still_reachable_from_a_topic():
    from education.dashboard import load_modules
    from education.topics import TOPICS

    legacy_ids = {lesson["id"] for module in load_modules()
                  for lesson in module["lessons"]}
    assert len(legacy_ids) == 42
    mapped = {lid for topic in TOPICS for lid in topic.legacy_lessons}
    assert mapped == legacy_ids


def test_topic_template_shape_and_no_quiz():
    from education.topic_view import topic_sections
    from education.topics import topic_by_number

    topic = topic_by_number(8)
    assert topic.title == "Sequence-of-returns risk"
    assert topic.eyebrow.endswith("Topic 08")
    keys = [key for key, _heading in topic_sections(topic)]
    assert keys == ["question", "context", "analysis", "examine",
                    "interpretation", "detail", "related"]


def test_continue_target_and_neighbors():
    from education.topics import continue_target, topic_neighbors

    assert continue_target({}).id == "retirement-balance-sheet"
    assert continue_target(
        {"last_topic_id": "sequence-risk"}).id == "sequence-risk"
    assert continue_target(
        {"last_topic_id": "gone"}).id == "retirement-balance-sheet"
    prev, nxt = topic_neighbors("sequence-risk")
    assert prev.number == 7 and nxt.number == 9


def test_tool_renderer_registry_contract():
    import pytest

    # Dashboard registers the five flagship tools; alias resolves to
    # the same renderer. (Registration happens at render, so this
    # also passes if no dashboard test ran first: register here.)
    from education.dashboard import _register_flagship_tools
    from education.topics import (
        register_tool_renderer,
        tool_renderer,
    )
    _register_flagship_tools()
    assert tool_renderer("income-planner") is not None
    assert tool_renderer("financial-overview") is \
        tool_renderer("income-planner")
    for tool_id in ("stress-tester", "tax-withdrawal-lab",
                    "healthcare-longevity-planner", "resilience-analyzer"):
        assert tool_renderer(tool_id) is not None
    with pytest.raises(ValueError):
        register_tool_renderer("no-such-tool", lambda st, topic: None)


def test_tool_layout_provenance_and_basis_labels():
    from education.tool_layout import (
        Assumption,
        DollarBasis,
        InputSource,
        basis_caption,
        probability_caption,
    )

    row = Assumption("Inflation", "3%", InputSource.USER)
    assert row.line() == "Inflation: 3% (Your input)"
    assert "today's dollars" in basis_caption(DollarBasis.REAL)
    assert "nominal" in basis_caption(DollarBasis.NOMINAL).lower()
    caption = probability_caption(1000)
    assert "1,000 simulated paths" in caption
    assert "not a guarantee" in caption


def test_progress_last_topic_round_trip_and_legacy():
    from education.progress import Progress

    progress = Progress()
    progress.mark_topic_viewed("sequence-risk", "stress-tester")
    restored = Progress.from_json(progress.to_json())
    assert restored.last_topic_id == "sequence-risk"
    assert restored.last_tool_id == "stress-tester"
    legacy = Progress.from_json('{"version":2,"lessons_completed":["l1"]}')
    assert legacy.lessons_completed == {"l1"}
    assert legacy.last_topic_id is None


def test_dashboard_home_topics_and_resume():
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
    titles = " ".join(t.value for t in at.title)
    assert "Retirement, understood." in titles
    assert "Start here" in " ".join(h.value for h in at.subheader)
    assert "Explore by subject" in " ".join(h.value for h in at.subheader)
    subject = [r for r in at.radio if r.key == "education-subject"][0]
    assert list(subject.options) == [
        "Income planning", "Investing", "Taxes", "Healthcare",
        "Financial protection", "All topics"]
    topic_radio = [r for r in at.radio if r.key == "education-topic"][0]
    assert len(topic_radio.options) == 20  # 15 numbered + 5 protection
    assert "Why this matters" in " ".join(h.value for h in at.subheader)
    # Viewing a topic records it for Continue exploring; no score exists.
    from education.progress import load_progress
    progress = load_progress(
        {"le_education_progress": at.session_state["le_education_progress"]})
    assert progress.last_topic_id == "retirement-balance-sheet"
    assert "score" not in text.lower()
