"""Structure and completeness tests for Education Mode MVP curriculum data.

Content is data only (plain dicts), so these tests pin the contract other
education groups build on: modules 1-5 complete with no placeholders, every
brief topic covered by a lesson, the eight teaching steps present in every
lesson, knowledge checks with explanations, and glossary/source references
that all resolve.
"""

from ui.education.content_mvp import (
    CONTENT_VERSION,
    DISCLAIMER,
    GLOSSARY,
    MODULES,
    SOURCES,
    STEP_ORDER,
    TAX_YEAR_NOTE,
)

LESSONS = [lesson for module in MODULES for lesson in module["lessons"]]


def test_only_mvp_modules_1_to_5_no_placeholders():
    assert [m["number"] for m in MODULES] == [1, 2, 3, 4, 5]
    assert len({m["id"] for m in MODULES}) == 5
    for module in MODULES:
        assert module["title"].strip()
        assert module["tagline"].strip()
        assert module["learning_outcome"].strip()
        # Complete modules, not stubs: several full lessons each.
        assert len(module["lessons"]) >= 4


def test_every_module_topic_is_covered_by_a_lesson():
    for module in MODULES:
        covered = [topic for lesson in module["lessons"] for topic in lesson["covers"]]
        assert set(covered) == set(module["topics"]), module["id"]
        assert len(covered) == len(set(covered)), f"duplicate coverage in {module['id']}"


def test_step_order_is_the_eight_step_methodology():
    assert [key for key, _label in STEP_ORDER] == [
        "concept",
        "why_it_matters",
        "example",
        "visualization",
        "experiment",
        "connect",
        "knowledge_checks",
        "summary",
    ]


def test_every_lesson_has_all_eight_steps_filled():
    assert len({lesson["id"] for lesson in LESSONS}) == len(LESSONS)
    for lesson in LESSONS:
        assert 5 <= lesson["minutes"] <= 10, lesson["id"]
        assert len(lesson["concept"]) > 200, lesson["id"]
        assert len(lesson["why_it_matters"]) > 100, lesson["id"]
        assert lesson["example"]["title"].strip()
        assert len(lesson["example"]["body"]) > 120, lesson["id"]
        viz = lesson["visualization"]
        assert viz["kind"] and viz["title"].strip()
        assert len(viz["description"]) > 30, lesson["id"]
        # Accessibility: a text equivalent that does not rely on color.
        assert len(viz["alt_text"]) > 50, lesson["id"]
        experiment = lesson["experiment"]
        assert experiment["title"].strip() and len(experiment["instructions"]) > 30
        assert experiment["observe"].strip()
        assert experiment["inputs"], lesson["id"]
        for field in experiment["inputs"]:
            assert field["name"].islower() and " " not in field["name"]
            assert field["label"].strip() and field["unit"].strip()
            assert field["minimum"] <= field["default"] <= field["maximum"]
        connect = lesson["connect"]
        assert connect["prompt"].strip() and connect["fallback"].strip()
        assert connect["profile_concepts"], lesson["id"]
        summary = lesson["summary"]
        for key in ("learned", "why_it_matters", "can_evaluate"):
            assert len(summary[key]) > 20, (lesson["id"], key)


def test_knowledge_checks_have_answers_and_explanations():
    for lesson in LESSONS:
        checks = lesson["knowledge_checks"]
        assert 1 <= len(checks) <= 2, lesson["id"]
        for check in checks:
            assert check["question"].strip().endswith("?") or ":" in check["question"]
            assert len(check["options"]) >= 3
            assert len(set(check["options"])) == len(check["options"])
            assert 0 <= check["correct_index"] < len(check["options"])
            assert len(check["explanation"]) > 20, lesson["id"]


