"""Learn home: retirement insights, subjects, topics, continue exploring.

Navigation is the 6-section / 15-topic catalog in ``education.topics``
("Retirement, understood."); the previous 42 lessons stay reachable in a
reference library while topics are populated. Free navigation throughout:
no topic must be finished before another opens, and nothing is scored.
This module never touches the user's financial profile.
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
/* Metric values scale with the viewport and may wrap: at the global 32px
   a seven-figure value overran its column and overlapped its neighbour
   (owner phone screenshot, 2026-12-26). Labels wrap too. */
.st-key-mc-education-root [data-testid="stMetricValue"] {
  font-size: clamp(20px, 2.6vw, 32px); line-height: 1.15;
  overflow-wrap: anywhere; }
.st-key-mc-education-root [data-testid="stMetricLabel"] p {
  overflow-wrap: anywhere; }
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


_MODULES_CACHE: list[dict] | None = None
_GLOSSARY_CACHE: list[dict] | None = None


def load_modules() -> list[dict]:
    """All curriculum modules (1-10) in number order, else [].

    Cached: content is static per deploy, and rebuilding the list (and
    re-walking both curriculum files) on every rerun is wasted work on
    the phone's connection. Callers get a shallow copy.
    """
    global _MODULES_CACHE
    if _MODULES_CACHE is None:
        _MODULES_CACHE = sorted(_content_parts("MODULES"),
                                key=lambda m: m.get("number", 0))
    return list(_MODULES_CACHE)


def load_glossary() -> list[dict]:
    global _GLOSSARY_CACHE
    if _GLOSSARY_CACHE is None:
        _GLOSSARY_CACHE = _content_parts("GLOSSARY")
    return list(_GLOSSARY_CACHE)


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

def _topic_label(topic) -> str:
    if topic.number:
        return f"{topic.number}. {topic.title}"
    return topic.title


def _go_to_topic(st, topic_id: str) -> None:
    from education.topics import TOPICS_BY_ID

    topic = TOPICS_BY_ID.get(topic_id)
    if topic is None:
        return
    st.session_state["education-subject"] = "All topics"
    st.session_state["education-topic"] = _topic_label(topic)
    st.rerun()


def render_dashboard(modules=None) -> None:
    """Learn home: insights, start here, subjects, continue, topics.

    Navigation model is the 6-section / 15-topic catalog
    (``education.topics``); the previous 42 lessons remain reachable in
    the reference library at the bottom until topic content replaces
    them. No scores, no required order, nothing gated.
    """
    import streamlit as st

    from education.progress import save_progress
    from education.topic_view import render_topic
    from education.topics import (
        SUBJECTS,
        TOPICS_BY_ID,
        continue_target,
        topics_for_subject,
    )

    modules = load_modules() if modules is None else modules
    stored = _get_progress(st)
    progress = _progress_dict(stored)

    st.markdown(ACCESSIBILITY_CSS, unsafe_allow_html=True)
    st.title("Retirement, understood.")
    st.markdown(esc(
        "A practical guide to understanding, managing, and sustaining "
        "your retirement finances. Explore the financial decisions and "
        "risks that matter throughout retirement — start anywhere, skip "
        "straight to the analysis, and experiment safely: nothing here "
        "changes your saved plan."
    ))

    st.subheader("Start here")
    st.markdown("**Explore your retirement finances**")
    st.markdown(esc(
        "Understand how your income, spending, assets, and withdrawals "
        "work together."))
    st.caption("Financial overview · Income planning · "
               "Portfolio sustainability")
    if st.button("Start exploring", key="education-start-here"):
        _go_to_topic(st, "retirement-balance-sheet")

    resume = TOPICS_BY_ID.get(stored.last_topic_id or "")
    if resume is not None:
        st.subheader("Continue exploring")
        st.markdown(f"Resume: **{esc(resume.title)}**")
        if st.button("Continue", key="education-continue-topic"):
            _go_to_topic(st, resume.id)

    st.subheader("Explore by subject")
    subject_names = [name for name, _blurb, _sections in SUBJECTS]
    if st.session_state.get("education-subject") not in subject_names:
        st.session_state["education-subject"] = "All topics"
    subject = st.radio("Subject", subject_names, horizontal=True,
                       key="education-subject")
    blurb = next(b for name, b, _s in SUBJECTS if name == subject)
    st.caption(esc(blurb))

    visible = topics_for_subject(subject)
    labels = [_topic_label(t) for t in visible]
    if st.session_state.get("education-topic") not in labels:
        default = continue_target(stored)
        st.session_state["education-topic"] = (
            _topic_label(default) if default in visible else labels[0])
    picked = st.radio("Topic", labels, key="education-topic")
    topic = visible[labels.index(picked)]

    _register_flagship_tools()
    stored.mark_topic_viewed(topic.id, topic.tool_id)
    save_progress(st.session_state, stored)
    legacy_titles = {lesson.get("id"): lesson.get("title", lesson.get("id"))
                     for module in modules
                     for lesson in module.get("lessons", [])}
    render_topic(st, topic,
                 on_navigate=lambda tid: _go_to_topic(st, tid),
                 legacy_titles=legacy_titles)

    # Lazy gates, not expanders: Streamlit executes expander bodies on
    # every rerun even while collapsed, so the sandbox, Challenge and
    # 42-lesson library were rebuilt (and shipped to the phone) on every
    # slider move. A toggle only renders its section when switched on.
    _render_sandbox_panel(st, stored)
    if st.toggle("Retirement Challenge: one household, 30 years",
                 key="education-challenge-open"):
        from education.challenge import render_challenge
        render_challenge()
    if modules and st.toggle("Reference library: previous lessons",
                              key="education-library-open"):
        _render_reference_library(st, modules, stored, progress)
    render_disclaimer()
    glossary = load_glossary()
    if glossary:
        st.subheader("Glossary")
        query = st.text_input("Search a word or phrase",
                              key="education-glossary")
        # Rendering all ~76 entries on every rerun bloats the page the
        # phone must lay out; show matches only, capped.
        matches = search_glossary(glossary, query) if query.strip() else []
        if not query.strip():
            st.caption(f"{len(glossary)} terms — type to search.")
        for entry in matches[:12]:
            st.markdown(f"**{esc(entry['term'])}** — "
                        f"{esc(entry['definition'])}")


def _render_reference_library(st, modules, stored, progress) -> None:
    """Previous 10-module / 42-lesson browser, kept reachable while the
    15 topics are populated. Transitional: remove once topic content and
    tools cover the same ground (see docs/LEARN_ARCHITECTURE.md)."""
    from education.lesson_view import render_lesson

    st.markdown(f"**Your progress:** "
                f"{esc(progress_sentence(modules, progress))}")
    done, total, frac = overall_progress(modules, progress)
    if total:
        # NOT st.progress: the animation layer treats any .stProgress as a
        # running simulation and overlays "Simulating N futures…" forever.
        pct = round(frac * 100)
        st.markdown(
            f'<div role="progressbar" aria-valuenow="{pct}" '
            f'aria-valuemin="0" aria-valuemax="100" '
            f'aria-label="{done} of {total} lessons complete" '
            f'style="height:0.6rem;border-radius:0.3rem;'
            f'background:rgba(120,120,120,.25);overflow:hidden">'
            f'<div style="height:100%;width:{pct}%;'
            f'background:var(--mc-teal,#0b6e63)"></div></div>'
            f'<div>{done} of {total} lessons complete</div>',
            unsafe_allow_html=True)

    attempts = sum(a.get("attempts", 0)
                   for a in stored.check_attempts.values())
    correct = sum(a.get("correct", 0)
                  for a in stored.check_attempts.values())
    if attempts or stored.interaction_attempts:
        st.caption(f"Checks: {correct} of {attempts} correct · "
                   f"Experiments tried: "
                   f"{sum(stored.interaction_attempts.values())}")
    nxt = resume_target(modules, progress)
    if nxt:
        module, lesson = nxt
        st.subheader("Continue learning")
        resumed = stored.last_lesson_id == lesson.get("id")
        st.markdown(f"{'Resume' if resumed else 'Next up'}: "
                    f"**{esc(lesson['title'])}** "
                    f"({esc(module['title'])} · {module_level(module)})")
        if st.button("Resume lesson" if resumed else "Start lesson",
                     key="education-resume"):
            st.session_state["education-module"] = _module_label(
                module, modules, progress)
            st.session_state["education-lesson"] = _lesson_label(
                lesson, progress)
            st.rerun()

    st.subheader("Explore topics")
    if st.session_state.get("education-level") not in LEVELS:
        st.session_state["education-level"] = stored.difficulty
    level = st.radio("Level", LEVELS, horizontal=True,
                     key="education-level")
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
        st.markdown(f"**You will be able to:** "
                    f"{esc(module['learning_outcome'])}")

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
        for col, target, word in ((cols[0], prev, "← Previous"),
                                  (cols[1], nxt_l, "Next →")):
            if target and col.button(
                    f"{word}: {target[1]['title']}",
                    key=f"education-nav-{word}"):
                st.session_state["education-module"] = _module_label(
                    target[0], modules, progress)
                st.session_state["education-lesson"] = _lesson_label(
                    target[1], progress)
                st.rerun()


def _register_flagship_tools() -> None:
    """Wire the five flagship tools into the topic template.

    Registration is idempotent across reruns; each renderer seeds from
    entered values at render time (both entry orders, hide-amounts
    generic) and writes only its own widget keys, never the plan.
    The earlier experiment labs are folded into these tools
    (withdrawal/crash -> Income Planner + Stress Tester, tax order ->
    Tax Laboratory); labs.py remains for its tested calculations.
    """
    from education.topics import register_tool_renderer, tool_renderer

    def defaults(st):
        try:
            from education.profile_context import exercise_defaults
            return exercise_defaults(st.session_state)
        except Exception:
            return None

    def income(st, topic):
        from education.income_planner import (
            render_financial_overview,
            render_income_planner,
        )
        if topic.number is not None and topic.number <= 3:
            render_financial_overview(defaults=defaults(st))
        else:
            render_income_planner(defaults=defaults(st))

    def stress(st, topic):
        from education.stress_tester import render_stress_tester
        render_stress_tester(defaults=defaults(st))

    def tax(st, topic):
        from education.flagship_tax_health import render_tax_withdrawal_lab
        render_tax_withdrawal_lab(defaults=defaults(st))

    def health(st, topic):
        from education.flagship_tax_health import (
            render_healthcare_longevity,
        )
        render_healthcare_longevity(defaults=defaults(st))

    def resilience(st, topic):
        from education.flagship_tax_health import render_resilience
        render_resilience(defaults=defaults(st))

    for tool_id, renderer in (
            ("income-planner", income), ("stress-tester", stress),
            ("tax-withdrawal-lab", tax),
            ("healthcare-longevity-planner", health),
            ("resilience-analyzer", resilience)):
        if tool_renderer(tool_id) is None:
            register_tool_renderer(tool_id, renderer)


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
    if st.toggle("Open the practice area", key="education-sandbox-open"):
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
