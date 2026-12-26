"""Contract tests for the 15-topic Learn curriculum (``topics_content.py``).

Pins the product spec: six sections, fifteen topics, the standard
question/context/analysis/assumptions/interpretation/further-detail/
related template, five flagship tools, authoritative sources, and no
quizzes, scores, or gating. Also pins that reorganizing the curriculum
absorbs every existing lesson exactly once.
"""

from ui.education.content_mvp import MODULES as MODULES_1
from ui.education.content_mvp2 import MODULES as MODULES_2
from ui.education.topics_content import (
    CONTENT_VERSION,
    DISCLAIMER,
    INPUT_PROVENANCE,
    LAYERS,
    SECTIONS,
    SOURCES,
    TAX_YEAR_NOTE,
    TEMPLATE_ORDER,
    TOOLS,
    TOPICS,
)

TOPIC_IDS = [topic["id"] for topic in TOPICS]


def _words(obj):
    if isinstance(obj, str):
        return len(obj.split())
    if isinstance(obj, list):
        return sum(_words(item) for item in obj)
    if isinstance(obj, dict):
        return sum(_words(value) for value in obj.values())
    return 0


def test_six_sections_fifteen_topics_in_order():
    assert [section["number"] for section in SECTIONS] == [1, 2, 3, 4, 5, 6]
    assert [topic["number"] for topic in TOPICS] == list(range(1, 16))
    assert len(set(TOPIC_IDS)) == 15
    # Sections partition the topics, in curriculum order.
    listed = [tid for section in SECTIONS for tid in section["topic_ids"]]
    assert listed == TOPIC_IDS
    for section in SECTIONS:
        assert section["title"].strip()
        assert section["purpose"].strip()
        assert section["subject"].strip()
        for topic in TOPICS:
            if topic["id"] in section["topic_ids"]:
                assert topic["section_id"] == section["id"]


def test_every_topic_follows_the_standard_template():
    assert TEMPLATE_ORDER == (
        "question",
        "context",
        "analysis",
        "assumptions",
        "interpretation",
        "further_detail",
        "related_topics",
    )
    assert [layer[0] for layer in LAYERS] == ["understand", "explore", "evaluate"]
    for topic in TOPICS:
        assert topic["question"].strip().endswith("?"), topic["id"]
        assert len(topic["context"]) > 150, topic["id"]
        analysis = topic["analysis"]
        assert analysis["prompt"].strip()
        assert analysis["chart"].strip()
        assert len(analysis["metrics"]) >= 3, topic["id"]
        assert len(analysis["comparisons"]) >= 2, topic["id"]
        assert analysis["profile_concepts"], topic["id"]
        assumptions = topic["assumptions"]
        # Dollar basis is always stated; defaults explained; limits named.
        assert assumptions["dollar_basis"].strip(), topic["id"]
        assert assumptions["defaults"], topic["id"]
        assert len(assumptions["limitations"]) >= 2, topic["id"]
        interpretation = topic["interpretation"]
        assert interpretation["look_for"], topic["id"]
        assert interpretation["tradeoffs"], topic["id"]
        assert interpretation["cannot_conclude"], topic["id"]
        detail = topic["further_detail"]
        assert len(detail["body"]) > 150, topic["id"]
        assert len(detail["points"]) >= 3, topic["id"]
        assert 2 <= len(topic["related_topics"]) <= 3, topic["id"]
        assert set(topic["related_topics"]) <= set(TOPIC_IDS), topic["id"]
        assert topic["id"] not in topic["related_topics"], topic["id"]


def test_topics_link_to_the_five_flagship_tools():
    assert [tool["id"] for tool in TOOLS] == [
        "retirement-income-planner",
        "portfolio-stress-tester",
        "tax-withdrawal-laboratory",
        "healthcare-longevity-planner",
        "financial-resilience-analyzer",
    ]
    covered = [n for tool in TOOLS for n in tool["topic_numbers"]]
    assert sorted(covered) == list(range(1, 16))
    tool_by_topic = {number: tool["id"] for tool in TOOLS for number in tool["topic_numbers"]}
    for topic in TOPICS:
        assert topic["analysis"]["tool_id"] == tool_by_topic[topic["number"]]


