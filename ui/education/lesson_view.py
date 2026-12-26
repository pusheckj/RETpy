"""Lesson renderer: the brief's 8-step teaching structure, accessible layout.

Content comes from ``education.content_mvp`` (plain dicts) when present; every
section degrades gracefully when a field is missing. Knowledge-check feedback
uses words and symbols, never color alone. Visualizations always carry their
text description so meaning never depends on seeing a chart.
"""
from __future__ import annotations

from education.md import esc

STEP_TITLES = [
    ("concept", "1. The idea, in plain English"),
    ("why_it_matters", "2. Why it matters for your retirement"),
    ("example", "3. A practical example"),
    ("visualization", "4. See it"),
    ("experiment", "5. Try it yourself"),
    ("connect", "6. Connect it to your finances"),
    ("knowledge_checks", "7. Check your understanding"),
    ("summary", "8. Summary"),
]


def lesson_sections(lesson: dict) -> list[tuple[str, str, object]]:
    """Ordered (key, title, body) sections present in ``lesson``."""
    return [(k, t, lesson[k]) for k, t in STEP_TITLES if lesson.get(k)]


def check_answer(check: dict, chosen_index: int) -> tuple[bool, str]:
    """(correct, feedback) for a knowledge check; feedback explains either way."""
    options = check.get("options", [])
    if not 0 <= chosen_index < len(options):
        raise ValueError("chosen_index out of range for this check")
    correct = chosen_index == check.get("correct_index")
    verdict = "Correct." if correct else "Not quite."
    return correct, f"{verdict} {check.get('explanation', '')}".strip()


def summary_lines(summary) -> list[str]:
    """Normalize a summary dict/str into labeled lines."""
    if isinstance(summary, str):
        return [summary]
    labels = [
        ("learned", "What you learned"),
        ("why_it_matters", "Why it matters"),
        ("can_evaluate", "You can now evaluate"),
    ]
    return [f"**{label}:** {summary[key]}" for key, label in labels if summary.get(key)]


def _render_visualization(st, viz) -> None:
    if isinstance(viz, str):
        st.markdown(esc(viz))
        return
    if viz.get("title"):
        st.markdown(f"**{esc(viz['title'])}**")
    # Diagram first; alt text stays as the caption so meaning never
    # depends on seeing the chart. The long description is not repeated
    # when a diagram draws; it is the fallback when none does.
    drawn = False
    try:
        from education.diagrams import render_diagram
    except Exception:
        try:
            from diagrams import render_diagram  # type: ignore
        except Exception:
            render_diagram = None
    if render_diagram is not None:
        try:
            drawn = render_diagram(st, viz)
        except Exception:
            drawn = False
    if not drawn:
        if viz.get("description"):
            st.markdown(esc(viz["description"]))
        data = viz.get("data") or viz.get("series")
        if data:
            st.json(data)  # data fallback; not markdown, no $ math
    if viz.get("alt_text"):
        st.caption(esc(viz["alt_text"]))


# Lessons whose experiment maps onto a real exercise (exercises.py, which
# calls the existing engines). Other lessons render their sandbox inputs
# with the observe prompt; no arithmetic is invented for them here.
LESSON_EXERCISES = {
    "account-types-and-taxes": "categorize-accounts",
    "guaranteed-income-and-home-equity": "income-statement",
    "sources-of-retirement-income": "income-statement",
    "cash-flow-and-income-gaps": "income-statement",
    "diversification-allocation-rebalancing": "allocation",
    "risk-return-compounding-in-retirement": "allocation",
    "what-inflation-is": "inflation",
    "inflation-compounds": "inflation",
    "fixed-income-and-healthcare-inflation": "inflation",
    "withdrawal-rate-and-4-percent-rule": "withdrawal-rate",
    "sequence-risk-and-depletion": "sequence-risk",
}


def _render_body(st, body) -> None:
    """Render a lesson step body: plain text, or a content dict
    (example {title, body}; connect {prompt, fallback})."""
    if isinstance(body, dict):
        if body.get("title"):
            st.markdown(f"**{esc(body['title'])}**")
        for field in ("body", "prompt", "fallback"):
            if body.get(field):
                st.markdown(esc(body[field]))
        return
    st.markdown(esc(body))


