"""Retirement Education Mode dashboard, navigation, progress, accessibility.

Free navigation: no module must be finished before another opens. Progress is
a plain dict in session state (``education_progress``) so it survives reruns
and can be persisted by the architect's progress layer when present; this
module never touches the user's financial profile.
"""
from __future__ import annotations

from education.md import esc

PROGRESS_KEY = "education_progress"
LEVELS = ("All levels", "Beginner", "Intermediate", "Advanced")
_MODULE_LEVEL = {1:"Beginner",2:"Beginner",3:"Intermediate",4:"Beginner",
                 5:"Intermediate",6:"Intermediate",7:"Advanced",
                 8:"Intermediate",9:"Advanced",10:"Advanced"}

def module_level(module: dict) -> str:
    return _MODULE_LEVEL.get(module.get("number"), "Intermediate")

def filter_modules(modules, level):
    return [m for m in modules if level=="All levels" or module_level(m)==level]

def resume_target(modules, progress):
    """(module, lesson): last viewed if unfinished, else first unfinished."""
    last = progress.get("last_lesson_id")
    done=set(progress.get("completed_lessons",[]))
    for m in modules:
        for les in m.get("lessons",[]):
            if les.get("id")==last and last not in done:
                return m,les
    return next_lesson(modules, progress)

def lesson_neighbors(modules, lesson_id):
    flat=[(m,les) for m in modules for les in m.get("lessons",[])]
    for i,(m,les) in enumerate(flat):
        if les.get("id")==lesson_id:
            return (flat[i-1] if i else None, flat[i+1] if i+1<len(flat) else None)
    return None,None


# Large type, generous spacing, strong contrast, large controls. Scoped to
# education screens by injecting only when the dashboard renders.
ACCESSIBILITY_CSS = """
<style>
/* Learn type scale (2026-12-25 owner screenshot: body text rendered huge).
   Scoped to the education root -- the old unscoped rules restyled every
   markdown block in the app -- and in px, so a large root font setting
   cannot inflate lesson prose. Still >=16px body, 1.6 line height. */
.st-key-mc-education-root [data-testid="stMarkdownContainer"] p,
.st-key-mc-education-root [data-testid="stMarkdownContainer"] li {
  font-size: 17px; line-height: 1.6; }
.st-key-mc-education-root [data-testid="stMarkdownContainer"] h1 {
  font-size: 30px; line-height: 1.2; }
.st-key-mc-education-root [data-testid="stMarkdownContainer"] h2 {
  font-size: 23px; line-height: 1.25; margin-top: 28px; }
.st-key-mc-education-root [data-testid="stMarkdownContainer"] h3 {
  font-size: 19px; line-height: 1.3; margin-top: 22px; }
.st-key-mc-education-root .stButton button,
.st-key-mc-education-root .stRadio label,
.st-key-mc-education-root .stSelectbox div[data-baseweb="select"] {
  font-size: 16px; min-height: 3rem; }
.st-key-mc-education-root .stRadio label { padding: 0.45rem 0; }
@media (max-width: 640px) {
  .st-key-mc-education-root [data-testid="stMarkdownContainer"] p,
  .st-key-mc-education-root [data-testid="stMarkdownContainer"] li {
    font-size: 16px; line-height: 1.55; }
  .st-key-mc-education-root [data-testid="stMarkdownContainer"] h1 { font-size: 25px; }
  .st-key-mc-education-root [data-testid="stMarkdownContainer"] h2 {
    font-size: 20px; margin-top: 22px; }
  .st-key-mc-education-root [data-testid="stMarkdownContainer"] h3 {
    font-size: 17px; margin-top: 18px; }
}
/* Apple-like polish: quiet cards, generous radius, no clutter. */
.st-key-mc-education-root .stRadio label {
  border:1px solid var(--mc-border,#d8d2c4); border-radius:14px;
  padding:10px 14px; margin:4px 0; background:var(--mc-surface,#fffdf7); }
.st-key-mc-education-root .stButton button { border-radius:999px; padding:0 20px; }
.st-key-mc-education-root h1 { letter-spacing:-0.02em; }
</style>
"""


