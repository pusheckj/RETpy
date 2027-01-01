"""3-way outcome split bar component (Full / Reduced / Depleted).

Pure-HTML builder requires zero Streamlit dependency so it can be unit-tested
and reused independently. The Streamlit wrapper imports ``streamlit`` lazily.

Respects RETpy design and accessibility guidelines:
- Uses theme CSS variables from ``ui/styles/theme.css`` with WCAG AA fallbacks.
- Conveys meaning via text labels, percentages, legend swatches, and distinct
  fill patterns — never color alone.
- Displays percentages only (no raw dollar amounts; safe in ``hide-amounts``).
- Responsive across phone (~390px), tablet (~820px), and desktop (~1440px).
"""

from __future__ import annotations

import html
import math
from typing import Any

# Minimum segment width (%) required before showing an inline percentage label
# directly inside the bar segment (prevents clipping/overlap on narrow widths).
_INLINE_LABEL_MIN_PCT = 14.0

_SEGMENT_SPECS = (
    ("full", "Full spending", "osb-seg--full", "osb-swatch--full"),
    ("cut", "Reduced spending", "osb-seg--cut", "osb-swatch--cut"),
    ("depleted", "Depleted", "osb-seg--depleted", "osb-swatch--depleted"),
)

_COMPONENT_CSS = """<style>
.osb-card {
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
.osb-header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px 12px;
  margin: 0 0 10px 0;
}
.osb-title {
  font-size: var(--mc-sub-fs, 16px);
  font-weight: var(--mc-sub-fw, 600);
  color: var(--mc-ink, #0f172a);
  margin: 0;
  line-height: 1.3;
}
.osb-note {
  font-size: var(--mc-eyebrow-fs, 13px);
  color: var(--mc-muted, #52637a);
  margin: 0;
}
.osb-track {
  display: flex;
  width: 100%;
  height: 32px;
  border-radius: 10px;
  overflow: hidden;
  background: var(--ms-track, rgba(120, 96, 52, 0.14));
  border: 1px solid var(--mc-tile-border, rgba(120, 96, 52, 0.12));
  box-sizing: border-box;
}
.osb-seg {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-width: 0;
  color: #ffffff;
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  overflow: hidden;
  box-sizing: border-box;
}
.osb-seg--full {
  background-color: var(--mc-teal-strong, #0f766e);
}
.osb-seg--cut {
  background-color: var(--ms-warn-ink, #b45309);
  background-image: repeating-linear-gradient(
    -45deg,
    rgba(255, 255, 255, 0.18) 0px,
    rgba(255, 255, 255, 0.18) 4px,
    transparent 4px,
    transparent 8px
  );
}
.osb-seg--depleted {
  background-color: #b91c1c;
  background-image: repeating-linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.22) 0px,
    rgba(255, 255, 255, 0.22) 2px,
    transparent 2px,
    transparent 7px
  );
}
.osb-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  color: var(--mc-muted, #52637a);
  font-size: 13px;
  font-weight: 500;
}
.osb-legend {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px 12px;
  margin: 12px 0 0 0;
  padding: 0;
  list-style: none;
}
.osb-legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: var(--mc-cap-fs, 14px);
  color: var(--mc-ink, #0f172a);
}
.osb-swatch {
  flex: 0 0 14px;
  width: 14px;
  height: 14px;
  border-radius: 4px;
  border: 1px solid rgba(15, 23, 42, 0.18);
  box-sizing: border-box;
}
.osb-swatch--full {
  background-color: var(--mc-teal-strong, #0f766e);
}
.osb-swatch--cut {
  background-color: var(--ms-warn-ink, #b45309);
  background-image: repeating-linear-gradient(
    -45deg,
    rgba(255, 255, 255, 0.28) 0px,
    rgba(255, 255, 255, 0.28) 2px,
    transparent 2px,
    transparent 4px
  );
}
.osb-swatch--depleted {
  background-color: #b91c1c;
  background-image: repeating-linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.30) 0px,
    rgba(255, 255, 255, 0.30) 1.5px,
    transparent 1.5px,
    transparent 4px
  );
}
.osb-legend-text {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 2px 6px;
  width: 100%;
  min-width: 0;
}
.osb-legend-label {
  color: var(--mc-muted, #52637a);
  font-weight: 500;
}
.osb-legend-val {
  color: var(--mc-ink, #0f172a);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
@media (max-width: 480px) {
  .osb-legend {
    grid-template-columns: 1fr;
    gap: 6px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .osb-card,
  .osb-seg {
    transition: none;
    animation: none;
  }
}
</style>"""


def _coerce_non_negative(value: Any) -> float:
    """Convert ``value`` to a finite non-negative float, defaulting safely to 0.0."""
    if isinstance(value, bool) or value is None:
        return 0.0
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(num) or num <= 0.0:
        return 0.0
    return num