def _render_experiment(st, lesson, experiment) -> None:
    if isinstance(experiment, str):
        st.markdown(esc(experiment))
        return
    if experiment.get("title"):
        st.markdown(f"**{esc(experiment['title'])}**")
    if experiment.get("instructions"):
        st.markdown(esc(experiment["instructions"]))
    st.caption("Hypothetical exercise. It cannot change your saved plan.")
    exercise_id = (experiment.get("exercise_id") or lesson.get("exercise_id")
                   or LESSON_EXERCISES.get(lesson.get("id")))
    if exercise_id:
        try:
            from education.exercises import render_exercise
        except Exception:
            try:
                from exercises import render_exercise  # type: ignore
            except Exception:
                render_exercise = None
        if render_exercise is not None:
            render_exercise(exercise_id)
            if experiment.get("observe"):
                st.markdown(f"**What to observe:** {esc(experiment['observe'])}")
            return
    # No mapped exercise: sandbox inputs only, hypothetical, no invented math.
    for field in experiment.get("inputs", []):
        st.number_input(
            field.get("label", field.get("name", "Value")),
            value=float(field.get("default", 0)),
            min_value=float(field["minimum"]) if field.get("minimum") is not None else None,
            max_value=float(field["maximum"]) if field.get("maximum") is not None else None,
            key=f"exp-{lesson.get('id')}-{field.get('name')}",
        )
    if experiment.get("observe"):
        st.markdown(f"**What to observe:** {esc(experiment['observe'])}")


def render_lesson(lesson: dict, *, progress=None, on_complete=None, on_check=None) -> None:
    """Render one lesson. ``progress`` is a mutable set-like of completed
    lesson ids (or None); ``on_complete(lesson_id)`` records completion."""
    import streamlit as st

    st.header(esc(lesson.get("title", "Lesson")))
    minutes = lesson.get("minutes")
    if minutes:
        st.caption(f"About {minutes} minutes. Take it at your own pace.")
    if lesson.get("covers"):
        st.markdown("**This lesson covers:** " + esc(", ".join(lesson["covers"])))

    for key, title, body in lesson_sections(lesson):
        st.subheader(title)
        if key == "visualization":
            _render_visualization(st, body)
        elif key == "connect":
            try:
                from education.profile_context import render_connect
                render_connect(st, lesson)
            except Exception:
                _render_body(st, body)
        elif key == "experiment":
            _render_experiment(st, lesson, body)
        elif key == "knowledge_checks":
            for i, check in enumerate(body):
                st.markdown(f"**Question {i + 1}.** {esc(check.get('question', ''))}")
                options = [esc(o) for o in check.get("options", [])]
                choice = st.radio(
                    "Choose one answer",
                    options,
                    index=None,
                    key=f"check-{lesson.get('id')}-{i}",
                )
                if choice is not None:
                    correct, feedback = check_answer(
                        check, options.index(choice)
                    )
                    st.markdown(esc(feedback))
                    if on_check is not None:
                        on_check(lesson.get("id"), correct)
        elif key == "summary":
            for line in summary_lines(body):
                st.markdown(esc(line))
        else:
            _render_body(st, body)

    if lesson.get("source_ids"):
        try:
            from education.registry import get_registry
            registry = get_registry()
            lines = []
            for source_id in lesson["source_ids"]:
                src = registry.source(source_id)
                if src:
                    lines.append(f"- [{src.get('publisher', '')}: {src.get('title', '')}]"
                                 f"({src.get('url', '')}) — {src.get('applies', '')}")
            if lines:
                st.markdown(esc("**Sources**\n" + "\n".join(lines)))
        except Exception:
            pass
    if lesson.get("glossary_terms"):
        st.markdown("**Words used here:** " + esc(", ".join(lesson["glossary_terms"])))
    if on_complete is not None:
        done = progress is not None and lesson.get("id") in progress
        label = "Completed ✓ — mark again" if done else "Mark this lesson complete"
        if st.button(label, key=f"complete-{lesson.get('id')}"):
            on_complete(lesson.get("id"))
            st.markdown("✓ Lesson marked complete. Well done.")
