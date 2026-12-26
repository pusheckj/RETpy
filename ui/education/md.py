"""Markdown safety for Learn text.

Streamlit renders ``$...$`` as KaTeX math. Lesson prose is full of dollar
amounts ("a $500,000 home, $700,000 in accounts"), so unescaped pairs of
``$`` turned the text between amounts into green math spans and ate the
dollar signs (owner screenshot, 2026-12-25). Every education string that
reaches ``st.markdown``/``st.write``/a widget label goes through
:func:`esc` first: ``\\$`` renders as a literal dollar sign.
"""
from __future__ import annotations

import re

_UNESCAPED_DOLLAR = re.compile(r"(?<!\\)\$")


def esc(text) -> str:
    """Escape ``$`` so Streamlit markdown shows literal dollar amounts.

    Idempotent: already-escaped ``\\$`` is left alone. Non-strings are
    stringified. Intentional math is not used anywhere in the curriculum,
    so escaping every dollar is correct here.
    """
    return _UNESCAPED_DOLLAR.sub(r"\\$", str(text))
