"""Structure and completeness tests for Education Mode Modules 6-10.

Mirrors test_education_content.py for content_mvp2, and pins the
concatenation contract: module numbers 6-10 continue 1-5, lesson ids
are unique across both files, and glossary/source references resolve
against the combined lists with no duplicates introduced.
"""

from ui.education.content_mvp import GLOSSARY as GLOSSARY_1
from ui.education.content_mvp import MODULES as MODULES_1
from ui.education.content_mvp import SOURCES as SOURCES_1
from ui.education.content_mvp2 import CONTENT_VERSION, GLOSSARY, MODULES, SOURCES

LESSONS = [lesson for module in MODULES for lesson in module["lessons"]]


def test_modules_6_to_10_complete_no_placeholders():
    assert [m["number"] for m in MODULES] == [6, 7, 8, 9, 10]
    assert len({m["id"] for m in MODULES}) == 5
    for module in MODULES:
        assert module["title"].strip()
        assert module["tagline"].strip()
        assert module["learning_outcome"].strip()
        assert len(module["lessons"]) >= 4


def test_every_module_topic_is_covered_by_a_lesson():
    for module in MODULES:
        covered = [topic for lesson in module["lessons"] for topic in lesson["covers"]]
        assert set(covered) == set(module["topics"]), module["id"]
        assert len(covered) == len(set(covered)), f"duplicate coverage in {module['id']}"


def test_every_lesson_has_all_eight_steps_filled():
    assert len({lesson["id"] for lesson in LESSONS}) == len(LESSONS)
    for lesson in LESSONS:
        assert 5 <= lesson["minutes"] <= 10, lesson["id"]
        assert len(lesson["concept"]) > 200, lesson["id"]
        assert len(lesson["why_it_matters"]) > 100, lesson["id"]
        assert lesson["example"]["title"].strip()
        assert len(lesson["example"]["body"]) > 200, lesson["id"]
        viz = lesson["visualization"]
        assert viz["kind"] and viz["title"].strip()
        assert len(viz["description"]) > 50, lesson["id"]
        assert len(viz["alt_text"]) > 50, lesson["id"]
        experiment = lesson["experiment"]
        assert experiment["title"].strip() and len(experiment["instructions"]) > 50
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
            assert len(summary[key]) > 30, (lesson["id"], key)


def test_knowledge_checks_have_answers_and_explanations():
    for lesson in LESSONS:
        checks = lesson["knowledge_checks"]
        assert 1 <= len(checks) <= 2, lesson["id"]
        for check in checks:
            assert check["question"].strip().endswith("?") or ":" in check["question"]
            assert len(check["options"]) >= 3
            assert len(set(check["options"])) == len(check["options"])
            assert 0 <= check["correct_index"] < len(check["options"])
            assert len(check["explanation"]) > 50, lesson["id"]


def test_glossary_and_sources_extend_mvp_without_duplicates():
    terms_1 = {entry["term"] for entry in GLOSSARY_1}
    terms = {entry["term"] for entry in GLOSSARY}
    assert len(terms) == len(GLOSSARY)
    assert not (terms & terms_1), "new glossary duplicates MVP terms"
    for entry in GLOSSARY:
        assert len(entry["definition"]) > 30, entry["term"]
        assert entry["module_numbers"]
        assert all(6 <= n <= 10 for n in entry["module_numbers"])
    source_ids_1 = {source["id"] for source in SOURCES_1}
    source_ids = {source["id"] for source in SOURCES}
    assert len(source_ids) == len(SOURCES)
    assert not (source_ids & source_ids_1), "new sources duplicate MVP ids"
    all_terms = terms | terms_1
    all_source_ids = source_ids | source_ids_1
    for lesson in LESSONS:
        assert lesson["glossary_terms"], lesson["id"]
        assert set(lesson["glossary_terms"]) <= all_terms, lesson["id"]
        assert lesson["source_ids"], lesson["id"]
        assert set(lesson["source_ids"]) <= all_source_ids, lesson["id"]


def test_sources_are_authoritative_and_carry_scope_or_tax_year():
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
        "Centers for Medicare & Medicaid Services",
    ):
        assert expected in publishers


def test_combined_curriculum_is_contiguous_and_unique():
    modules = MODULES_1 + MODULES
    assert [m["number"] for m in modules] == list(range(1, 11))
    lesson_ids = [lesson["id"] for module in modules for lesson in module["lessons"]]
    assert len(set(lesson_ids)) == len(lesson_ids)
    assert CONTENT_VERSION


def test_success_rate_meaning_and_unsupported_modeling_stated():
    blob = repr(MODULES)
    # Brief requirement: 85% success is a scenario share, not a guarantee.
    assert "85% success" in blob
    assert "not an 85" in blob and "guarantee" in blob
    # Unsupported modeling must be identified, not implied.
    assert "not yet simulated as a step-down" in blob
    assert "does not model estate" in blob
    assert "not a coverage determination" in blob


def test_no_placeholder_or_prescriptive_language():
    blob = repr(MODULES).lower()
    for banned in (
        "todo",
        "lorem",
        "placeholder",
        "coming soon",
        "guaranteed to last",
        "you should invest",
    ):
        assert banned not in blob


def test_modules_6_to_10_accuracy_review_pins():
    blob = repr(MODULES)
    # Sequence example states its full return set and computed endpoints.
    assert "-15, -10" in blob and "$57,000 more" in blob
    assert "reached double digits in 1974" in blob
    assert "inflation ran above 10" not in blob
    # Taxes: senior deduction named, RMD excise figures, Roth wording.
    assert "enhanced senior deduction" in blob and "2025-2028" in blob
    assert "25% excise tax" in blob and "10% if timely corrected" in blob
    assert "within the 12" in blob and "fill the" not in blob.split("Filling a bracket")[1][:600]
    assert "always lower than the marginal" not in blob
    # Social Security / Medicare material rules.
    assert "82.5" in blob and "Deemed filing" in blob
    assert "three days" in blob and "100" in blob and "days 21" in blob
    assert "12-month trial right" in blob
    assert "not conversions or home sales alone" in blob
    assert "five-year look-back" in blob
    # Inherited accounts and survivor example composition.
    assert "minor child until 21" in blob and "years 1-9" in blob
    assert "consents in writing" in blob
    assert "$54,000 Social Security" in blob
    # Sources point at specific pages.
    urls = {source["id"]: source["url"] for source in SOURCES}
    assert urls["irs-standard-deduction"].endswith("/taxtopics/tc551")
    assert "ask-cfpb" in urls["cfpb-estate-basics"]


def test_modules_6_to_10_are_concise():
    # Polish round: adult, diagram-first wording with a hard word budget.
    core = 0
    for module in MODULES:
        for lesson in module["lessons"]:
            assert len(lesson["concept"].split()) <= 80, lesson["id"]
            assert sum(len(v.split()) for v in lesson["summary"].values()) <= 65, lesson["id"]
            core += sum(
                len(lesson[field].split())
                for field in ("concept", "why_it_matters")
            )
            core += len(lesson["example"]["body"].split())
            core += len(lesson["connect"]["prompt"].split())
            core += sum(len(v.split()) for v in lesson["summary"].values())
    assert core < 5200
