"""Learn rendering regressions (owner screenshot 2026-12-25).

Dollar amounts in lesson prose rendered as green KaTeX math spans because
Streamlit treats ``$...$`` as math; body text was oversized; scrolling text
showed through the transparent header under Cloud's toolbar.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.dashboard import ACCESSIBILITY_CSS
from education.md import esc

ROOT = Path(__file__).resolve().parents[1]
UNESCAPED = re.compile(r"(?<!\\)\$")


def test_esc_escapes_dollar_amounts():
    text = "owns a $500,000 home, $700,000 in accounts"
    assert esc(text) == r"owns a \$500,000 home, \$700,000 in accounts"
    assert not UNESCAPED.search(esc(text))


def test_esc_idempotent_and_stringifies():
    assert esc(r"already \$5") == r"already \$5"
    assert esc(esc("$5 and $6")) == esc("$5 and $6")
    assert esc(42) == "42"
    assert esc("no dollars") == "no dollars"


def _all_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for value in obj.values():
            yield from _all_strings(value)
    elif isinstance(obj, list | tuple):
        for value in obj:
            yield from _all_strings(value)


def test_every_curriculum_string_escapes_clean():
    """All 42 lessons + glossary: after esc(), no unescaped $ remains,
    so no string can open a KaTeX span."""
    from education.content_mvp import GLOSSARY as G1
    from education.content_mvp import MODULES as M1
    from education.content_mvp2 import GLOSSARY as G2
    from education.content_mvp2 import MODULES as M2

    strings = [s for s in _all_strings([M1, M2, G1, G2]) if "$" in s]
    assert len(strings) > 100  # the curriculum really is full of amounts
    for s in strings:
        assert not UNESCAPED.search(esc(s)), s[:80]


def test_education_render_sites_escape():
    """No education module passes raw content to markdown/write: every
    st.markdown/st.write call site either uses esc() or a literal."""
    for path in sorted((ROOT / "ui" / "education").glob("*.py")):
        if path.name in ("md.py", "content_mvp.py", "content_mvp2.py"):
            continue
        import ast

        source = path.read_text()
        for node in ast.walk(ast.parse(source)):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("markdown", "write")):
                continue
            if any(kw.arg == "unsafe_allow_html" for kw in node.keywords):
                continue
            segment = ast.get_source_segment(source, node) or ""
            first = node.args[0] if node.args else None
            literal = isinstance(first, ast.Constant) and isinstance(first.value, str)
            assert literal or "esc(" in segment, f"{path.name}: {segment[:80]}"


def test_type_scale_scoped_and_phone_sized():
    assert ".st-key-mc-education-root" in ACCESSIBILITY_CSS
    assert "font-size: 17px" in ACCESSIBILITY_CSS       # desktop body
    assert "font-size: 16px" in ACCESSIBILITY_CSS       # phone body
    assert "1.15rem" not in ACCESSIBILITY_CSS           # old inflated scale
    assert "min-height: 3rem" in ACCESSIBILITY_CSS      # large controls kept


def test_header_band_opaque():
    css = (ROOT / "ui" / "styles" / "theme.css").read_text()
    assert '[data-testid="stHeader"] {\n    background: var(--mc-bg) !important;\n}' in css
