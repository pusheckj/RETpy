"""Regression tests for ui.education.glossary."""
from __future__ import annotations

from ui.education.glossary import Glossary, GlossaryEntry


def test_empty_glossary_initializes_without_attribute_error() -> None:
    glossary = Glossary()
    assert len(glossary) == 0
    assert glossary.entries == ()
    assert glossary.lookup("roth") is None
    assert glossary.search("roth") == []
    assert glossary.for_module(1) == []
    assert glossary.missing_terms(["Roth IRA"]) == ["Roth IRA"]


def test_multi_entry_lookup_ordering_and_duplicate_first_wins() -> None:
    glossary = Glossary(
        [
            {
                "term": "Roth IRA",
                "definition": "After-tax retirement account.",
                "module_numbers": [2, 5],
            },
            {
                "term": "401(k)",
                "definition": "Employer-sponsored retirement plan.",
                "module_numbers": [1],
            },
            {
                "term": "roth ira",
                "definition": "Duplicate definition should be ignored.",
                "module_numbers": [9],
            },
            {
                "term": "   ",
                "definition": "Blank term skipped.",
                "module_numbers": [1],
            },
            {
                "term": "Annuity",
                "definition": "",
                "module_numbers": [3],
            },
        ]
    )

    assert len(glossary) == 2
    assert [entry.term for entry in glossary.entries] == ["401(k)", "Roth IRA"]

    found = glossary.lookup("  roth ira ")
    assert found == GlossaryEntry(
        term="Roth IRA",
        definition="After-tax retirement account.",
        module_numbers=(2, 5),
    )
    assert glossary.for_module(1) == [glossary.lookup("401(k)")]
    assert glossary.for_module(9) == []
    assert glossary.missing_terms(["401(k)", "HSA"]) == ["HSA"]


def test_bool_module_numbers_are_not_treated_as_numbers() -> None:
    glossary = Glossary(
        [
            {
                "term": "HSA",
                "definition": "Health Savings Account.",
                "module_numbers": [True, False, 1, 2.0, "3", None],
            }
        ]
    )

    entry = glossary.lookup("HSA")
    assert entry is not None
    assert entry.module_numbers == (1, 2)
    assert glossary.for_module(0) == []
    assert glossary.for_module(1) == [entry]
    assert glossary.for_module(2) == [entry]
