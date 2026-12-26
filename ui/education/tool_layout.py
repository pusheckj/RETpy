"""Shared layout for the five flagship Learn tools.

Every tool renders through ``render_tool_layout`` so the five tools share
one chart/result style instead of inventing five:

    left: assumptions and controls   centre: primary chart/projection
    right: key results               bottom: tables, methodology, caveats

Streamlit columns narrow rather than stack on a phone, so below the
desktop breakpoint the layout renders in one column in reading order --
key result first, then chart, then controls, then detail -- which is the
order the specification asks for on mobile. Width cannot be detected
server-side; callers that know (tests, embeds) pass ``stacked=True`` and
the dashboard defaults to the column layout, whose columns the theme
already wraps on narrow screens.

Provenance is part of the layout, not decoration: every assumption is
labelled user-provided, RETpy-derived, or illustrative, and every money
figure carries its basis (nominal vs today's dollars). Tools pass
``Assumption`` rows; the layout renders the labels beside the controls.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from education.md import esc


class InputSource(Enum):
    USER = "Your input"
    RETPY = "From your RETpy plan"
    ILLUSTRATIVE = "Illustrative default"


class DollarBasis(Enum):
    NOMINAL = "Nominal dollars (not inflation-adjusted)"
    REAL = "Today's dollars (inflation-adjusted)"

    @property
    def short(self) -> str:
        return "nominal" if self is DollarBasis.NOMINAL else "today's dollars"


@dataclass(frozen=True)
class Assumption:
    label: str
    value: str
    source: InputSource = InputSource.ILLUSTRATIVE
    note: str = ""

    def line(self) -> str:
        text = f"{self.label}: {self.value} ({self.source.value})"
        return f"{text} — {self.note}" if self.note else text


def basis_caption(basis: DollarBasis, period: str = "") -> str:
    """Caption every chart/table must carry: basis + projection period."""
    text = f"All figures in {basis.value.lower()}."
    return f"{text} {period}".strip() if period else text


def probability_caption(simulations: int, basis: str = "") -> str:
    """Monte Carlo wording: a model share, never a certainty."""
    text = (f"Based on {simulations:,} simulated paths. A success rate is "
            "the share of modelled paths that lasted; it is not a "
            "guarantee or a prediction.")
    return f"{text} {basis}".strip() if basis else text


def render_assumptions(st, assumptions) -> None:
    """Assumption rows with provenance labels, beside the controls."""
    for assumption in assumptions or ():
        st.markdown(esc(f"- {assumption.line()}"))


def render_tool_layout(st, *, title: str, purpose: str = "",
                       key_output: str = "",
                       assumptions: Callable | None = None,
                       analysis: Callable | None = None,
                       results: Callable | None = None,
                       detail: Callable | None = None,
                       stacked: bool = False) -> None:
    """Render one flagship tool in the shared layout.

    Callbacks take no arguments and render into the current container.
    Any slot may be omitted while a tool is being built; the headings
    still render so the shape of the finished tool is visible and no
    slot silently disappears.
    """
    st.subheader(esc(title))
    if purpose:
        st.markdown(esc(purpose))
    if key_output:
        st.markdown(f"**Key output:** {esc(key_output)}")

    def _slot(heading, callback, empty):
        st.markdown(f"**{esc(heading)}**")
        if callback is not None:
            callback()
        elif empty:
            st.caption(empty)

    if stacked:
        # Mobile reading order: result near the top (spec section 4).
        _slot("Key results", results, "Results appear here.")
        _slot("Analysis", analysis, "Chart appears here.")
        _slot("Assumptions and controls", assumptions,
              "Controls appear here.")
    else:
        left, centre, right = st.columns([1, 2, 1])
        with left:
            _slot("Assumptions and controls", assumptions,
                  "Controls appear here.")
        with centre:
            _slot("Analysis", analysis, "Chart appears here.")
        with right:
            _slot("Key results", results, "Results appear here.")
    if detail is not None:
        with st.expander("Detailed tables, methodology, and caveats"):
            detail()