def _round_to_tenths_sum_100(values: tuple[float, float, float]) -> tuple[float, float, float]:
    """Round three non-negative percentages summing to 100.0 to 1 decimal place.

    Uses the largest-remainder method in integer tenths (total = 1000) so the
    displayed values are non-negative and sum to exactly 100.0.
    """
    scaled = [v * 10.0 for v in values]
    floors = [int(math.floor(s)) for s in scaled]
    remainder = 1000 - sum(floors)
    order = sorted(range(3), key=lambda idx: (scaled[idx] - floors[idx], -idx), reverse=True)
    for idx in order[:remainder]:
        floors[idx] += 1
    return (floors[0] / 10.0, floors[1] / 10.0, floors[2] / 10.0)


def normalize_outcome_split(
    full_pct: float,
    cut_pct: float,
    depleted_pct: float,
) -> tuple[float, float, float]:
    """Validate and normalize three outcome shares to sum to 100.0 (or all 0.0).

    Non-finite (NaN, Inf), boolean, ``None``, unconvertible, and negative inputs
    are safely clamped to ``0.0``. When all three inputs normalize to zero,
    ``(0.0, 0.0, 0.0)`` is returned to signal an empty state.
    """
    cleaned = (
        _coerce_non_negative(full_pct),
        _coerce_non_negative(cut_pct),
        _coerce_non_negative(depleted_pct),
    )
    total = sum(cleaned)
    if total <= 0.0 or not math.isfinite(total):
        return (0.0, 0.0, 0.0)
    normalized = (
        cleaned[0] * 100.0 / total,
        cleaned[1] * 100.0 / total,
        cleaned[2] * 100.0 / total,
    )
    return _round_to_tenths_sum_100(normalized)


def _format_pct(pct: float) -> str:
    """Format a percentage to one decimal place without currency symbols."""
    return f"{pct:.1f}%"


def build_outcome_split_html(
    full_pct: float,
    cut_pct: float,
    depleted_pct: float,
    *,
    title: str = "Outcome breakdown",
) -> str:
    """Build accessible, responsive HTML for a 3-way outcome split bar.

    Parameters
    ----------
    full_pct, cut_pct, depleted_pct:
        Outcome shares (percentages). Safely clamped and normalized to sum to
        ``100.0%`` (or rendered as an empty state when total <= 0).
    title:
        Heading displayed above the bar and included in the ``aria-label``.

    Returns
    -------
    str
        Self-contained HTML + scoped CSS string. Contains percentages only
        (never raw dollar amounts).
    """
    safe_title = html.escape(str(title), quote=True)
    shares = normalize_outcome_split(full_pct, cut_pct, depleted_pct)
    has_data = sum(shares) > 0.0

    if has_data:
        aria_summary = (
            f"{safe_title}: "
            f"Full spending {_format_pct(shares[0])}, "
            f"Reduced spending {_format_pct(shares[1])}, "
            f"Depleted {_format_pct(shares[2])}."
        )
        segments_html = []
        for (_, label, seg_cls, _), pct in zip(_SEGMENT_SPECS, shares):
            if pct <= 0.0:
                continue
            pct_str = _format_pct(pct)
            inline_text = (
                f'<span aria-hidden="true">{pct_str}</span>'
                if pct >= _INLINE_LABEL_MIN_PCT
                else ""
            )
            seg_title = html.escape(f"{label}: {pct_str}", quote=True)
            segments_html.append(
                f'<div class="osb-seg {seg_cls}" '
                f'style="width: {pct:.1f}%;" '
                f'title="{seg_title}">'
                f"{inline_text}</div>"
            )
        bar_inner = "".join(segments_html)
    else:
        aria_summary = f"{safe_title}: no outcome data available."
        bar_inner = '<div class="osb-empty">No outcome data available</div>'

    legend_items = []
    for (_, label, _, swatch_cls), pct in zip(_SEGMENT_SPECS, shares):
        pct_str = _format_pct(pct)
        legend_items.append(
            '<li class="osb-legend-item">'
            f'<span class="osb-swatch {swatch_cls}" aria-hidden="true"></span>'
            '<span class="osb-legend-text">'
            f'<span class="osb-legend-label">{html.escape(label)}</span>'
            f'<span class="osb-legend-val">{pct_str}</span>'
            "</span></li>"
        )
    legend_html = "".join(legend_items)

    return (
        f"{_COMPONENT_CSS}\n"
        '<section class="osb-card">\n'
        '  <div class="osb-header">\n'
        f'    <h4 class="osb-title">{safe_title}</h4>\n'
        '    <span class="osb-note">Share of scenarios</span>\n'
        "  </div>\n"
        f'  <div class="osb-track" role="img" aria-label="{aria_summary}">'
        f"{bar_inner}</div>\n"
        f'  <ul class="osb-legend">{legend_html}</ul>\n'
        "</section>"
    )


def render_outcome_split_bar(
    full_pct: float,
    cut_pct: float,
    depleted_pct: float,
    *,
    title: str = "Outcome breakdown",
    st_module: Any | None = None,
) -> str:
    """Render the 3-way outcome split bar inside Streamlit.

    Imports ``streamlit`` lazily unless ``st_module`` is provided (useful for
    unit tests without a running Streamlit runtime). Returns the rendered HTML.
    """
    markup = build_outcome_split_html(
        full_pct,
        cut_pct,
        depleted_pct,
        title=title,
    )
    st = st_module
    if st is None:
        import streamlit as st  # noqa: PLC0415
    st.markdown(markup, unsafe_allow_html=True)
    return markup
