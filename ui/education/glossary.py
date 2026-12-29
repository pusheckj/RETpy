"""Glossary lookup for Retirement Education Mode.

Definitions come from curriculum content (``content_mvp.GLOSSARY``); this
module only indexes and searches them. Acronyms are spelled out in the term
or definition by the content authors (accessibility requirement).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class GlossaryEntry:
    term: str
    definition: str
    module_numbers: tuple[int, ...] = ()


class Glossary:
    def __init__(self, entries: Iterable[Mapping] = ()) -> None:
        built = []
        for raw in entries:
            term = str(raw.get("term") or "").strip()
            definition = str(raw.get("definition") or "").strip()
            if not term or not definition:
                continue
            numbers = tuple(
                int(n)
                for n in (raw.get("module_numbers") or ())
                if isinstance(n, int | float) and not isinstance(n, bool)
            )
            built.append(GlossaryEntry(term, definition, numbers))
        # First definition wins on duplicates; alphabetical for display.
        seen: dict[str, GlossaryEntry] = {}
        for entry in built:
            seen.setdefault(entry.term.lower(), entry)
        self.entries: tuple[GlossaryEntry, ...] = tuple(
            sorted(seen.values(), key=lambda e: e.term.lower()))
        self._by_term = {e.term.lower(): e for e in self.entries}

    @classmethod
    def from_registry(cls, registry) -> Glossary:
        return cls(getattr(registry, "glossary_entries", ()))

    def __len__(self) -> int:
        return len(self.entries)

    def lookup(self, term: str) -> GlossaryEntry | None:
        return self._by_term.get((term or "").strip().lower())

    def search(self, query: str) -> list[GlossaryEntry]:
        needle = (query or "").strip().lower()
        if not needle:
            return list(self.entries)
        return [e for e in self.entries
                if needle in e.term.lower() or needle in e.definition.lower()]

    def for_module(self, module_number: int) -> list[GlossaryEntry]:
        return [e for e in self.entries if module_number in e.module_numbers]

    def missing_terms(self, terms: Sequence[str]) -> list[str]:
        """Terms lessons reference that have no definition (content QA)."""
        return [t for t in terms if self.lookup(t) is None]
