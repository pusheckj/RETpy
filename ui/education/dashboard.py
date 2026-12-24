"""Retirement Education Mode dashboard, navigation, progress, accessibility.

Free navigation: no module must be finished before another opens. Progress is
a plain dict in session state (``education_progress``) so it survives reruns
and can be persisted by the architect's progress layer when present; this
module never touches the user's financial profile.
"""
from __future__ import annotations

PROGRESS_KEY = "education_progress"

# Large type, generous spacing, strong contrast, large controls. Scoped to
# education screens by injecting only when the dashboard renders.
ACCESSIBILITY_CSS = """
<style>
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {
  font-size: 1.15rem; line-height: 1.65; }
[data-testid="stMarkdownContainer"] h1 { font-size: 2.4rem; }
[data-testid="stMarkdownContainer"] h2 { font-size: 1.8rem; margin-top: 1.6rem; }
[data-testid="stMarkdownContainer"] h3 { font-size: 1.45rem; margin-top: 1.3rem; }
.stButton button, .stRadio label, .stSelectbox div[data-baseweb="select"] {
  font-size: 1.1rem; min-height: 3rem; }
.stRadio label { padding: 0.45rem 0; }
</style>
"""


def load_modules() -> list[dict]:
    """Curriculum modules if the content group is present, else []."""
    for path in ("education.content_mvp", "content_mvp"):
        try:
            module = __import__(path, fromlist=["MODULES"])
            return list(getattr(module, "MODULES", []) or [])
        except Exception:
            continue
    return []


def load_glossary() -> list[dict]:
    for path in ("education.content_mvp", "content_mvp"):
        try:
            module = __import__(path, fromlist=["GLOSSARY"])
            return list(getattr(module, "GLOSSARY", []) or [])
        except Exception:
            continue
    return []


def empty_progress() -> dict:
    return {"completed_lessons": [], "started_modules": [], "checks_done": 0}


def module_progress(module: dict, progress: dict) -> tuple[int, int]:
    """(completed, total) lessons in a module."""
    done = set(progress.get("completed_lessons", []))
    lessons = module.get("lessons", [])
    return sum(1 for l in lessons if l.get("id") in done), len(lessons)


def overall_progress(modules: list[dict], progress: dict) -> tuple[int, int, float]:
    """(completed, total, fraction) across modules; fraction 0 when empty."""
    pairs = [module_progress(m, progress) for m in modules]
    done, total = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
    return done, total, (done / total if total else 0.0)


def next_lesson(modules: list[dict], progress: dict):
    """First incomplete (module, lesson) in curriculum order, or None."""
    done = set(progress.get("completed_lessons", []))
    for module in modules:
        for lesson in module.get("lessons", []):
            if lesson.get("id") not in done:
                return module, lesson
    return None


def progress_sentence(modules: list[dict], progress: dict) -> str:
    """Progress in words, not color or a bare bar."""
    done, total, frac = overall_progress(modules, progress)
    if total == 0:
        return "Lessons are being prepared."
    if done == 0:
        return f"You have {total} lessons to explore. Start anywhere; there is no required order."
    if done == total:
        return f"✓ All {total} lessons complete. Revisit any lesson whenever you like."
    return f"You have completed {done} of {total} lessons ({frac:.0%}). Keep going at your own pace."


def search_glossary(glossary: list[dict], query: str) -> list[dict]:
    q = query.strip().lower()
    if not q:
        return list(glossary)
    return [
        g for g in glossary
        if q in g.get("term", "").lower() or q in g.get("definition", "").lower()
    ]


def _get_progress(st):
    """Persisted Progress (progress.py); legacy dicts are migrated."""
    from education.progress import Progress, load_progress, save_progress

    legacy = st.session_state.get(PROGRESS_KEY)
    progress = load_progress(st.session_state)
    if isinstance(legacy, dict) and legacy.get("completed_lessons"):
        for lesson_id in legacy["completed_lessons"]:
            progress.mark_completed(lesson_id)
        save_progress(st.session_state, progress)
    return progress


def _progress_dict(progress) -> dict:
    return {
        "completed_lessons": sorted(progress.lessons_completed),
        "started_modules": [],
        "checks_done": len(progress.checks_answered),
    }


def render_dashboard(modules=None) -> None:
    """Landing page: continue, explore topics, progress, glossary."""
    import streamlit as st

    from education.lesson_view import render_lesson

    modules = load_modules() if modules is None else modules
    stored = _get_progress(st)
    progress = _progress_dict(stored)

    st.markdown(ACCESSIBILITY_CSS, unsafe_allow_html=True)
    st.title("Understand your retirement finances")
    st.markdown(
        "Learn how your money works, explore financial decisions, and build "
        "confidence in managing your retirement. Every lesson is short, uses "
        "plain English, and lets you experiment safely — exercises never "
        "change your saved plan."
    )
    st.markdown(f"**Your progress:** {progress_sentence(modules, progress)}")
    done, total, frac = overall_progress(modules, progress)
    if total:
        st.progress(frac, text=f"{done} of {total} lessons complete")

    if not modules:
        st.info("Lessons are being prepared. Please check back shortly.")
        return

    nxt = next_lesson(modules, progress)
    if nxt:
        module, lesson = nxt
        st.subheader("Continue learning")
        st.markdown(f"Next up: **{lesson['title']}** ({module['title']})")

    st.subheader("Explore topics")
    st.markdown("Choose any module. You do not need to go in order.")
    labels = [
        f"Module {m.get('number', i + 1)}: {m['title']} "
        f"({module_progress(m, progress)[0]} of {module_progress(m, progress)[1]} lessons done)"
        for i, m in enumerate(modules)
    ]
    chosen = st.radio("Module", labels, key="education-module")
    module = modules[labels.index(chosen)]
    if module.get("tagline"):
        st.markdown(module["tagline"])
    if module.get("learning_outcome"):
        st.markdown(f"**You will be able to:** {module['learning_outcome']}")

    lessons = module.get("lessons", [])
    if lessons:
        lesson_labels = [
            f"{'✓ ' if l.get('id') in progress['completed_lessons'] else ''}"
            f"{l['title']} (about {l.get('minutes', '?')} minutes)"
            for l in lessons
        ]
        picked = st.radio("Lesson", lesson_labels, key="education-lesson")
        lesson = lessons[lesson_labels.index(picked)]

        from education.progress import save_progress

        def _complete(lesson_id):
            stored.mark_completed(lesson_id)
            save_progress(st.session_state, stored)

        def _check(lesson_id, correct):
            stored.record_check(lesson_id, correct)
            save_progress(st.session_state, stored)

        stored.mark_viewed(lesson.get("id"))
        save_progress(st.session_state, stored)
        render_lesson(
            lesson,
            progress=set(stored.lessons_completed),
            on_complete=_complete,
            on_check=_check,
        )

    render_disclaimer()
    glossary = load_glossary()
    if glossary:
        st.subheader("Glossary")
        query = st.text_input("Search a word or phrase", key="education-glossary")
        for entry in search_glossary(glossary, query):
            st.markdown(f"**{entry['term']}** — {entry['definition']}")


def render_disclaimer() -> None:
    import streamlit as st

    try:
        from education.content_mvp import DISCLAIMER, TAX_YEAR_NOTE
    except Exception:
        return
    st.caption(DISCLAIMER + " " + TAX_YEAR_NOTE)
