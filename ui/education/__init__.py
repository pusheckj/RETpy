"""Retirement Education Mode: learn how retirement money works.

Foundation layer (architect group):
- ``registry``   validated curriculum (modules/lessons) from content data
- ``progress``   learning progress, persisted via the app's browser copy
- ``glossary``   term lookup/search over curriculum definitions

Sibling groups add ``content_mvp`` (curriculum), ``exercises``/``sandbox``
(interactive practice), and ``dashboard``/``lesson_view``/``explain`` (UX).
Nothing here computes finances; exercises call the existing RETpy engines.
See ``docs/EDUCATION_MODE.md`` for architecture and the capability matrix.

Names load lazily (PEP 562): importing ``education.dashboard`` (the Learn
home) must not parse the whole curriculum/topics catalog first — each
submodule loads when a name from it is actually used.
"""
import importlib as _importlib

_LAZY = {
    "Glossary": "glossary", "GlossaryEntry": "glossary",
    "Progress": "progress", "load_progress": "progress",
    "save_progress": "progress",
    "ContentError": "registry", "Lesson": "registry", "Module": "registry",
    "Registry": "registry", "get_registry": "registry",
    "SECTIONS": "topics", "TOOLS": "topics", "TOPICS": "topics",
    "Section": "topics", "ToolSpec": "topics", "Topic": "topics",
}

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


def __getattr__(name):
    module_name = _LAZY.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = _importlib.import_module(f".{module_name}", __name__)
    value = getattr(module, name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
