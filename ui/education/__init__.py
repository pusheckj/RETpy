"""Retirement Education Mode: learn how retirement money works.

Foundation layer (architect group):
- ``registry``   validated curriculum (modules/lessons) from content data
- ``progress``   learning progress, persisted via the app's browser copy
- ``glossary``   term lookup/search over curriculum definitions

Sibling groups add ``content_mvp`` (curriculum), ``exercises``/``sandbox``
(interactive practice), and ``dashboard``/``lesson_view``/``explain`` (UX).
Nothing here computes finances; exercises call the existing RETpy engines.
See ``docs/EDUCATION_MODE.md`` for architecture and the capability matrix.
"""
from .glossary import Glossary, GlossaryEntry
from .progress import Progress, load_progress, save_progress
from .registry import ContentError, Lesson, Module, Registry, get_registry
from .topics import SECTIONS, TOOLS, TOPICS, Section, ToolSpec, Topic

__all__ = [
    "ContentError",
    "Glossary",
    "GlossaryEntry",
    "Lesson",
    "Module",
    "Progress",
    "Registry",
    "SECTIONS",
    "TOOLS",
    "TOPICS",
    "Section",
    "ToolSpec",
    "Topic",
    "get_registry",
    "load_progress",
    "save_progress",
]
