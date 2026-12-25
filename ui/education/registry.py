"""Curriculum registry for Retirement Education Mode.

The registry is the single interface between lesson *content* (plain dicts in
``content_mvp.py``, owned by the curriculum group) and everything that renders
or tracks it (dashboard, lesson view, progress). Content stays data-only; this
module wraps it in typed, validated objects so a malformed lesson fails loudly
at load time instead of rendering half a page.

No financial calculations live here. Exercises compute through the existing
RETpy engines; the registry only describes what exists.

Import shape: the app runs with ``ui/`` on ``sys.path`` (so ``education`` is a
top-level package), while tests may import it as ``ui.education``. Content is
loaded defensively under both names, and a missing content module yields an
empty registry rather than an import error, so foundation code can be tested
before curriculum content lands.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

# The eight teaching steps, in order. ``content_mvp.STEP_ORDER`` is the source
# of truth when present; this fallback keeps validation meaningful without it.
DEFAULT_STEP_ORDER = (
    "concept",
    "why_it_matters",
    "example",
    "visualization",
    "experiment",
    "connect",
    "knowledge_checks",
    "summary",
)


class ContentError(ValueError):
    """Raised when curriculum content does not match the lesson schema."""


@dataclass(frozen=True)
class Lesson:
    """One 5-10 minute lesson, following the eight-step methodology."""

    id: str
    module_id: str
    title: str
    minutes: int
    covers: tuple[str, ...]
    steps: Mapping[str, Any]          # step name -> content payload, in order
    glossary_terms: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    def step(self, name: str) -> Any:
        return self.steps.get(name)


@dataclass(frozen=True)
class Module:
    id: str
    number: int
    title: str
    tagline: str
    learning_outcome: str
    topics: tuple[str, ...]
    lessons: tuple[Lesson, ...]
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def minutes(self) -> int:
        return sum(lesson.minutes for lesson in self.lessons)


def _require(mapping: Mapping[str, Any], key: str, where: str) -> Any:
    value = mapping.get(key)
    if value is None or value == "" or value == []:
        raise ContentError(f"{where}: missing required field {key!r}")
    return value


def _build_lesson(raw: Mapping[str, Any], module_id: str,
                  step_order: Sequence[str]) -> Lesson:
    where = f"lesson {raw.get('id', '<no id>')!r} in module {module_id!r}"
    steps = {}
    for name in step_order:
        steps[name] = _require(raw, name, where)
    minutes = _require(raw, "minutes", where)
    if not isinstance(minutes, int) or not 1 <= minutes <= 30:
        raise ContentError(f"{where}: minutes must be an int in 1..30, got {minutes!r}")
    checks = steps.get("knowledge_checks") or []
    for i, check in enumerate(checks):
        options = check.get("options") or []
        correct = check.get("correct_index")
        if len(options) < 2 or not isinstance(correct, int) \
                or not 0 <= correct < len(options):
            raise ContentError(f"{where}: knowledge check {i} has invalid options/answer")
        _require(check, "explanation", f"{where} check {i}")
    return Lesson(
        id=str(_require(raw, "id", where)),
        module_id=module_id,
        title=str(_require(raw, "title", where)),
        minutes=minutes,
        covers=tuple(raw.get("covers") or ()),
        steps=steps,
        glossary_terms=tuple(raw.get("glossary_terms") or ()),
        source_ids=tuple(raw.get("source_ids") or ()),
        raw=dict(raw),
    )


def normalize_step_order(step_order: Iterable[Any]) -> tuple[tuple[str, str], ...]:
    """Accept ``"concept"`` or ``("concept", "Introduce the concept")`` entries."""
    pairs = []
    for entry in step_order:
        if isinstance(entry, tuple | list) and entry:
            pairs.append((str(entry[0]), str(entry[1]) if len(entry) > 1 else str(entry[0])))
        else:
            pairs.append((str(entry), str(entry)))
    return tuple(pairs)


def build_modules(raw_modules: Iterable[Mapping[str, Any]],
                  step_order: Sequence[Any] = DEFAULT_STEP_ORDER) -> tuple[Module, ...]:
    """Validate raw module dicts and wrap them. Raises ContentError on defects."""
    step_order = tuple(key for key, _label in normalize_step_order(step_order))
    modules: list[Module] = []
    seen_module_ids: set[str] = set()
    seen_lesson_ids: set[str] = set()
    for raw in raw_modules:
        module_id = str(_require(raw, "id", "module"))
        if module_id in seen_module_ids:
            raise ContentError(f"duplicate module id {module_id!r}")
        seen_module_ids.add(module_id)
        lessons = tuple(
            _build_lesson(lesson_raw, module_id, step_order)
            for lesson_raw in _require(raw, "lessons", f"module {module_id!r}")
        )
        for lesson in lessons:
            if lesson.id in seen_lesson_ids:
                raise ContentError(f"duplicate lesson id {lesson.id!r}")
            seen_lesson_ids.add(lesson.id)
        topics = tuple(raw.get("topics") or ())
        covered = {topic for lesson in lessons for topic in lesson.covers}
        missing = [t for t in topics if t not in covered]
        if missing:
            raise ContentError(
                f"module {module_id!r}: topics not covered by any lesson: {missing}")
        modules.append(Module(
            id=module_id,
            number=int(_require(raw, "number", f"module {module_id!r}")),
            title=str(_require(raw, "title", f"module {module_id!r}")),
            tagline=str(raw.get("tagline") or ""),
            learning_outcome=str(raw.get("learning_outcome") or ""),
            topics=topics,
            lessons=lessons,
            raw=dict(raw),
        ))
    return tuple(sorted(modules, key=lambda m: m.number))


class Registry:
    """Validated curriculum plus lookup helpers. Immutable after construction."""

    def __init__(self, modules: Sequence[Module] = (),
                 glossary: Sequence[Mapping[str, Any]] = (),
                 sources: Sequence[Mapping[str, Any]] = (),
                 step_order: Sequence[str] = DEFAULT_STEP_ORDER,
                 content_version: str = "") -> None:
        self.modules = tuple(modules)
        self.glossary_entries = tuple(dict(g) for g in glossary)
        self.sources = {str(s["id"]): dict(s) for s in sources if s.get("id")}
        pairs = normalize_step_order(step_order)
        self.step_order = tuple(key for key, _label in pairs)
        self.step_labels = dict(pairs)
        self.content_version = content_version
        self._modules_by_id = {m.id: m for m in self.modules}
        self._lessons_by_id = {lesson.id: lesson
                               for m in self.modules for lesson in m.lessons}

    @classmethod
    def from_content(cls, content: Any) -> Registry:
        """Build from a content module exposing MODULES/GLOSSARY/SOURCES."""
        step_order = tuple(getattr(content, "STEP_ORDER", DEFAULT_STEP_ORDER))
        return cls(
            modules=build_modules(getattr(content, "MODULES", ()), step_order),
            glossary=getattr(content, "GLOSSARY", ()),
            sources=getattr(content, "SOURCES", ()),
            step_order=step_order,
            content_version=str(getattr(content, "CONTENT_VERSION", "")),
        )

    @property
    def lessons(self) -> tuple[Lesson, ...]:
        return tuple(lesson for m in self.modules for lesson in m.lessons)

    def module(self, module_id: str) -> Module | None:
        return self._modules_by_id.get(module_id)

    def lesson(self, lesson_id: str) -> Lesson | None:
        return self._lessons_by_id.get(lesson_id)

    def source(self, source_id: str) -> dict | None:
        entry = self.sources.get(source_id)
        return dict(entry) if entry else None

    def next_lesson(self, lesson_id: str) -> Lesson | None:
        """Next lesson in curriculum order (free navigation; this is a hint)."""
        lessons = self.lessons
        for i, lesson in enumerate(lessons):
            if lesson.id == lesson_id:
                return lessons[i + 1] if i + 1 < len(lessons) else None
        return None

    def search(self, query: str) -> list[Lesson]:
        """Case-insensitive substring search over titles, topics, and covers."""
        needle = (query or "").strip().lower()
        if not needle:
            return []
        hits = []
        for module in self.modules:
            module_hit = needle in module.title.lower() or any(
                needle in t.lower() for t in module.topics)
            for lesson in module.lessons:
                if module_hit or needle in lesson.title.lower() or any(
                        needle in c.lower() for c in lesson.covers):
                    hits.append(lesson)
        return hits


def _load_content() -> Any | None:
    """Merged curriculum namespace: Modules 1-5 (content_mvp) + 6-10
    (content_mvp2), whose glossary/source lists are new-only by contract."""
    import sys
    from types import SimpleNamespace

    parts = []
    for stem in ("content_mvp", "content_mvp2"):
        for name in (f"education.{stem}", f"ui.education.{stem}", stem):
            try:
                __import__(name)
            except ImportError:
                continue
            parts.append(sys.modules[name])
            break
    if not parts:
        return None
    first = parts[0]
    return SimpleNamespace(
        MODULES=[m for p in parts for m in getattr(p, "MODULES", ())],
        GLOSSARY=[g for p in parts for g in getattr(p, "GLOSSARY", ())],
        SOURCES=[s for p in parts for s in getattr(p, "SOURCES", ())],
        STEP_ORDER=getattr(first, "STEP_ORDER", DEFAULT_STEP_ORDER),
        CONTENT_VERSION=str(getattr(first, "CONTENT_VERSION", "")),
    )


_cached: Registry | None = None


def get_registry(reload: bool = False) -> Registry:
    """The app-wide registry, built once from both content files when present."""
    global _cached
    if _cached is None or reload:
        content = _load_content()
        _cached = Registry.from_content(content) if content else Registry()
    return _cached
