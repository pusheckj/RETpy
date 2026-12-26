"""Accessibility pins: WCAG AA contrast for the design tokens, visible
keyboard focus, 44px touch targets, reduced-motion handling.

Found by audit: --mc-muted (#64748b) was 3.5-3.9:1 on the cream/sidebar
backgrounds and --mc-teal (#0d9488) 3.0-3.7:1 as text (and under white
button text); the button focus outline was removed for :focus-visible too,
leaving keyboard users with no visible focus; top-card pills were 36-40px.
"""
import os
import re

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = open(os.path.join(_ROOT, "ui", "styles", "theme.css"), encoding="utf-8").read()
TOGGLE = open(os.path.join(_ROOT, "ui", "components", "theme_toggle.py"),
              encoding="utf-8").read()


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _token(name: str, source: str = CSS) -> str:
    m = re.search(rf"--mc-{name}:\s*(#[0-9a-fA-F]{{6}})", source)
    assert m, f"--mc-{name} token missing"
    return m.group(1)


def test_text_tokens_meet_aa_on_light_backgrounds():
    for token in ("ink", "muted", "teal"):
        for bg in ("bg", "sidebar-bg", "tile"):
            ratio = _contrast(_token(token), _token(bg))
            assert ratio >= 4.5, f"--mc-{token} on --mc-{bg}: {ratio:.2f}:1"


def test_white_button_text_meets_aa_on_teal():
    assert _contrast("#ffffff", _token("teal")) >= 4.5


def test_dark_mode_tokens_meet_aa():
    dark = TOGGLE.split("_DARK_CSS", 1)[1]
    for token in ("ink", "muted", "teal"):
        for bg in ("bg", "sidebar-bg", "tile"):
            ratio = _contrast(_token(token, dark), _token(bg, dark))
            assert ratio >= 4.5, f"dark --mc-{token} on --mc-{bg}: {ratio:.2f}:1"


def test_keyboard_focus_is_visible():
    # A :focus-visible ring must exist and win over the outline:none rule
    # (it is appended after it in the file).
    ring = CSS.rfind(":focus-visible")
    assert ring > CSS.find("outline: none !important")
    block = CSS[ring:ring + 2000]
    assert "outline: 3px solid var(--mc-teal)" in block
    for sel in (".stButton > button:focus-visible", "a:focus-visible",
                '[role="slider"]:focus-visible'):
        assert sel in CSS


def test_touch_targets_at_least_44px():
    assert re.search(r"st-key-mc-topbar.*stButtonGroup.*button \{ min-height: 44px",
                     CSS, re.S)
    assert re.search(r"stPopoverButton.*min-height: 44px", CSS, re.S)
    assert re.search(r'\[role="slider"\] \{\s*height: 24px', CSS)


def test_reduced_motion_respected():
    assert CSS.count("prefers-reduced-motion: reduce") >= 2
    anim = open(os.path.join(_ROOT, "ui", "components", "animations.py"),
                encoding="utf-8").read()
    assert "prefers-reduced-motion" in anim
