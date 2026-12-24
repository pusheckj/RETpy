"""Learning progress for Retirement Education Mode.

Persistence follows the app's existing pattern (``ui/utils/persist.py``):
session state is mirrored into the visitor's browser copy. Persist only
carries scalar/string-list "extras" whose keys start with ``le_``, so
progress is stored as one JSON string under ``le_education_progress`` and
rides the tab/device copy and downloaded-profile ``extra`` section with no
changes to persist.py. (Full mode only, like the other extras; simple-mode
visitors keep progress for the session.)

Progress never contains financial inputs. Saved sandbox scenarios live in
the sandbox module; here we only remember their names.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass, field
from typing import Any

SESSION_KEY = "le_education_progress"
SCHEMA_VERSION = 1
_MAX_SAVED_SCENARIOS = 20


def _str_set(value: Any) -> set[str]:
    if isinstance(value, list | tuple | set):
        return {str(v) for v in value if isinstance(v, str) and v}
    return set()


@dataclass
class Progress:
    lessons_viewed: set[str] = field(default_factory=set)
    lessons_completed: set[str] = field(default_factory=set)
    exercises_completed: set[str] = field(default_factory=set)
    checks_answered: dict[str, bool] = field(default_factory=dict)  # lesson id -> last correct
    saved_scenarios: list[str] = field(default_factory=list)
    last_lesson_id: str | None = None

    # -- recording ------------------------------------------------------
    def mark_viewed(self, lesson_id: str) -> None:
        if lesson_id:
            self.lessons_viewed.add(lesson_id)
            self.last_lesson_id = lesson_id

    def mark_completed(self, lesson_id: str) -> None:
        if lesson_id:
            self.lessons_viewed.add(lesson_id)
            self.lessons_completed.add(lesson_id)
            self.last_lesson_id = lesson_id

    def mark_exercise(self, exercise_id: str) -> None:
        if exercise_id:
            self.exercises_completed.add(exercise_id)

    def record_check(self, lesson_id: str, correct: bool) -> None:
        if lesson_id:
            self.checks_answered[lesson_id] = bool(correct)

    def remember_scenario(self, name: str) -> None:
        name = (name or "").strip()
        if not name:
            return
        if name in self.saved_scenarios:
            self.saved_scenarios.remove(name)
        self.saved_scenarios.append(name)
        del self.saved_scenarios[:-_MAX_SAVED_SCENARIOS]

    def forget_scenario(self, name: str) -> None:
        if name in self.saved_scenarios:
            self.saved_scenarios.remove(name)

    # -- reporting ------------------------------------------------------
    def module_status(self, module) -> str:
        """'not_started' | 'in_progress' | 'completed' for a registry Module."""
        ids = [lesson.id for lesson in module.lessons]
        if ids and all(i in self.lessons_completed for i in ids):
            return "completed"
        if any(i in self.lessons_viewed for i in ids):
            return "in_progress"
        return "not_started"

    def summary(self, registry) -> dict:
        modules = list(getattr(registry, "modules", ()))
        lessons = list(getattr(registry, "lessons", ()))
        return {
            "modules_total": len(modules),
            "modules_started": sum(1 for m in modules
                                   if self.module_status(m) != "not_started"),
            "modules_completed": sum(1 for m in modules
                                     if self.module_status(m) == "completed"),
            "lessons_total": len(lessons),
            "lessons_viewed": sum(1 for les in lessons if les.id in self.lessons_viewed),
            "lessons_completed": sum(1 for les in lessons
                                     if les.id in self.lessons_completed),
            "exercises_completed": len(self.exercises_completed),
            "checks_answered": len(self.checks_answered),
            "checks_correct": sum(1 for v in self.checks_answered.values() if v),
            "saved_scenarios": list(self.saved_scenarios),
            "last_lesson_id": self.last_lesson_id,
        }

    def continue_lesson(self, registry):
        """Lesson to resume: last viewed if unfinished, else first unfinished."""
        last = registry.lesson(self.last_lesson_id) if self.last_lesson_id else None
        if last is not None and last.id not in self.lessons_completed:
            return last
        for lesson in registry.lessons:
            if lesson.id not in self.lessons_completed:
                return lesson
        return None

    # -- serialization --------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "version": SCHEMA_VERSION,
            "lessons_viewed": sorted(self.lessons_viewed),
            "lessons_completed": sorted(self.lessons_completed),
            "exercises_completed": sorted(self.exercises_completed),
            "checks_answered": dict(sorted(self.checks_answered.items())),
            "saved_scenarios": list(self.saved_scenarios),
            "last_lesson_id": self.last_lesson_id,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Progress:
        """Tolerant restore: damaged or foreign data yields empty progress."""
        if not isinstance(data, Mapping):
            return cls()
        checks = data.get("checks_answered")
        return cls(
            lessons_viewed=_str_set(data.get("lessons_viewed")),
            lessons_completed=_str_set(data.get("lessons_completed")),
            exercises_completed=_str_set(data.get("exercises_completed")),
            checks_answered={str(k): bool(v) for k, v in checks.items()}
            if isinstance(checks, Mapping) else {},
            saved_scenarios=[s for s in (data.get("saved_scenarios") or [])
                             if isinstance(s, str)][-_MAX_SAVED_SCENARIOS:],
            last_lesson_id=data.get("last_lesson_id")
            if isinstance(data.get("last_lesson_id"), str) else None,
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text: Any) -> Progress:
        if not isinstance(text, str) or not text:
            return cls()
        try:
            return cls.from_dict(json.loads(text))
        except (ValueError, TypeError):
            return cls()


def load_progress(session_state: Mapping) -> Progress:
    """Read progress from session state (restored extras land here)."""
    return Progress.from_json(session_state.get(SESSION_KEY))


def save_progress(session_state: MutableMapping, progress: Progress) -> None:
    """Write progress back as the scalar extra persist.py mirrors."""
    session_state[SESSION_KEY] = progress.to_json()