def _content_parts(attr: str) -> list[dict]:
    """Concatenate ``attr`` from both curriculum files (Modules 1-5 + 6-10)."""
    out: list[dict] = []
    for stem in ("content_mvp", "content_mvp2"):
        for path in (f"education.{stem}", stem):
            try:
                module = __import__(path, fromlist=[attr])
            except Exception:
                continue
            out.extend(getattr(module, attr, []) or [])
            break
    return out


def load_modules() -> list[dict]:
    """All curriculum modules (1-10) in number order, else []."""
    return sorted(_content_parts("MODULES"), key=lambda m: m.get("number", 0))


def load_glossary() -> list[dict]:
    return _content_parts("GLOSSARY")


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
        "last_lesson_id": progress.last_lesson_id,
        "completed_lessons": sorted(progress.lessons_completed),
        "started_modules": [],
        "checks_done": len(progress.checks_answered),
    }


def _module_label(m, modules, progress):
    d,t = module_progress(m, progress)
    return (f"Module {m.get('number','?')}: {m['title']} · {module_level(m)} "
            f"({d} of {t} lessons done)")

def _lesson_label(les, progress):
    mark = "✓ " if les.get("id") in progress.get("completed_lessons",[]) else ""
    return f"{mark}{les['title']} (about {les.get('minutes','?')} minutes)"

def render_dashboard(modules=None) -> None:
    """Landing page: continue, explore topics, progress, glossary."""
    import streamlit as st

    from education.lesson_view import render_lesson

    modules = load_modules() if modules is None else modules
    stored = _get_progress(st)
    progress = _progress_dict(stored)

    st.markdown(ACCESSIBILITY_CSS, unsafe_allow_html=True)
    st.title("Understand your retirement finances")
    st.markdown(esc(
        "Learn how your money works, explore financial decisions, and build "
        "confidence in managing your retirement. Every lesson is short, uses "
        "plain English, and lets you experiment safely — exercises never "
        "change your saved plan."
    ))
    st.markdown(f"**Your progress:** {esc(progress_sentence(modules, progress))}")
    done, total, frac = overall_progress(modules, progress)
    if total:
        # NOT st.progress: the animation layer treats any .stProgress as a
        # running simulation and overlays "Simulating N futures…" forever.
        pct = round(frac * 100)
        st.markdown(
            f'<div role="progressbar" aria-valuenow="{pct}" aria-valuemin="0" '
            f'aria-valuemax="100" aria-label="{done} of {total} lessons complete" '
            f'style="height:0.6rem;border-radius:0.3rem;background:rgba(120,120,120,.25);'
            f'overflow:hidden"><div style="height:100%;width:{pct}%;'
            f'background:var(--mc-teal,#0b6e63)"></div></div>'
            f'<div>{done} of {total} lessons complete</div>',
            unsafe_allow_html=True)

    if not modules:
        st.info("Lessons are being prepared. Please check back shortly.")
        _render_sandbox_panel(st, stored)
        render_disclaimer()
        return

    attempts = sum(a.get("attempts",0) for a in stored.check_attempts.values())
    correct = sum(a.get("correct",0) for a in stored.check_attempts.values())
    if attempts or stored.interaction_attempts:
        st.caption(f"Checks: {correct} of {attempts} correct · "
                   f"Experiments tried: {sum(stored.interaction_attempts.values())}")
    nxt = resume_target(modules, progress)
    if nxt:
        module, lesson = nxt
        st.subheader("Continue learning")
        resumed = stored.last_lesson_id == lesson.get("id")
        st.markdown(f"{'Resume' if resumed else 'Next up'}: **{esc(lesson['title'])}** "
                    f"({esc(module['title'])} · {module_level(module)})")
        if st.button("Resume lesson" if resumed else "Start lesson",
                     key="education-resume"):
            st.session_state["education-module"] = _module_label(module, modules, progress)
            st.session_state["education-lesson"] = _lesson_label(lesson, progress)
            st.rerun()

    st.subheader("Explore topics")
    if st.session_state.get("education-level") not in LEVELS:
        st.session_state["education-level"] = stored.difficulty
    level = st.radio("Level", LEVELS, horizontal=True, key="education-level")
    if level != stored.difficulty:
        stored.set_difficulty(level)
        from education.progress import save_progress as _sp
        _sp(st.session_state, stored)
    visible = filter_modules(modules, level)
    labels = [_module_label(m, modules, progress) for m in visible]
    if st.session_state.get("education-module") not in labels:
        st.session_state.pop("education-module", None)
    chosen = st.radio("Module", labels, key="education-module")
    module = visible[labels.index(chosen)]
    if module.get("tagline"):
        st.markdown(esc(module["tagline"]))
    if module.get("learning_outcome"):
        st.markdown(f"**You will be able to:** {esc(module['learning_outcome'])}")

    lessons = module.get("lessons", [])
    if lessons:
        lesson_labels = [_lesson_label(les, progress) for les in lessons]
        if st.session_state.get("education-lesson") not in lesson_labels:
            st.session_state.pop("education-lesson", None)
        picked = st.radio("Lesson", lesson_labels, key="education-lesson")
        lesson = lessons[lesson_labels.index(picked)]

        from education.progress import save_progress

        def _complete(lesson_id):
            stored.mark_completed(lesson_id)
            save_progress(st.session_state, stored)

        def _check(lesson_id, correct):
            stored.record_check(lesson_id, correct)
            save_progress(st.session_state, stored)

        def _attempt(attempt):
            stored.record_attempt(attempt)
            save_progress(st.session_state, stored)

        stored.mark_viewed(lesson.get("id"))
        save_progress(st.session_state, stored)
        def _interact(lesson_id):
            stored.record_interaction(lesson_id)
            save_progress(st.session_state, stored)
        render_lesson(
            lesson,
            progress=set(stored.lessons_completed),
            on_complete=_complete,
            on_check=_check,
            on_attempt=_attempt,
            on_interaction=_interact,
        )
        prev, nxt_l = lesson_neighbors(modules, lesson.get("id"))
        cols = st.columns(2)
        for col, target, word in ((cols[0], prev, "← Previous"), (cols[1], nxt_l, "Next →")):
            if target and col.button(f"{word}: {target[1]['title']}",
                                     key=f"education-nav-{word}"):
                st.session_state["education-module"] = _module_label(target[0], modules, progress)
                st.session_state["education-lesson"] = _lesson_label(target[1], progress)
                st.rerun()

    _render_labs(st)
    _render_sandbox_panel(st, stored)
    with st.expander("Retirement Challenge: one household, 30 years"):
        from education.challenge import render_challenge
        render_challenge()
    render_disclaimer()
    glossary = load_glossary()
    if glossary:
        st.subheader("Glossary")
        query = st.text_input("Search a word or phrase", key="education-glossary")
        for entry in search_glossary(glossary, query):
            st.markdown(f"**{esc(entry['term'])}** — {esc(entry['definition'])}")