def test_glossary_and_source_references_resolve():
    terms = {entry["term"] for entry in GLOSSARY}
    assert len(terms) == len(GLOSSARY)
    for entry in GLOSSARY:
        assert len(entry["definition"]) > 20, entry["term"]
        assert entry["module_numbers"]
        assert all(1 <= n <= 5 for n in entry["module_numbers"])
    source_ids = {source["id"] for source in SOURCES}
    assert len(source_ids) == len(SOURCES)
    for lesson in LESSONS:
        assert lesson["glossary_terms"], lesson["id"]
        assert set(lesson["glossary_terms"]) <= terms, lesson["id"]
        assert lesson["source_ids"], lesson["id"]
        assert set(lesson["source_ids"]) <= source_ids, lesson["id"]


def test_sources_are_authoritative_and_carry_scope_or_tax_year():
    for source in SOURCES:
        assert source["publisher"].strip()
        assert source["title"].strip()
        assert source["url"].startswith("https://")
        assert " " not in source["url"]
        # Applicable tax year or scope must be stated, per the brief.
        assert len(source["applies"]) > 30, source["id"]
    publishers = " ".join(s["publisher"] for s in SOURCES)
    for expected in (
        "Internal Revenue Service",
        "Social Security Administration",
        "Securities and Exchange Commission",
        "Bureau of Labor Statistics",
    ):
        assert expected in publishers


def test_no_placeholder_or_prescriptive_language():
    blob = repr(MODULES).lower()
    for banned in (
        "todo",
        "lorem",
        "placeholder",
        "coming soon",
        "module 6",
        "guaranteed to last",
        "you should invest",
    ):
        assert banned not in blob
    assert "not" in DISCLAIMER and "advice" in DISCLAIMER
    assert "2026" in TAX_YEAR_NOTE
    assert CONTENT_VERSION


def test_core_module_5_gets_extra_depth():
    module5 = MODULES[4]
    assert module5["number"] == 5
    assert len(module5["lessons"]) >= 5
    titles = " ".join(lesson["title"].lower() for lesson in module5["lessons"])
    for expected in ("4%", "guardrails", "sequence", "cash reserves"):
        assert expected in titles


def test_no_missing_space_joins_in_content():
    blob = repr((MODULES, GLOSSARY, SOURCES))
    for joined in (
        "howmany", "exposedyour", "withno", "incomeneeds", "cashand",
        "whatis", "notein", "againstrunning", "withdrawalordering",
        "effectof", "mustsupply", "forthose", "andclaiming", "thecurrent",
        "updatedlater", "healthcare,and", "paid,so", "$7,000.What",
    ):
        assert joined not in blob, joined


def test_correct_answers_not_predictably_positioned():
    from collections import Counter

    counts = Counter(
        check["correct_index"]
        for module in MODULES
        for lesson in module["lessons"]
        for check in lesson["knowledge_checks"]
    )
    assert set(counts) == {0, 1, 2, 3}
    assert max(counts.values()) - min(counts.values()) <= 2


def test_reviewed_accuracy_points():
    blob = repr(MODULES)
    assert "designated Roth workplace accounts" in blob
    assert "25 percent excise tax" in blob
    assert "about 2.9 percent less" in blob
    assert "not FDIC-insured deposits" in blob


def test_modules_1_to_5_stay_concise():
    """Wording polish (Dec 2026): prose cut ~45%; guard against regrowth."""
    def words(obj):
        if isinstance(obj, str):
            return len(obj.split())
        if isinstance(obj, list):
            return sum(words(x) for x in obj)
        if isinstance(obj, dict):
            return sum(words(v) for v in obj.values())
        return 0

    total = words(DISCLAIMER) + words(TAX_YEAR_NOTE)
    total += sum(words(g["definition"]) for g in GLOSSARY)
    total += sum(words(s["applies"]) for s in SOURCES)
    for module in MODULES:
        total += words(module["tagline"]) + words(module["learning_outcome"])
        for lesson in module["lessons"]:
            total += words([
                lesson["concept"], lesson["why_it_matters"], lesson["example"],
                lesson["visualization"]["description"],
                lesson["visualization"]["alt_text"],
                lesson["experiment"]["title"],
                lesson["experiment"]["instructions"],
                lesson["experiment"]["observe"],
                lesson["connect"]["prompt"], lesson["connect"]["fallback"],
                lesson["knowledge_checks"], lesson["summary"],
            ])
    assert total < 7000, total
