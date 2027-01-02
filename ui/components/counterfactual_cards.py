"""Inline counterfactual comparison cards component.

Shows a row of "what if" comparisons against the current plan. The pure-HTML
builder has zero Streamlit dependency so it can be unit-tested and reused
independently; the Streamlit wrapper imports ``streamlit`` lazily.

Each card takes a plain mapping with these keys (all optional except ``title``):

``title``
    Card heading, e.g. ``"Retire two years later"``.
``description``
    One-line explanation shown under the heading.
``delta``
    Signed dollar change in the end state (positive is better for the user,
    negative is worse). Rendered with an explicit sign and masked as
    ``$•••`` when ``hide_amounts`` is on.
``delta_pp``
    Signed change in success probability, in percentage points. Always
    visible, including under hide-amounts, because it is not a dollar figure.
``end_delta_label``
    Label describing what ``delta`` measures, default ``"End balance change"``.

Respects RETpy design and accessibility guidelines:
- Theme CSS variables from ``ui/styles/theme.css`` with WCAG AA fallbacks.
- Direction is stated in words ("Better off", "Worse off", "No change") and
  with explicit +/- signs, so meaning is never conveyed by color alone.
- Cards are non-interactive but keep a >=44px minimum height so they remain
  comfortable targets if they are later wrapped in a button.
- Responsive grid across phone (~390px), tablet (~820px), and desktop
  (~1440px) widths, with no horizontal overflow.
"""

from __future__ import annotations

import html
import math
from typing import Any

MASK = "•••"

_DEFAULT_END_LABEL = "End balance change"
_PP_LABEL = "Success chance"

_COMPONENT_CSS = """<style>
.cfc-panel {
  box-sizing: border-box;
  width: 100%;
  max-width: 100%;
  background: var(--mc-tile, #ffffff);
  border: 1px solid var(--mc-tile-border, rgba(120, 96, 52, 0.12));
  border-radius: var(--mc-radius-card, 16px);
  padding: var(--mc-card-pad, 16px);
  color: var(--mc-ink, #0f172a);
  font-family: inherit;
  overflow-wrap: anywhere;
}
.cfc-title {
  font-size: var(--mc-sub-fs, 16px);
  font-weight: var(--mc-sub-fw, 600);
  color: var(--mc-ink, #0f172a);
  margin: 0 0 12px 0;
  line-height: 1.3;
}
.cfc-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.cfc-card {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  min-height: 44px;
  padding: 12px 14px;
  background: var(--mc-bg, #fdfdfb);
  border: 1px solid var(--mc-tile-border, rgba(120, 96, 52, 0.12));
  border-radius: var(--mc-radius-card, 16px);
}
.cfc-card-title {
  margin: 0;
  font-size: var(--mc-cap-fs, 14px);
  font-weight: 700;
  color: var(--mc-ink, #0f172a);
  line-height: 1.35;
}
.cfc-desc {
  margin: 0;
  font-size: var(--mc-eyebrow-fs, 13px);
  color: var(--mc-muted, #52637a);
  line-height: 1.4;
}
.cfc-badge {
  align-self: flex-start;
  display: inline-block;
  margin: 0;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.2;
  color: #ffffff;
}
.cfc-badge--better {
  background-color: var(--mc-teal-strong, #0f766e);
}
.cfc-badge--worse {
  background-color: #b91c1c;
}
.cfc-badge--same {
  background-color: #334155;
}
.cfc-metrics {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0;
}
.cfc-metric {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 2px 10px;
  min-width: 0;
}
.cfc-metric-label {
  margin: 0;
  font-size: var(--mc-eyebrow-fs, 13px);
  font-weight: 500;
  color: var(--mc-muted, #52637a);
}
.cfc-metric-value {
  margin: 0;
  font-size: var(--mc-cap-fs, 14px);
  font-weight: 700;
  color: var(--mc-ink, #0f172a);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.cfc-empty {
  margin: 0;
  font-size: var(--mc-cap-fs, 14px);
  color: var(--mc-muted, #52637a);
}
@media (max-width: 480px) {
  .cfc-grid {
    grid-template-columns: 1fr;
  }
}
@media (prefers-reduced-motion: reduce) {
  .cfc-panel,
  .cfc-card {
    transition: none;
    animation: none;
  }
}
</style>"""