def _render_labs(st) -> None:
    """Experiment laboratories, seeded from entered values, isolated."""
    from education.labs import render_labs

    st.subheader("Experiment laboratories")
    with st.expander("Open the laboratories"):
        defaults = None
        try:
            from education.profile_context import exercise_defaults
            defaults = exercise_defaults(st.session_state)
        except Exception:
            defaults = None
        render_labs(defaults=defaults)


def _render_sandbox_panel(st, stored) -> None:
    """Practice area (save/reset/compare), isolated from the saved plan."""
    from education.progress import save_progress
    from education.sandbox_panel import render_sandbox_panel

    def _saved(name):
        stored.remember_scenario(name)
        save_progress(st.session_state, stored)

    def _deleted(name):
        stored.forget_scenario(name)
        save_progress(st.session_state, stored)

    st.subheader("Practice with scenarios")
    with st.expander("Open the practice area"):
        profile = None
        try:
            # exercise_defaults (not sandbox_seed): also carries Money
            # check-up cash/spending when the planner has none.
            from education.profile_context import exercise_defaults
            profile = exercise_defaults(st.session_state)
        except Exception:
            profile = None
        render_sandbox_panel(profile=profile, on_scenario_saved=_saved,
                             on_scenario_deleted=_deleted)


def render_disclaimer() -> None:
    import streamlit as st

    try:
        from education.content_mvp import DISCLAIMER, TAX_YEAR_NOTE
    except Exception:
        return
    st.caption(esc(DISCLAIMER + " " + TAX_YEAR_NOTE))
