"""Standard topic template renderer (spec section 3).

Every topic renders the same shape, so agents do not invent a different
experience per module:

    SECTION · TOPIC 08
    <the practical question>
    Why this matters          (Understand)
    Explore the impact        (Explore: flagship tool / analysis callback)
    What to examine
    Interpretation            (Evaluate)
    Further detail            (optional depth, sources, reference lessons)
    Related topics

No mandatory quiz, no score, no completion gate. Readers may skip
straight to the analysis: the tool slot renders whether or not the
context above it was read, and related topics are plain navigation.
"""
from __future__ import annotations

from collections.abc import Callable

from education.md import esc
from education.topics import TOPICS_BY_ID, Topic, tool_for_topic, tool_renderer


def topic_sections(topic: Topic) -> list[tuple[str, str]]:
    """Ordered (key, heading) template sections for a topic. Pure."""
    return [
        ("question", topic.question),
        ("context", "Why this matters"),
        ("analysis", "Explore the impact"),
        ("examine", "What to examine"),
        ("interpretation", "Interpretation"),
        ("detail", "Further detail"),
        ("related", "Related topics"),
    ]


def render_topic(st, topic: Topic, *,
                 analysis: Callable | None = None,
                 detail: Callable | None = None,
                 on_navigate: Callable | None = None,
                 legacy_titles: dict | None = None) -> None:
    """Render one topic. ``analysis(st, topic)`` overrides the tool slot;
    otherwise a registered flagship-tool renderer is used, and until one
    registers the slot states the tool's purpose/inputs/outputs plainly
    rather than showing invented results."""
    tool = tool_for_topic(topic)
    st.caption(esc(topic.eyebrow.upper()))
    st.header(esc(topic.title))
    st.markdown(f"**{esc(topic.question)}**")

    st.subheader("Why this matters")
    st.markdown(esc(topic.context))

    st.subheader("Explore the impact")
    if topic.analysis_prompt:
        st.markdown(esc(topic.analysis_prompt))
    renderer = analysis or tool_renderer(topic.tool_id)
    if renderer is not None:
        renderer(st, topic)
    else:
        st.markdown(esc(
            f"The {tool.title} supports this topic. {tool.purpose}"))
        if tool.inputs:
            st.markdown(esc("**You will be able to adjust:** "
                            + ", ".join(tool.inputs) + "."))
        if tool.outputs:
            st.markdown(esc("**It will show:** "
                            + ", ".join(tool.outputs) + "."))
        st.caption("This analysis is being built; no illustrative results "
                   "are shown in its place.")

    st.subheader("What to examine")
    for item in topic.examine:
        st.markdown(esc(f"- {item}"))

    st.subheader("Interpretation")
    st.markdown(esc(topic.interpretation))
    if topic.cannot_conclude:
        st.markdown(esc("**What this does not show:** "
                        + " ".join(topic.cannot_conclude)))
    if topic.assumptions_note:
        st.caption(esc("Assumptions: " + topic.assumptions_note))
    st.markdown(f"**Key output:** {esc(topic.key_output)}")

    with st.expander("Further detail"):
        if topic.further_detail:
            st.markdown(esc(topic.further_detail))
        if detail is not None:
            detail(st, topic)
        if topic.legacy_lessons:
            titles = legacy_titles or {}
            names = [titles.get(lesson_id, lesson_id)
                     for lesson_id in topic.legacy_lessons]
            st.markdown(esc(
                "Reference lessons covering this ground: "
                + "; ".join(names)
                + ". They remain available in the reference library below."))
        if topic.sources:
            st.markdown(esc("Sources: " + ", ".join(topic.sources)))

    related = [TOPICS_BY_ID[r] for r in topic.related if r in TOPICS_BY_ID]
    if related:
        st.subheader("Related topics")
        columns = st.columns(min(len(related), 3))
        for column, other in zip(columns, related, strict=False):
            label = (f"{other.number}. {other.title}" if other.number
                     else other.title)
            if column.button(label, key=f"topic-related-{topic.id}-{other.id}"):
                if on_navigate is not None:
                    on_navigate(other.id)