def _coerce_signed(value: Any) -> float | None:
    """Return ``value`` as a finite float, or ``None`` when it is not a number."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return num


def _is_zero(value: float) -> bool:
    """True when ``value`` rounds to zero at the displayed precision."""
    return abs(value) < 0.05


def format_delta_money(delta: float, *, hide_amounts: bool = False) -> str:
    """Format a signed dollar delta with an explicit sign.

    Positive values read ``+$1,234``, negative values ``-$1,234`` and zero
    reads ``$0``. With ``hide_amounts`` the digits become ``$•••`` while the
    sign is kept, since the sign reveals direction, not a dollar amount.
    """
    if _is_zero(delta):
        return "$0"
    sign = "+" if delta > 0 else "-"
    if hide_amounts:
        return f"{sign}${MASK}"
    return f"{sign}${abs(delta):,.0f}"


def format_delta_pp(delta_pp: float) -> str:
    """Format a signed percentage-point delta with an explicit sign."""
    if _is_zero(delta_pp):
        return "0.0 pp"
    return f"{delta_pp:+.1f} pp"


def _direction(delta: float | None, delta_pp: float | None) -> str | None:
    """Return ``"better"``, ``"worse"``, ``"same"`` or ``None`` for no signal.

    The percentage-point delta wins when present because it is the headline
    "odds of success" number; otherwise the dollar delta decides.
    """
    basis = delta_pp if delta_pp is not None else delta
    if basis is None:
        return None
    if _is_zero(basis):
        return "same"
    return "better" if basis > 0 else "worse"


_DIRECTION_TEXT = {
    "better": "Better off",
    "worse": "Worse off",
    "same": "No change",
}


def _metric_row(label: str, value: str) -> str:
    return (
        '<div class="cfc-metric">'
        f'<dt class="cfc-metric-label">{html.escape(label)}</dt>'
        f'<dd class="cfc-metric-value">{value}</dd>'
        "</div>"
    )


def _render_card(card: Any, *, hide_amounts: bool) -> str | None:
    """Render one card, or ``None`` when the entry is unusable."""
    if not isinstance(card, dict):
        return None
    title = card.get("title")
    title_text = "" if title is None else str(title).strip()
    if not title_text:
        return None

    delta = _coerce_signed(card.get("delta"))
    delta_pp = _coerce_signed(card.get("delta_pp"))
    direction = _direction(delta, delta_pp)

    parts = [
        '<li class="cfc-card">',
        f'<h4 class="cfc-card-title">{html.escape(title_text, quote=True)}</h4>',
    ]

    description = card.get("description")
    if description is not None and str(description).strip():
        parts.append(f'<p class="cfc-desc">{html.escape(str(description).strip(), quote=True)}</p>')

    if direction is not None:
        parts.append(
            f'<p class="cfc-badge cfc-badge--{direction}">{_DIRECTION_TEXT[direction]}</p>'
        )

    metrics: list[str] = []
    if delta is not None:
        end_label = card.get("end_delta_label")
        end_label_text = (
            str(end_label).strip() if end_label is not None else ""
        ) or _DEFAULT_END_LABEL
        metrics.append(
            _metric_row(
                end_label_text,
                html.escape(format_delta_money(delta, hide_amounts=hide_amounts), quote=True),
            )
        )
    if delta_pp is not None:
        metrics.append(_metric_row(_PP_LABEL, html.escape(format_delta_pp(delta_pp), quote=True)))

    if metrics:
        parts.append(f'<dl class="cfc-metrics">{"".join(metrics)}</dl>')

    parts.append("</li>")
    return "".join(parts)


def build_counterfactual_cards_html(
    cards: Any,
    *,
    hide_amounts: bool = False,
    title: str = "What if?",
    empty_message: str = "No comparisons to show yet",
) -> str:
    """Build accessible, responsive HTML for inline comparison cards.

    Parameters
    ----------
    cards:
        Iterable of card mappings (see the module docstring for keys).
        Entries that are not mappings, or that have no usable ``title``,
        are skipped. ``None`` and an empty iterable render the empty state.
    hide_amounts:
        When true, dollar values are masked as ``$•••`` while percentage-point
        deltas stay visible.
    title:
        Heading for the panel; also used in the section ``aria-label``.
    empty_message:
        Text shown when there is nothing to compare.

    Returns
    -------
    str
        Self-contained HTML + scoped CSS string.
    """
    safe_title = html.escape(str(title), quote=True)

    rendered: list[str] = []
    if cards is not None:
        try:
            entries = list(cards)
        except TypeError:
            entries = []
        for card in entries:
            markup = _render_card(card, hide_amounts=hide_amounts)
            if markup is not None:
                rendered.append(markup)

    if rendered:
        body = '<ul class="cfc-grid" role="list">' f'{"".join(rendered)}</ul>'
    else:
        body = f'<p class="cfc-empty">{html.escape(str(empty_message), quote=True)}</p>'

    return (
        f"{_COMPONENT_CSS}\n"
        f'<section class="cfc-panel" aria-label="{safe_title}">\n'
        f'  <h3 class="cfc-title">{safe_title}</h3>\n'
        f"  {body}\n"
        "</section>"
    )


def render_counterfactual_cards(
    cards: Any,
    *,
    hide_amounts: bool = False,
    title: str = "What if?",
    empty_message: str = "No comparisons to show yet",
    st_module: Any | None = None,
) -> str:
    """Render the comparison cards inside Streamlit.

    Imports ``streamlit`` lazily unless ``st_module`` is provided (useful for
    unit tests without a running Streamlit runtime). Returns the HTML string.
    """
    markup = build_counterfactual_cards_html(
        cards,
        hide_amounts=hide_amounts,
        title=title,
        empty_message=empty_message,
    )
    st = st_module
    if st is None:
        import streamlit as st  # noqa: PLC0415
    st.markdown(markup, unsafe_allow_html=True)
    return markup