def test_no_quizzes_scores_or_gating():
    blob = repr(TOPICS).lower()
    for banned in (
        "knowledge_check",
        "correct_index",
        "correct answer",
        "quiz",
        "score",
        "badge",
        "earn points",
        "unlock",
        "prerequisite",
        "must complete",
        "todo",
        "placeholder",
        "coming soon",
    ):
        assert banned not in blob, banned
    assert "not" in DISCLAIMER and "advice" in DISCLAIMER
    assert "2026" in TAX_YEAR_NOTE
    assert CONTENT_VERSION == "2.0.0"


def test_input_provenance_is_distinguished():
    assert [entry[0] for entry in INPUT_PROVENANCE] == [
        "user",
        "derived",
        "illustrative",
    ]
    # Every topic's defaults say where starting values come from.
    for topic in TOPICS:
        defaults = " ".join(topic["assumptions"]["defaults"]).lower()
        assert any(
            marker in defaults
            for marker in ("seed", "illustrative", "yours", "entered", "editable")
        ), topic["id"]


def test_sources_resolve_and_are_authoritative():
    source_ids = {source["id"] for source in SOURCES}
    assert len(source_ids) == len(SOURCES)
    for topic in TOPICS:
        assert len(topic["source_ids"]) >= 2, topic["id"]
        assert set(topic["source_ids"]) <= source_ids, topic["id"]
    # Every listed source is cited by at least one topic.
    cited = {sid for topic in TOPICS for sid in topic["source_ids"]}
    assert cited == source_ids
    for source in SOURCES:
        assert source["publisher"].strip()
        assert source["title"].strip()
        assert source["url"].startswith("https://")
        assert " " not in source["url"]
        assert len(source["applies"]) > 30, source["id"]
    publishers = " ".join(s["publisher"] for s in SOURCES)
    for expected in (
        "Internal Revenue Service",
        "Social Security Administration",
        "Securities and Exchange Commission",
        "Centers for Medicare & Medicaid Services",
        "Consumer Financial Protection Bureau",
    ):
        assert expected in publishers


def test_every_existing_lesson_is_absorbed_exactly_once():
    legacy = [lesson["id"] for module in MODULES_1 + MODULES_2 for lesson in module["lessons"]]
    mapped = [lid for topic in TOPICS for lid in topic["legacy_lesson_ids"]]
    assert len(legacy) == 42
    assert sorted(mapped) == sorted(legacy)


def test_topics_stay_concise_and_adult():
    total = 0
    for topic in TOPICS:
        prose = _words(
            [
                topic["question"],
                topic["context"],
                topic["analysis"]["prompt"],
                topic["interpretation"],
                topic["further_detail"],
            ]
        )
        assert 140 <= prose <= 280, (topic["id"], prose)
        total += prose
    assert total < 3400, total
    blob = repr(TOPICS).lower()
    for childish in ("great job", "well done", "superstar", "piggy bank"):
        assert childish not in blob


def test_accuracy_pins():
    blob = repr(TOPICS)
    # RMD ages and excise tax under current law (IRS source cited).
    assert "age 73 for those born 1951-1959" in blob
    assert "75 for those born 1960 or later" in blob
    assert "25% excise tax" in blob
    # Social Security taxation cap and IRMAA two-year lookback.
    assert "Up to 85% of Social Security" in blob
    assert "income from two years earlier" in blob
    # Inflation arithmetic: 3% for 10/20 years.
    assert "about 26% of its purchasing power in ten years" in blob
    assert "about 45% in twenty" in blob
    # Monte Carlo honesty and sequence comparison construction.
    assert "not a guarantee" in blob
    assert "same annual returns forward and reversed" in blob
    # Medicare does not cover most custodial long-term care.
    assert "does not cover most long-term custodial care" in blob


def test_no_missing_space_joins():
    blob = repr((TOPICS, SECTIONS, TOOLS))
    for joined in (
        "howmany",
        "whatis",
        "withno",
        "incomeneeds",
        "cashand",
        "thecurrent",
        "healthcare,and",
    ):
        assert joined not in blob, joined
