"""
Retirement Monte Carlo - Streamlit UI

License: MIT

Run:
    cd <project-root>
    streamlit run ui/app.py
"""
from __future__ import annotations

import copy
import functools
import sys
from pathlib import Path

# Ensure both the project root (so `retirement_sim` is importable) AND the ui/
# directory (so `components.*` and `utils.*` are importable) are on sys.path.
UI_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = UI_DIR.parent
for p in (PROJECT_ROOT, UI_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st

# Page config MUST be the first Streamlit call.
st.set_page_config(
    page_title="Retirement planner",
    page_icon="📈",
    layout="wide",
    # "auto" (not "expanded"): Streamlit auto-collapses the sidebar on narrow
    # viewports. Forcing it open put a 328px overlay over a 390px phone screen —
    # the sidebar covered the Run button, which then could not be clicked at all
    # until the user found the « control. Desktop behaviour is unchanged (auto
    # shows the sidebar on wide viewports).
    initial_sidebar_state="auto",
)

# A value that no longer fits a widget (an old profile, a hand-edited file, a default taken from
# another widget with other bounds) is moved to the nearest value that fits, not a crashed section.
from utils.widget_guard import install as _install_widget_guard
_install_widget_guard(st)

# Hide dollar amounts (Settings): every element is masked on its way to the browser when the
# visitor's setting is on, so screenshots and screen shares show "$•••" (utils/privacy.py).
from utils.privacy import install as _install_privacy
_install_privacy()

def _fresh_sim_runner():
    """sim_runner, reloaded if the running server still holds a pre-deploy
    copy. Streamlit Cloud can rerun the new app.py against modules imported
    before the deploy, so a newly added function is missing until reboot
    ("module 'utils.sim_runner' has no attribute 'plan_primary_analysis'").
    Reloading picks up the deployed file; caches simply start cold."""
    from utils import sim_runner as sr
    if not (hasattr(sr, "plan_primary_analysis") and hasattr(sr, "plan_age_scan")):
        import importlib
        try:
            sr = importlib.reload(sr)
        except Exception:
            import logging
            logging.getLogger("retirement_ui").exception("sim_runner reload failed")
    return sr



def _inject_css() -> None:
    css_path = UI_DIR / "styles" / "theme.css"
    if css_path.exists():
        # Minified (no comments) and cached per file version. The text is the same on every
        # rerun, so Streamlit's message cache still sends it to the browser only once.
        from utils.css_min import minified_css
        st.markdown(f"<style>{minified_css(css_path)}</style>", unsafe_allow_html=True)


def _init_state() -> None:
    # Components may not be built yet; import lazily so partial builds still render.
    # Default the app to the personal profile and seed its values so the very
    # first render (before any profile-change event) already reflects it.
    default_profile = "Median US 25-year-old household"
    seed_overrides: dict = {}
    comp_customized = False
    try:
        from components.profile_picker import DEFAULT_PROFILE, PROFILES
        default_profile = DEFAULT_PROFILE  # your own profile when present
        preset = PROFILES.get(default_profile)
        if preset:
            seed_overrides = dict(preset)
            comp_customized = "YOUR_COMPENSATION_BY_AGE" in preset
    except Exception:
        default_profile = "Median US 25-year-old household"

    defaults = {
        "user_overrides": seed_overrides,
        "results": None,
        "whatif_results": None,
        "profile": default_profile,
        "si_comp_customized": comp_customized,
        "last_run_inputs_hash": None,
        "last_run_overrides": None,
        "pinned_scenarios": {},
        "n_simulations": SIM_COUNT_DEFAULT,
    }
    # A run ends in st.rerun() before the top bar draws the simulation-count select, and
    # Streamlit then forgets what the select was set to: the count fell back to its first
    # option, the results looked out of date, and "Run simulation" never went away. The
    # select keeps the choice in a plain key (see _topbar_sims), put back here.
    saved_sims = st.session_state.get("_n_simulations_saved")
    if saved_sims in SIM_COUNT_OPTIONS:
        st.session_state["n_simulations"] = saved_sims
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# Simulation-count options shown next to the Run button.
from utils.hosting import is_hosted as _is_hosted

# Hosted containers have a CPU or two shared by every visitor: start at 500.
SIM_COUNT_OPTIONS = ([500] if _is_hosted() else []) + [1000, 5000, 10000, 25000]
SIM_COUNT_DEFAULT = 500 if _is_hosted() else 1000

# Compute every displayed simulation on page load instead of waiting for button
# clicks (see _autorun_all). Results persist via utils.disk_cache, so the cold
# cost is paid once rather than on every reload. Set False for the old
# click-to-run behaviour.
AUTORUN_ON_LOAD = True


def _inputs_fingerprint(overrides: dict, n_sims) -> "int | None":
    """Stable hash of the inputs that drive a run, so persisted results can be
    detected as stale after the user edits the sidebar. Returns None if the
    overrides aren't hashable (then staleness detection is simply skipped)."""
    try:
        from utils.sim_runner import _hashable
        return hash((_hashable(overrides), int(n_sims)))
    except Exception:
        return None


def _results_are_fresh() -> bool:
    """True when a run exists AND the current inputs still match the run that
    produced it — i.e. re-running would reproduce the same numbers, so the Run
    button should be inactive. Any sidebar/sim-count change makes this False
    again (the fingerprint no longer matches), re-enabling the button.

    Returns False if fingerprints can't be computed (never wrongly disables).
    """
    if st.session_state.get("results") is None:
        return False
    last = st.session_state.get("last_run_inputs_hash")
    cur = _inputs_fingerprint(
        st.session_state.user_overrides,
        st.session_state.get("n_simulations", SIM_COUNT_DEFAULT),
    )
    return last is not None and cur is not None and last == cur


def _results_are_stale() -> bool:
    """True only when we can PROVE the stored run no longer matches the inputs.

    Deliberately NOT ``not _results_are_fresh()``: when a fingerprint can't be
    computed both are False, so an un-hashable override never produces a false
    "your results are stale" nag (the Run button stays enabled instead, which is
    the safe direction for that control).
    """
    if st.session_state.get("results") is None:
        return False
    last = st.session_state.get("last_run_inputs_hash")
    cur = _inputs_fingerprint(
        st.session_state.user_overrides,
        st.session_state.get("n_simulations", SIM_COUNT_DEFAULT),
    )
    return last is not None and cur is not None and last != cur


# Shared help text on a Run button that is inactive because results are current.
_FRESH_RUN_HELP = ("Results already match your inputs. Change an input or the "
                   "simulation count to run again.")


def _validate_run_inputs(overrides: dict, target_age: int) -> list:
    """Hard-invalid input combinations that would otherwise be silently clamped
    by the engine (producing a result attributed to the wrong age). Delegates to
    the shared validator so the main Run and the FI/SWR sweeps gate identically."""
    try:
        from utils.validation import validate_run_inputs
    except ImportError:  # pragma: no cover
        from ui.utils.validation import validate_run_inputs  # type: ignore
    return validate_run_inputs(overrides, target_age)



def _drop_queued_extras() -> None:
    """Results were cleared: follow-ups still queued or computing belong to old inputs."""
    from utils import sim_runner as sr
    sr.cancel_entries(st.session_state.pop("_extras_bg", None))
    st.session_state.pop("_extras_pending", None)
    st.session_state["_extras_gen"] = st.session_state.get("_extras_gen", 0) + 1


def _autorun_all(progress_container=None) -> None:
    """Compute every simulation the page displays, once, on load.

    Without this the user lands on a page of empty placeholders and has to click
    Run, then "Calculate my number", then "Find my safe withdrawal rate" before
    seeing anything -- every single reload, because Streamlit's session state
    dies with the browser session.

    Starts the main Monte Carlo (hero metric, success-by-age, every chart);
    when it is in, the what-if baseline (only when a lifecycle toggle is on), the
    FI-number, SWR and mortgage-paydown sweeps follow (see ``_begin_run``).

    Results are persisted by ``utils.disk_cache``, so this whole sequence is a
    ONE-TIME cost: later loads (and app restarts, which is when the in-memory
    cache used to be lost) replay from disk in milliseconds.

    Fires EXACTLY ONCE per browser session, on first page open. It must not
    re-fire on any input change: Streamlit reruns the script on every keystroke,
    so simulating per keystroke would make the app unusable. Sidebar edits,
    profile switches and JSON loads all fall through to waiting for an explicit
    Run (edits mark results stale; the other two clear them).

    The deep-dive sweeps (Sensitivity, break-even, stress presets) stay
    on-demand: each explores a different override set, so warming all of them
    would multiply the first-load cost for panels the user may never open. They
    now share the same disk cache, so the first click is the only slow one.
    """
    if not AUTORUN_ON_LOAD:
        return
    # EXACTLY ONCE per browser session, on first page open -- never again.
    #
    # Not after a sidebar edit (Streamlit reruns the script on every keystroke,
    # so re-simulating per keystroke would make the app unusable), and not after
    # a profile switch or JSON load either: those clear `results`, and the guard
    # is preserved across profile switches (see profile_picker._PRESERVE) so they
    # fall through to waiting for an explicit Run. Cached results make the one
    # attempt cheap -- see utils.disk_cache.
    if st.session_state.get("_autorun_done"):
        return
    if st.session_state.get("results") is not None:
        st.session_state["_autorun_done"] = True
        return

    overrides = st.session_state.user_overrides
    target_age = int(overrides.get("TARGET_RETIREMENT_AGE", 55))
    # Don't auto-run an invalid input combination: the manual path surfaces the
    # specific errors, and retrying on every rerun would spam them.
    if _validate_run_inputs(overrides, target_age):
        st.session_state["_autorun_done"] = True
        return

    # The guard is set once the run has finished, or failed with an exception (so a
    # failure can't turn into a retry loop on every rerun). A run that Streamlit
    # stops for a newer one (an edit, or a browser-worker report) raises a
    # BaseException, not an Exception, so it leaves the guard unset and starts again
    # on that rerun. Before, an edit during the first run left the page with no results.
    n_sims = int(st.session_state.get("n_simulations", SIM_COUNT_DEFAULT))
    _pc = progress_container if progress_container is not None else st
    prog = _pc.progress(0.0, text="Preparing your plan… starting simulations")

    def _seg(lo, hi, label):
        def _cb(frac, _msg=None):
            try:
                f = lo + (hi - lo) * min(1.0, max(0.0, float(frac)))
                prog.progress(f, text=f"{label} — {int(round(f * 100))}%")
            except Exception:
                pass
        return _cb

    try:
        # The main result first; the what-if baseline and the net-worth, safe-
        # withdrawal and mortgage sweeps fill in after it (_queue_extras).
        _begin_run(overrides, n_sims, target_age, _seg(0.0, 1.0, "Running the main simulation"))
        st.session_state["_autorun_done"] = True
    except Exception as e:
        st.session_state["_autorun_done"] = True
        import logging
        logging.getLogger("retirement_ui").exception("Auto-run failed")
        st.warning(
            f"Couldn't finish preparing the plan automatically ({e}). "
            "Click Run simulation to try again."
        )
    finally:
        prog.empty()


def _begin_run(overrides: dict, n_sims: int, target_age: int, progress_callback=None) -> None:
    """Start a run. The main result's detailed part (trajectories, logs) runs
    here right away; its success-by-age scan goes to the visitor's browser if
    its workers are ready (utils/browser_compute.py) -- never waiting for a
    Pyodide download -- else runs here too. When the main
    result is in, ``_finish_main`` stores it and queues the other analyses."""
    sr = _fresh_sim_runner()
    from utils import browser_compute as bc
    bc.cancel(st)                                   # a new run supersedes pending work
    st.session_state.pop("_extras_pending", None)
    # Follow-ups still computing in the pool belong to the old inputs: stop what has
    # not started and bump the generation, so a chunk that finishes later is dropped.
    sr.cancel_entries(st.session_state.pop("_extras_bg", None))
    st.session_state["_extras_gen"] = st.session_state.get("_extras_gen", 0) + 1
    st.session_state.pop("_main_pending", None)
    overrides = dict(overrides)
    plan_fn = getattr(sr, "plan_primary_analysis", None) or sr.plan_full_analysis
    plan = plan_fn(overrides, int(n_sims), int(target_age))
    done = functools.partial(_finish_main, overrides, int(n_sims), int(target_age))
    if plan.result is not None:
        done(plan.result)
    elif bc.ready(st):
        st.session_state["_main_pending"] = True
        bc.submit(st, "main", plan, done, run_here=plan.local, progress_callback=progress_callback)
    else:
        done(sr.execute_plan(plan, progress_callback))


def _finish_main(overrides: dict, n_sims: int, target_age: int, result: dict) -> None:
    st.session_state.results = result
    st.session_state.whatif_results = None
    # The input fingerprint lets the page flag results as stale after a later
    # sidebar edit (mirrors the FI section's staleness guard).
    st.session_state.last_run_inputs_hash = _inputs_fingerprint(overrides, n_sims)
    # Snapshot of the inputs that produced `results` (deep: nested values are
    # shared with user_overrides). Pins/print read this, not the live inputs,
    # so an edit after the run can't relabel the old numbers.
    st.session_state.last_run_overrides = copy.deepcopy(overrides)
    st.session_state.pop("_main_pending", None)
    # Reset lazy-load flags so fresh results render PROGRESSIVELY (only the
    # above-fold charts in the burst; the rest load on scroll).
    for _k in [k for k in st.session_state.keys() if isinstance(k, str) and k.startswith("_lz_")]:
        st.session_state[_k] = False
    _queue_extras(overrides, n_sims, target_age, result)


def _queue_extras(overrides: dict, n_sims: int, target_age: int, main_result: dict) -> None:
    """The analyses that follow the main result: ways to reach your goal,
    what-if baseline (lifecycle toggles on), FI number, safe withdrawal rate,
    mortgage paydown. Each goes
    to the browser, or -- without one -- to the background process pool (the
    session waker asks for a rerun when they are done, ``_drain_extras`` stores
    them), or, when the pool is off (RETIREMENT_SIM_BG_EXTRAS=0) or cannot start, to
    ``_server_extras_step``, which runs them here one per script run after the page
    is drawn. Either way the main result never waits for them."""
    sr = _fresh_sim_runner()
    from utils import browser_compute as bc
    # FI + SWR carry the fingerprint their own sections compute, so each renders
    # as "up to date" and its button starts inactive.
    stamp = _inputs_fingerprint(overrides, n_sims)

    def keep(key, stamped):
        def store(res):
            if stamped and isinstance(res, dict):
                res = {**res, "_inputs_hash": stamp}
            st.session_state[key] = res
        return store

    def whatif(baseline):
        st.session_state.whatif_results = sr.whatif_from(overrides, main_result, baseline)

    plans = []
    # The success-by-age scan first: the page already shows the primary
    # result; this fills in earliest age + the by-age curve when it lands.
    if main_result.get("scan_pending") and hasattr(sr, "plan_age_scan"):
        def merge_scan(res):
            cur = st.session_state.get("results")
            if isinstance(cur, dict) and st.session_state.get("last_run_inputs_hash") == stamp:
                st.session_state.results = {**cur, **res}
        primary = main_result.get("primary_result") or {}
        plans.append(("agescan",
                      sr.plan_age_scan(overrides, n_sims, target_age,
                                       primary_success_rate=primary.get("success_rate")),
                      merge_scan))
    # Ways to reach your goal (the card under the hero number) first: it sits at
    # the top of the page. Stamped so the card shows only levers for this run.
    try:
        from utils import goal_levers
        plans.append(("levers", goal_levers.plan_goal_levers(overrides, n_sims, target_age, main_result),
                      keep(goal_levers.RESULT_KEY, True)))
    except Exception:  # an odd input must not cost the main result its follow-ups
        import logging
        logging.getLogger("retirement_ui").exception("Could not plan the goal levers")
    if sr.active_lifecycle_toggles(overrides):
        plans.append(("whatif", sr.plan_full_analysis(sr.whatif_baseline_overrides(overrides),
                                                      n_sims, target_age), whatif))
    plans.append(("fi", sr.plan_networth_analysis(overrides, n_simulations=n_sims), keep("fi_result", True)))
    plans.append(("swr", sr.plan_swr_analysis(overrides, n_sims, target_age), keep("swr_result", True)))
    # Higher sim count: this sweep reports DIFFERENCES between grid points, and
    # at 1k runs the binomial noise (~1.5pp) swamps the effect being measured.
    plans.append(("mortgage", sr.plan_mortgage_paydown(overrides, max(2000, n_sims), target_age),
                  keep("mortgage_paydown_result", True)))
    server, pool = [], []
    waker = None
    if sr.bg_extras_enabled() and not bc.usable(st):
        from utils import session_wake
        waker = session_wake.get(st)               # None: no way to ask for the rerun
    for kind, plan, store in plans:
        if plan.result is not None:
            store(plan.result)
        elif bc.usable(st):
            bc.submit(st, kind, plan, store)
        elif waker is not None:
            try:
                handle = sr.submit_plan_bg(plan, st.session_state.get("_extras_gen", 0), on_done=waker.poke)
            except Exception:              # no pool here: the one-per-run path below
                import logging
                logging.getLogger("retirement_ui").exception("Background pool unavailable")
                waker = None
                server.append((kind, plan, store))
            else:
                waker.watch(handle)
                pool.append((kind, handle, store))
        else:
            server.append((kind, plan, store))
    st.session_state["_extras_pending"] = server
    st.session_state["_extras_bg"] = pool


def _server_extras_step() -> None:
    """Without a browser to help: one queued analysis per script run, after the
    page is drawn, then rerun to show it."""
    queue = st.session_state.get("_extras_pending") or []
    if not queue:
        return
    kind, plan, store = queue.pop(0)
    from utils import sim_runner as sr
    try:
        store(sr.execute_plan(plan))
    except Exception:
        import logging
        logging.getLogger("retirement_ui").exception("Background analysis %s failed", kind)
    st.rerun()


def _drain_extras() -> None:
    """Store the follow-ups the pool has finished. Runs first in every full script run,
    so the page draws with them. The session waker asked for this run when one was ready
    (utils/session_wake.py); an ordinary rerun of the visitor's picks them up too. A plan
    the pool failed goes to ``_extras_pending`` (one per run, after the page is drawn)."""
    entries = st.session_state.get("_extras_bg")
    if not entries:
        return
    from utils import sim_runner as sr
    arrived, remaining, failed = sr.drain_bg(entries, st.session_state.get("_extras_gen", 0))
    st.session_state["_extras_bg"] = remaining
    if failed:
        # The pool broke or ran too long. Nothing runs here: the plans join the one-per-run
        # queue, which this same run works through after the page is drawn.
        st.session_state["_extras_pending"] = (st.session_state.get("_extras_pending") or []) + failed
    for kind, store, result in arrived:
        try:
            store(result)
        except Exception:
            import logging
            logging.getLogger("retirement_ui").exception("Background analysis %s failed", kind)


def _bc_poll_body() -> None:
    """While browser jobs are pending: every few seconds, let the server take
    over any the browser can't finish (unavailable, or past its deadline)."""
    from utils import browser_compute as bc
    if bc.take_over_one(st):
        st.rerun()


def _run_simulation(progress_container=None) -> None:
    """Run the full Monte Carlo analysis using current sidebar inputs.

    Shared by the main-panel and sidebar Run buttons so behavior stays
    identical. The progress bar renders in ``progress_container`` (a full-width
    ``st.empty()`` slot passed by ``main``) so its label has room and never wraps;
    falls back to the default location if none is given.

    If any lifecycle toggle (car/house-move/vacation) is active, also runs a
    baseline (toggles forced off) via ``run_whatif_delta`` so the WHAT-IF pane
    can render. That extra baseline simulation is skipped entirely when no
    toggle is on, so the no-toggle default path is unchanged. When it DOES run,
    the two phases share a single monotonic 0→100% bar (main analysis fills the
    first part, the what-if baseline the rest) instead of counting to 100% twice.
    """
    # Gate hard-invalid input combinations up front so the engine never silently
    # clamps them into a result attributed to a different age than the UI shows.
    _overrides = st.session_state.user_overrides
    _target = int(_overrides.get("TARGET_RETIREMENT_AGE", 55))
    _errs = _validate_run_inputs(_overrides, _target)
    if _errs:
        for _e in _errs:
            st.error(_e)
        # Clear stale results so the top-bar success metric doesn't keep showing
        # a previous run's number against the now-invalid target age.
        st.session_state.results = None
        st.session_state.whatif_results = None
        st.session_state.last_run_inputs_hash = None
        st.session_state.last_run_overrides = None
        _drop_queued_extras()
        return

    _pc = progress_container if progress_container is not None else st
    prog = _pc.progress(0.0, text="Running simulations… 0%")

    try:
        target_age = int(st.session_state.user_overrides.get("TARGET_RETIREMENT_AGE", 55))
        n_sims = int(st.session_state.get("n_simulations", SIM_COUNT_DEFAULT))

        def _cb(frac, msg):
            try:
                f = min(1.0, max(0.0, float(frac)))
                prog.progress(f, text=f"Running simulations… {int(round(f * 100))}%")
            except Exception:
                pass

        _begin_run(st.session_state.user_overrides, n_sims, target_age, _cb)
    except Exception as e:
        # Report to the user and the server log, then CLEAR the run state — the
        # same cleanup the validation-failure branch above does, so the top bar
        # doesn't keep advertising the previous run's success rate under the new
        # inputs. Deliberately NOT re-raised: this function is invoked from
        # inside `_safe_render("components.top_bar", …)`, so a propagating
        # exception replaced the entire top bar (Run button, sim-count selector,
        # Settings/profile/save-load popover) with the generic placeholder,
        # leaving no in-app way to change an input and retry.
        import logging
        logging.getLogger("retirement_ui").exception("Simulation failed")
        st.error(f"Simulation failed: {e}")
        st.session_state.results = None
        st.session_state.whatif_results = None
        st.session_state.last_run_inputs_hash = None
        st.session_state.last_run_overrides = None
        _drop_queued_extras()
        return
    finally:
        # Always retire the progress bar — on the failure path it used to freeze
        # at whatever percentage it had reached.
        prog.empty()
    # Rerun so the whole app — including the top-bar Success-rate metric — picks
    # up the fresh results (the bar renders near the top, before this ran).
    st.rerun()


def _as_fragment(fn):
    """Wrap a render closure in st.fragment so interacting with a control INSIDE
    it (e.g. a chart's view toggle) reruns ONLY that section, not the whole app
    (which would re-render all ~20 Plotly charts). Each call site must use a
    distinct function name so Streamlit gives each its own fragment identity."""
    _f = getattr(st, "fragment", None)
    try:
        from utils import persist
        # persist.fragment saves after a fragment rerun (it skips main()'s save point) and
        # assigns restored values again before a lazy tile's widgets are created.
        return persist.fragment(st, _config_locked(fn)) if _f else fn
    except Exception:
        return fn




def _config_locked(fn):
    """Run ``fn`` holding the engine-config lock (see sim_runner.CONFIG_LOCK):
    a fragment rerun skips main(), so it takes the lock itself. functools.wraps
    keeps the name Streamlit derives the fragment's identity from."""
    from utils.sim_runner import CONFIG_LOCK

    @functools.wraps(fn)
    def _locked(*args, **kwargs):
        with CONFIG_LOCK:
            return fn(*args, **kwargs)
    return _locked


# 5 s, not 3: takeover deadlines are 45-240 s, so the extra <=2 s is noise,
# and each tick is a websocket wakeup + fragment rerun on the visitor's phone
# for as long as browser jobs are pending (12/min instead of 20/min).
_bc_poll = (st.fragment(run_every=5)(_config_locked(_bc_poll_body))
            if hasattr(st, "fragment") else None)


# Sections the phone bar can jump to: (tile key suffix, chip label).
_JUMP_SECTIONS = [("retirement", "Retirement"), ("income", "Income"), ("spending", "Spending"),
                  ("savings", "Savings"), ("debts", "Debts"), ("tax", "Tax"), ("whatif", "What if"),
                  ("freedom", "Milestones"), ("fi", "Net worth"), ("lifespan", "Lifespan"),
                  ("swr", "Withdrawal"), ("bridge", "Bridge to 59½"), ("deepdives", "Deep dives")]


def _phone_bar(results, stale: bool = False) -> None:
    """Phone-only sticky bar (theme.css shows it under 640px wide): chips that
    jump to each section, plus the headline result once the top card has
    scrolled away. The page script (components.animations) does the jumping,
    highlights the section in view, and hides chips for sections not shown."""
    from components.top_bar import _resolve_success, _resolve_target_age
    success, _hint = _resolve_success(results)
    if stale:
        success += " (old inputs)"
    age = _resolve_target_age(st.session_state.user_overrides)
    chips = "".join(f'<a role="button" data-mc-jump="{k}">{label}</a>' for k, label in _JUMP_SECTIONS)
    with st.container(key="mc-phonebar"):
        st.markdown(f'<div class="mc-phonebar"><span class="mc-phonebar-status"><b>{success}</b>'
                    f' · retire at {age}</span><nav class="mc-phonebar-chips">{chips}</nav></div>',
                    unsafe_allow_html=True)


def _spending_bar(stats) -> None:
    """Phone-only sticky bar for the Spending view (the planner's bar, minus the
    chips): the title and the average, shown once the top card has scrolled away,
    with room on the left for the ">>" button so no content scrolls under it.
    The page script toggles .mc-stuck exactly as it does for the planner's bar."""
    avg = next((v for k, v, *_ in stats if k.startswith("Average")), None) if stats else None
    tail = f' · <b>{avg}</b> / month' if avg else ""
    with st.container(key="mc-phonebar-sp"):
        st.markdown(f'<div class="mc-phonebar mc-phonebar-sp"><span class="mc-phonebar-status">'
                    f'Spending{tail}</span></div>', unsafe_allow_html=True)


def _lazy_ph(key: str, min_h: int = 320) -> None:
    """Skeleton placeholder + a hidden 'load' button for a lazy section. The
    animation engine's IntersectionObserver clicks the button when this nears
    the viewport, rerunning the enclosing fragment to render the real content —
    so off-screen charts don't render until needed (breaks up the render burst)."""
    st.markdown(
        f'<div class="mc-lazy" data-lazy="{key}" style="min-height:{min_h}px"></div>',
        unsafe_allow_html=True,
    )
    if st.button("load", key=f"_lzb_{key}"):
        st.session_state[f"_lz_{key}"] = True
        try:
            st.rerun(scope="fragment")
        except Exception:
            pass


def _safe_render(module_path: str, fn_name: str = "render", *args, **kwargs):
    """Import and call a component's render function.

    If the component isn't built yet or errors out, render a placeholder so the
    rest of the app still loads. This keeps the app usable during parallel
    development.
    """
    try:
        import importlib
        module = importlib.import_module(module_path)
        fn = getattr(module, fn_name)
        return fn(st, *args, **kwargs)
    except Exception as e:
        import traceback
        import logging
        # Log to the server console too — the inline placeholder is easy to miss,
        # so a swallowed component failure would otherwise be invisible to an operator.
        logging.getLogger("retirement_ui").exception("Component failed to render: %s", module_path)
        # User-facing copy stays plain (matching the placeholders every other
        # component shows); the exception type/message and full traceback stay
        # available one click away for debugging.
        st.error("This section couldn't be displayed.")
        with st.expander("Details", expanded=False):
            st.caption(f"`{module_path}` — {type(e).__name__}: {e}")
            st.code(traceback.format_exc())
        return None


def _topbar_run(_st, progress_container=None) -> None:
    """Run-simulation button — lives in the top bar's Run column.

    Goes inactive once results reflect the current inputs, so it's visually
    clear there's nothing to re-run until a parameter changes. The progress bar
    renders in ``progress_container`` (a full-width slot) so its label has room.
    """
    fresh = _results_are_fresh()
    if _st.button("✓ Up to date" if fresh else "▶ Run simulation",
                  width="stretch", type="primary", key="topbar_run_button",
                  disabled=fresh, help=_FRESH_RUN_HELP if fresh else None):
        _run_simulation(progress_container)


def _remember_sims() -> None:
    st.session_state["_n_simulations_saved"] = st.session_state.get("n_simulations")


def _topbar_sims(_st) -> None:
    """Simulation-count selector — lives in the top bar's Sims column."""
    _st.selectbox(
        "Simulations",
        options=SIM_COUNT_OPTIONS,
        format_func=lambda n: f"{n:,}",
        key="n_simulations",
        label_visibility="collapsed",
        help="How many simulations to run. More gives smoother, more precise results but takes longer.",
        on_change=_remember_sims,
    )
    if "_n_simulations_saved" not in st.session_state:
        st.session_state["_n_simulations_saved"] = st.session_state.get("n_simulations")


def _topbar_head(_st):
    """The top card's two rows (theme.css, "Top card layout"). Row 1: the title,
    then empty slots that top_bar.render fills with the Run button, simulation
    count and Settings once the sidebar has synced. Row 2: an empty slot for the
    metrics, then the Retirement plan | Spending switch at the bottom right. The
    title and the switch are drawn now, so the switch stays usable during a
    cold-cache autorun. Returns (view, (run_slot, sims_slot, settings_slot),
    metrics_slot); a deselected switch returns None, which main() treats as the
    plan."""
    with _st.container(key="mc-topbar-head"):
        title_slot = _st.empty()
        control_slots = (_st.empty(), _st.empty(), _st.empty())
    from utils import persist
    with _st.container(key="mc-topbar-foot"):
        metrics_slot = _st.empty()
        view = _st.segmented_control("View", ["Retirement plan", "Spending"],
                                     default=persist.main_view_default(st.session_state),
                                     key="main_view", label_visibility="collapsed")
    title = "Spending" if view == "Spending" else "Retirement planner"
    from utils import privacy
    hidden = ('<span class="mc-amounts-hidden" title="Dollar amounts are hidden. Turn this off in Settings.">'
              'Amounts hidden</span>' if privacy.is_on(st.session_state) else "")
    title_slot.markdown(f'<span class="mc-topbar-title">{title}</span>{hidden}', unsafe_allow_html=True)
    return view, control_slots, metrics_slot


def _resolve_mode():
    """'simple', 'full', or None (show the welcome screen). The owner's own
    machine -- not hosted, with a personal profile -- goes straight to the
    planner, so the welcome screen is for everyone else."""
    mode = st.session_state.get("app_mode")
    if mode in ("simple", "full", "education"):
        return mode
    try:
        from utils.hosting import is_hosted
        from components.profile_picker import load_personal_profile
        if not is_hosted() and load_personal_profile() is not None:
            st.session_state.app_mode = "full"
            from components import guided_setup
            if not guided_setup.started(st):
                guided_setup.mark_done(st)       # the owner's planner is already set up
            return "full"
    except Exception:
        pass
    return None


# The only CSS the first run sends: the real stylesheet (224 KB) and the animation engine wait
# for the browser's answer, so the answer reaches the page first. The text appears after 250 ms,
# so a quick load never flashes "Loading…".
_LOADING_CSS = (
    "<style>"
    ".st-key-mc-loading { max-width: 420px; margin: 20vh auto 0; text-align: center; }"
    ".mc-loading { color: #64748b; font-size: 16px; opacity: 0; animation: mcLoadingIn 0.2s ease 250ms forwards; }"
    "@keyframes mcLoadingIn { to { opacity: 1; } }"
    ".st-key-mc-loading .stButton { opacity: 0; pointer-events: none; animation: mcShowLate 0s 3s forwards; }"
    "@keyframes mcShowLate { to { opacity: 1; pointer-events: auto; } }"
    "</style>"
)


def _loading_screen() -> None:
    """Shown for the instant the browser takes to report saved data. A timer ends it after
    LOAD_TIMEOUT_S even when no answer ever comes (a rerun that never happens cannot check the clock)."""
    from utils import device_store
    started = (st.session_state.get(device_store.STATE_KEY_PREFIX + device_store.DEFAULT_KEY) or {}).get("started")
    st.markdown(_LOADING_CSS, unsafe_allow_html=True)
    with st.container(key="mc-loading"):
        st.markdown('<div class="mc-loading">Loading…</div>', unsafe_allow_html=True)
        if st.button("Continue", key="device_skip", type="tertiary"):
            st.session_state._device_skip = True
            st.rerun()

        @st.fragment(run_every=0.5)
        def _give_up_when_slow():
            if started is not None and device_store.timed_out(started):
                st.rerun(scope="app")
        _give_up_when_slow()


def _persist_sig(payloads: tuple | None = None) -> str:
    """Hash of the inputs the app would save right now (to tell 'nothing was edited' from 'edited').
    Display choices are left out: a new theme is not an edit."""
    from utils import device_store, persist
    payloads = payloads or persist.build_payload(st.session_state)
    return device_store.payload_hash({"p": list(payloads[:2])})


def _restore_from_device(store) -> None:
    """Once per session, before the sidebar and the auto-run draw: bring back this tab's inputs
    (a refresh), or what the visitor chose to remember on this device, or the owner's profile file.
    Display choices come back for everyone. An answer that arrives after Continue is used only if
    nothing was edited since (otherwise the current state is the newest work)."""
    if st.session_state.get("_device_restored") or store["status"] != "ready":
        return
    st.session_state._device_restored = True
    seed = st.session_state.get("_persist_seed_sig")
    if st.session_state.get("_device_skip") and seed is not None and seed != _persist_sig():
        return
    from utils import device_store, persist
    fp = persist.file_fp()
    st.session_state._persist_base = fp
    persist.apply_prefs(st, store.get("prefs"), SIM_COUNT_OPTIONS)
    source, data = persist.pick(store.get("tab"), store.get("device"), fp)
    if source == "file":
        st.toast(persist.OWNER_NOTICE, duration="long")
    if data is None:
        # No browser copy (or the owner's profile file changed and wins): the
        # session already opened on that file's overrides (_init_state), so
        # bring its extra/simple/pins sections in too. No-op without a file.
        try:
            from components.profile_picker import apply_personal_sections
            apply_personal_sections(st)
        except Exception:
            pass
        return
    failed = persist.apply(st, data, source)
    if persist.critical_failure(failed):
        st.toast(persist.RESTORE_FAILED, duration="long")
        if source == "tab":
            device_store.drop_tab(st)


def _save_to_device() -> None:
    """Keep the visitor's inputs in their own browser. The tab copy is always on (a refresh keeps
    it); the device copy only while Remember me is on. device_store writes only what changed."""
    from utils import device_store, persist
    ss = st.session_state
    store = ss.get(device_store.STATE_KEY_PREFIX + device_store.DEFAULT_KEY)
    if not isinstance(store, dict) or store.get("status") != "ready":
        return
    try:
        if ss.get("app_mode") == "full":
            ss._full_touched = True
        ss._view_saved = persist.mirror_view(ss)
        if "_persist_base" not in ss:
            ss._persist_base = persist.file_fp()
        payloads = persist.build_payload(ss)
        if ss.get("_forgot_pending") or ss.get("_forgot_sig"):
            # Forget was pressed: the tab copy stays gone until something is edited.
            sig = _persist_sig(payloads)
            if ss.pop("_forgot_pending", False):
                ss._forgot_sig = sig
            if ss.get("_forgot_sig") == sig:
                return
            ss.pop("_forgot_sig", None)
        tab, device, prefs = payloads
        device_store.save(st, tab, device, prefs)
    except Exception:
        pass


def _install_save_hook() -> None:
    from utils import persist
    persist.SAVE_HOOK = _save_to_device


_install_save_hook()


def _privacy_controls(_st) -> None:
    """Hide dollar amounts + Remember me on this device + Forget my data (both versions)."""
    from utils import privacy
    privacy.render_toggle(_st)
    from utils import device_store
    state = st.session_state.get(device_store.STATE_KEY_PREFIX + device_store.DEFAULT_KEY) or {}
    targets = state.get("targets") or {}
    unavailable = state.get("status") == "unavailable" or targets.get("device", "ok") != "ok"
    tab_blocked = state.get("status") == "unavailable" or targets.get("tab", "ok") != "ok"
    # The setting lives in a plain session key: Streamlit drops a widget's
    # value after any run that doesn't draw it (e.g. a run cut short by the
    # first simulation), which silently switched saving off.
    if "remember_device_toggle" not in st.session_state:
        st.session_state.remember_device_toggle = bool(st.session_state.get("remember_device"))
    on = _st.toggle("Remember me on this device", key="remember_device_toggle", disabled=unavailable,
                    help="Keeps your inputs in this browser after you close the tab. "
                         "The server doesn't store them. Turning this off removes the saved copy.")
    st.session_state.remember_device = bool(on)
    if tab_blocked:
        _st.caption("This browser is blocking storage (private browsing?). A refresh will lose your inputs.")
    elif on:
        _st.caption("Your inputs are saved in this browser only.")
    else:
        _st.caption("Your inputs are kept in this tab until you close it.")
    if _st.button("Forget my data on this device", key="device_forget", type="tertiary",
                  icon=":material/delete:", help="Removes your saved inputs from this tab and this browser."):
        device_store.forget(st)
        st.session_state.remember_device = False
        st.session_state.pop("remember_device_toggle", None)
        st.session_state.pop("_view_saved", None)
        st.session_state["_forgot_pending"] = True
        st.rerun()


MODES = {"simple": "Money check-up", "full": "Retirement planner",
         "education": "Learn"}


def _on_mode_switch(key: str) -> None:
    picked = st.session_state.get(key)
    mode = next((m for m, label in MODES.items() if label == picked), None)
    if mode is None:             # a late event from a switch that is no longer drawn
        return
    if mode != st.session_state.get("app_mode") and mode in ("simple", "full"):
        _share_debts(mode)
    st.session_state.app_mode = mode


def _share_debts(to_mode: str) -> None:
    """Debts are the one thing both versions share: switching copies them to
    the version you open (utils/simple_to_full). A callback, so it runs before
    the widgets are drawn and may reseed them."""
    try:
        from utils import simple_to_full as s2f
        from components import guided_setup
        ss = st.session_state
        if to_mode == "simple":
            new = s2f.debts_to_checkup(ss.get("simple_inputs"), ss.get("user_overrides"))
            if new is not None:
                ss.simple_inputs = new
                ss._simple_inputs_synced = None          # the check-up reseeds its widgets
        else:
            if guided_setup.started(st):                 # (a new setup copies them itself)
                new = s2f.debts_to_planner(ss.get("simple_inputs"), ss.get("user_overrides"))
                if new is not None:
                    ss.setdefault("user_overrides", {}).update(new)
            # The Debts widgets were not drawn while the check-up showed, so
            # Streamlit dropped their values and left only the first seed
            # (extra $0, avalanche). Reseed them from the plan's own values.
            from utils.debt_view import reseed_widgets
            reseed_widgets(ss)
    except Exception:            # never block the switch itself
        import logging
        logging.getLogger("retirement_ui").exception("Couldn't share debts across versions")


def _mode_switch(current: str, place: str = "top") -> None:
    """Money check-up | Retirement planner: the same switch on the check-up, the
    setup walkthrough and the planner. Each version keeps its own answers;
    switching never loses them. A horizontal radio styled as a segmented toggle
    (it always has a choice, unlike st.segmented_control, and Streamlit's
    AppTest can rerun it).

    ``place``: "top" is the top of the page content (check-up, setup). In the
    planner there are two radios that do the same thing, because Streamlit
    cannot draw one widget twice: "gutter" (key ``mode_switch_full``, the page's
    top gutter, used on phones and while the side panel is closed) and "sidebar"
    (key ``mode_switch_full_sidebar``, the top of the side panel). theme.css
    ("Mode switch in sidebar") shows exactly one of them."""
    key = f"mode_switch_{current}" + ("_sidebar" if place == "sidebar" else "")
    st.session_state[key] = MODES[current]
    if place == "sidebar":
        box = st.container(key="mc-mode-switch-sidebar")
    else:
        box = st.container(key="mc-mode-switch-gutter" if place == "gutter" else "mc-mode-switch",
                           horizontal=True, horizontal_alignment="right")
    with box:
        st.radio("Version", list(MODES.values()), key=key, horizontal=True,
                 label_visibility="collapsed", on_change=_on_mode_switch, args=(key,))


def _render_simple() -> None:
    """The simple money check-up (components.simple_mode), with a way across."""
    with st.container(key="mc-simple-root"):
        _mode_switch("simple")
        _safe_render("components.simple_mode")
        with st.container(border=True, key="mc-tile-simple-privacy"):
            st.markdown('<div class="mc-section">Your data</div>', unsafe_allow_html=True)
            _privacy_controls(st)


def _topbar_settings(_st) -> None:
    """Theme / profile / save-load — lives in the top bar's Settings popover."""
    _privacy_controls(_st)
    _st.divider()
    _safe_render("components.theme_toggle")
    _st.divider()
    _safe_render("components.profile_picker")
    _safe_render("components.save_load")
    _safe_render("components.print_summary")
    _safe_render("components.export_page")
    _safe_render("components.cache_panel")
    # Phone only (theme.css): the panel covers the gear, so give it a way to close.
    _st.markdown('<div class="mc-popover-done"><a role="button" data-mc-close-popover="1">Done</a></div>',
                 unsafe_allow_html=True)


def _spending_stats(st) -> list:
    """Top-card figures for the Spending view: average monthly spending and months counted."""
    try:
        from components.spending_dashboard import statement_data, session_actual
        data = statement_data(st)
        if data is None:
            return [("Statements", "none yet")]
        monthly = sum(session_actual(st, data).values())
        return [("Average spending / month", f"${monthly:,.0f}", "Avg spend / month"),
                ("Months counted", str(len(data["complete"])))]
    except Exception:
        return [("Statements", "unavailable")]


def main() -> None:
    # Saved inputs live only in the visitor's own browser: this tab's copy always (a refresh keeps
    # it), a device copy only with "Remember me". The first run of each session waits for the
    # browser's one answer, so the welcome screen doesn't flash before a saved copy is restored.
    # That run sends only a tiny loading style: the full stylesheet and the animation engine wait
    # for run 2, so the answer reaches the page first.
    from utils import device_store
    store = device_store.sync(st)
    if device_store.waited_too_long(st):
        st.session_state._device_skip = True      # a slow browser counts as Continue: the reader stays
    if store["status"] == "loading" and not st.session_state.get("_device_skip"):
        _loading_screen()
        st.stop()
    _init_state()
    if (store["status"] == "loading" and st.session_state.get("_device_skip")
            and "_persist_seed_sig" not in st.session_state):
        # Continue was pressed before the answer came: remember what "nothing edited" looks like.
        st.session_state._persist_seed_sig = _persist_sig()
    _restore_from_device(store)
    from utils import persist
    persist.reapply_view(st.session_state)
    _drain_extras()
    _inject_css()

    # Dark-mode + font CSS must be injected always (not only when the Settings
    # popover is open), so it happens here at the top based on persisted state.
    try:
        from components.theme_toggle import inject_theme_css, inject_font_css
        inject_theme_css(st)
        inject_font_css(st)
    except Exception:
        pass

    # Animation & interaction layer (hover, count-up, reveals, ripple, sliding
    # segmented indicator, celebration confetti, …). Injected after the theme so
    # its CSS can reference the theme tokens; the JS engine re-installs per run.
    try:
        from components.animations import inject_animations
        inject_animations(st)
    except Exception:
        pass

    # Which version: the welcome screen picks; the simple check-up and the full
    # planner each render on their own (the simple one never touches the engine).
    mode = _resolve_mode()
    if mode is None:
        with st.container(key="mc-welcome"):
            from components import welcome
            chosen = welcome.render(st)
        if chosen:
            st.session_state.app_mode = chosen
            st.rerun()
        return
    if mode == "simple":
        _render_simple()
        _save_to_device()
        return
    if mode == "education":
        # Retirement Education Mode: lessons only, no simulation. Exercises
        # are hypothetical and never touch the saved plan; progress rides
        # the persisted le_ extras (education/progress.py). Cancel any
        # pending planner work so no run/overlay follows the visitor here.
        try:
            from utils import browser_compute as _bc
            from utils import sim_runner as _sr
            _bc.cancel(st)
            _sr.cancel_entries(st.session_state.pop("_extras_bg", None))
        except Exception:
            pass
        st.session_state.pop("_extras_pending", None)
        st.session_state.pop("_main_pending", None)
        st.session_state["_extras_gen"] = st.session_state.get("_extras_gen", 0) + 1
        with st.container(key="mc-education-root"):
            _mode_switch("education")
            try:
                from education.dashboard import render_dashboard
                render_dashboard()
            except Exception:
                import logging
                logging.getLogger("retirement_ui").exception("Education Mode failed")
                st.error("Lessons couldn't be displayed.")
        _save_to_device()
        return

    # Browser computation: drawn first on every full-mode run (hidden) so its
    # workers stay alive across reruns -- including during the guided setup,
    # which gives them time to download Pyodide before the first run.
    from utils import browser_compute
    browser_compute.render(st)
    # The poll is drawn only while a browser job is pending. Its slot is always drawn, so a
    # job that starts or ends does not move every element below it (the browser would
    # rebuild the whole page).
    with st.container(key="mc-bc-poll-slot"):
        if browser_compute.pending(st) and _bc_poll is not None:
            _bc_poll()
        else:
            st.empty()

    # New planner visitors get the guided setup first, starting from their
    # check-up answers if they used it. It replaces the planner and its side
    # panel until they finish or skip.
    from components import guided_setup
    if not guided_setup.started(st):
        guided_setup.begin(st, st.session_state.get("simple_inputs"))
    if guided_setup.active(st):
        with st.container(key="mc-setup-root"):
            _mode_switch("full")
            _safe_render("components.guided_setup")
        _save_to_device()
        return
    _mode_switch("full", place="gutter")

    # Full-width slot for the Run-simulation progress bar. Created BEFORE the top
    # bar (whose Run button fires inline during its own render) so the bar has the
    # whole content width — inside the narrow top-bar column its label wrapped at
    # 100%. Empty renders zero-height, so it's invisible outside a run.
    progress_slot = st.empty()

    # -------- Fixed top bar (full width) --------
    # Metrics + Run button + simulation-count selector + a Settings popover
    # (theme / profile / save-load).
    #
    # The slot is created HERE (so the bar keeps its DOM position above the main
    # panel) but is FILLED AFTER the sidebar renders. The sidebar sections are
    # what write the widget values back into ``user_overrides``
    # (e.g. sec_about_you -> TARGET_RETIREMENT_AGE); rendering the bar before
    # them made every metric read the PREVIOUS rerun's overrides, so the top bar
    # sat one edit behind the sidebar (drag the age slider 40->43 and the bar
    # showed 42). Deferring the fill makes it read post-sidebar state.
    # The top card is built NOW: its title row (title, plus empty slots for the
    # controls) and its bottom row (an empty slot for the metrics, then the
    # Retirement plan | Spending switch); the slots are filled after the sidebar +
    # autorun (below). Drawing the switch here keeps it usable during a
    # cold-cache autorun, and deciding the view before the autorun means opening
    # Spending never waits on a Monte Carlo (it shares nothing with the
    # simulation). The autorun's once-per-session guard is untouched, so it fires
    # the first time the plan view is shown.
    topbar_slot = st.empty()
    with topbar_slot.container(key="mc-topbar"):
        view, control_slots, topbar_body = _topbar_head(st)
        spending_view = view == "Spending"

    # -------- Sidebar (inputs) --------
    with st.sidebar:
        # The version switch, above the first section (the page's own copy is
        # shown instead on phones and while this panel is closed).
        _mode_switch("full", place="sidebar")
        # Linear walkthrough, in advisor order (11 sections + FAQ). House comes
        # before Expenses: Expenses reads its rent-or-own choice for the total.
        # Debts follow Expenses (their payments are a monthly outflow too) and
        # come before Investments, whose "Left to save" leaves them out.
        _safe_render("components.sec_about_you")
        _safe_render("components.sec_family")
        _safe_render("components.sec_income")
        _safe_render("components.sec_taxes")
        _safe_render("components.sec_house")
        _safe_render("components.sec_expenses")
        _safe_render("components.sec_debts")
        _safe_render("components.account_inputs")     # Accounts (starting balances)
        _safe_render("components.sec_investments")    # saving each year + returns and mix
        _safe_render("components.sec_retirement_goals")  # titled "Retirement"
        _safe_render("components.sec_assumptions")

        _safe_render("components.faq")
        # Phones only (theme.css): a sticky button that closes the full-screen
        # inputs panel, and starts the run when inputs changed (page script).
        st.markdown('<div class="mc-show-results"><a role="button" data-mc-show-results="1">'
                    'Show results</a></div>', unsafe_allow_html=True)

    # Compute everything the page shows, without waiting for button clicks.
    # Must run AFTER the sidebar has synced user_overrides (so it uses the real
    # inputs) and BEFORE the top bar / main panel paint (so they see results).
    if not spending_view:
        _autorun_all(progress_container=progress_slot)
    if st.session_state.get("_main_pending"):
        progress_slot.progress(0.9, text="Finishing in your browser…")

    # Now that the sidebar has synced user_overrides, paint the top bar.
    spending_stats = _spending_stats(st) if spending_view else None
    with topbar_body:
        _safe_render("components.top_bar",
                     results=st.session_state.results,
                     overrides=st.session_state.user_overrides,
                     profile=st.session_state.get("profile"),
                     run_render=functools.partial(_topbar_run, progress_container=progress_slot),
                     sims_render=_topbar_sims,
                     settings_render=_topbar_settings,
                     control_slots=control_slots,
                     stats=spending_stats,
                     stale=_results_are_stale())


    # Spending view: statements only, no simulation.
    # Inputs are final here (sidebar synced, top card drawn): save now, not at
    # the end of the run -- the lazy chart sections below trigger reruns that
    # often cut a long run short before it reaches the bottom.
    _save_to_device()

    if spending_view:
        _spending_bar(spending_stats)
        _safe_render("components.spending_dashboard")
        return

    # Always drawn, so the elements below keep their place whether or not the banner shows.
    with st.container(key="mc-setup-banner-slot"):
        if guided_setup.skipped(st):
            guided_setup.render_banner(st)
        else:
            # Streamlit does not send an empty container, so the slot would vanish and every
            # element below would move. An empty placeholder keeps it (it draws nothing).
            st.empty()

    # -------- Main panel — organized into topic sections --------
    # Deterministic charts auto-update from sidebar inputs; results-dependent
    # ones fill in after a run. Each section renders regardless so its layout is
    # stable; the results-based pieces self-guard (render nothing pre-run).
    results = st.session_state.results
    whatif_results = st.session_state.get("whatif_results")

    def _run_hint(what: str) -> None:
        if results is None:
            st.caption(f"Run a simulation to see {what}.")

    # Staleness banner. The top bar recomputes Net worth / Income / Target age
    # LIVE from the sidebar but takes Success rate from the stored run, so after
    # any edit the two disagree with no marker. The fingerprint recorded by
    # `_run_simulation` already tracks exactly this (it's what disables the Run
    # button) — surface it, the way the FI-number and SWR sections do for their
    # own cached results.
    _phone_bar(results, stale=_results_are_stale())

    # The slot is always drawn. A warning that came and went would move every element
    # below it, and the browser would rebuild all the charts.
    stale_slot = st.empty()
    if _results_are_stale():
        stale_slot.warning("Your inputs changed since this simulation ran. The results "
                           "below, including the chance of success at the top, still use the "
                           "old inputs. Click **Run simulation** to refresh.")

    # Collapse all / Expand all for the section tiles below. A click on a tile's
    # heading folds that tile. The page script (components.animations,
    # "collapsible section tiles") does the folding in the browser: instant, no
    # rerun, remembered in the browser.
    st.markdown('<div class="mc-fold-all" role="group" aria-label="Sections">'
                '<a role="button" tabindex="0" data-mc-fold-all="1">Collapse all</a>'
                '<a role="button" tabindex="0" data-mc-fold-all="0">Expand all</a></div>',
                unsafe_allow_html=True)

    # Tiles run from most basic to most niche: the answer, then money in,
    # out, saved and owed, taxes, what-ifs, then FIRE and early-retirement
    # tools, and the deep dives last. Keep _JUMP_SECTIONS in the same order.
    # ==================== 1. RETIREMENT ====================
    with st.container(border=True, key="mc-tile-retirement"):
        st.markdown('<div class="mc-section">Retirement</div>', unsafe_allow_html=True)
        @_as_fragment
        def _sec_portfolio():
            _safe_render("components.portfolio_breakdown",
                         user_overrides=st.session_state.user_overrides, show_header=False)
        _sec_portfolio()
        _safe_render("components.net_worth_projection_chart", results=results)
        if results:
            _safe_render("components.hero_metric", results=results)
            # Ways to reach your goal: a fragment, so Try it / Cancel redraw only the card.
            @_as_fragment
            def _sec_goal_levers():
                _safe_render("components.goal_levers", results=results)
            _sec_goal_levers()
            _safe_render("components.decision_narrative", results=results)
            _safe_render("components.success_by_age", results=results)
            _safe_render("components.stats_row", results=results)
            # Below-the-fold Retirement charts — lazy (load as you scroll down).
            @_as_fragment
            def _sec_ret_more():
                if st.session_state.get("_lz_ret_more"):
                    _safe_render("components.net_worth_box_chart", results=results)
                    _safe_render("components.first_decade_stress", results=results)
                    _safe_render("components.allocation_chart", results=results)
                else:
                    _lazy_ph("ret_more", 700)
            _sec_ret_more()
        else:
            _run_hint("your earliest retirement age, chance of success and portfolio projection")

    # ==================== 2. INCOME ====================
    @_as_fragment
    def _tile_income():
        with st.container(border=True, key="mc-tile-income"):
            st.markdown('<div class="mc-section">Income</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_income"):
                _safe_render("components.income_over_time", results=results)
            else:
                _lazy_ph("income", 590)
    _tile_income()

    # ==================== 3. SPENDING ====================
    @_as_fragment
    def _tile_spending():
        with st.container(border=True, key="mc-tile-spending"):
            st.markdown('<div class="mc-section">Spending</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_spending"):
                _safe_render("components.spending_chart", results=results)
                if results:
                    _safe_render("components.spending_range_chart", results=results)
                    _safe_render("components.withdrawal_drawdown_chart", results=results)
            else:
                _lazy_ph("spending", 1450)
    _tile_spending()

    # ==================== 4. SAVINGS ====================
    @_as_fragment
    def _tile_savings():
        with st.container(border=True, key="mc-tile-savings"):
            st.markdown('<div class="mc-section">Savings</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_savings"):
                # Both charts show the simulation's own contributions, so they
                # need a run (as the savings-rate chart always did).
                if results:
                    _safe_render("components.savings_projection_chart", results=results)
                    _safe_render("components.savings_rate_chart", results=results)
                else:
                    _run_hint("your savings by account and savings rate over time")
            else:
                _lazy_ph("savings", 1170)
    _tile_savings()

    # ==================== 5. DEBT PAYOFF ====================
    # Always shown (with a one-line prompt when there are no debts) so the
    # payoff tools and "Things to know" are easy to find. Instant: no
    # simulation, only the payoff math; lazy like its neighbours.
    @_as_fragment
    def _tile_debts():
        with st.container(border=True, key="mc-tile-debts"):
            st.markdown('<div class="mc-section">Debt payoff</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_debts"):
                _safe_render("components.debt_payoff", results=results)
            else:
                _lazy_ph("debts", 420)
    _tile_debts()

    # ==================== 6. TAX ====================
    @_as_fragment
    def _tile_tax():
        with st.container(border=True, key="mc-tile-tax"):
            st.markdown('<div class="mc-section">Tax</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_tax"):
                if results:
                    _safe_render("components.tax_tab", results=results)
                else:
                    _run_hint("your projected taxes by year")
            else:
                _lazy_ph("tax", 690)
    _tile_tax()

    # ==================== 7. WHAT IF ====================
    # Lazy: its charts render only once scrolled near.
    @_as_fragment
    def _tile_whatif():
        with st.container(border=True, key="mc-tile-whatif"):
            st.markdown('<div class="mc-section">What if</div>', unsafe_allow_html=True)
            if not results:
                _run_hint("what-if comparisons")
            elif st.session_state.get("_lz_whatif"):
                _safe_render("components.whatif_retirement_curve", results=results)
                st.divider()
                if whatif_results and whatif_results.get("active_toggles"):
                    _safe_render("components.what_if_pane", results=whatif_results)
                _safe_render("components.scenario_compare", results=results)
            else:
                _lazy_ph("whatif", 500)
    _tile_whatif()

    # ==================== 8. FREEDOM MILESTONES ====================
    # Net worth rungs, Coast FIRE / FIRE by place, and other freedom markers. The
    # quick rule needs no simulation; each place has its own Confirm button.
    with st.container(border=True, key="mc-tile-freedom"):
        _safe_render("components.freedom_milestones", results=results)

    # ==================== 9. NET WORTH TO RETIRE (FI number) ====================
    # "How much do we need?" (net-worth trigger) as a complement to "when?".
    # Self-contained: has its own button + sweep, independent of the main run.
    with st.container(border=True, key="mc-tile-fi"):
        _safe_render("components.fi_number_section")

    # ==================== 10. LIFE EXPECTANCY ====================
    # Lazy: renders when scrolled near;
    # each tile is its own fragment, so loading one doesn't touch the others.
    @_as_fragment
    def _tile_lifespan():
        with st.container(border=True, key="mc-tile-lifespan"):
            # Heading drawn here, not by the section: the tile has its heading
            # (and so its collapse toggle) before the lazy content loads.
            st.markdown('<div class="mc-section">Your life expectancy</div>', unsafe_allow_html=True)
            if st.session_state.get("_lz_lifespan"):
                _safe_render("components.life_expectancy_section", show_header=False)
            else:
                _lazy_ph("lifespan", 1030)
    _tile_lifespan()

    # ==================== 11. SAFE WITHDRAWAL RATE ====================
    # Personalized 4%-rule: button-gated sweep (independent of the main run).
    with st.container(border=True, key="mc-tile-swr"):
        _safe_render("components.swr_curve_section", results=results)

    # ==================== 12. BRIDGE TO 59½ ====================
    # Penalty-free liquidity through the pre-59.5 gap years (results-dependent).
    # The slot is an unbordered container: Streamlit draws nothing for it while it is empty, and
    # it holds the tile's place so the page does not shift when results arrive. The bordered tile
    # exists only with results, so the phone chips see no tile before a run.
    with st.container(key="mc-bridge-slot"):
        if results:
            with st.container(border=True, key="mc-tile-bridge"):
                _safe_render("components.bridge_years_gauge", results=results)
        else:
            st.empty()   # keeps the slot (see the setup banner slot above)

    # ==================== 13. DEEP DIVES ====================
    @_as_fragment
    def _tile_deepdives():
        with st.container(border=True, key="mc-tile-deepdives"):
            st.markdown('<div class="mc-section">Deep dives</div>', unsafe_allow_html=True)
            if not results:
                _run_hint("trajectories, withdrawals, sensitivity, stress tests, Roth conversions "
                          "and mortgage paydown")
            elif st.session_state.get("_lz_deepdives"):
                labels = ["Trajectories", "Withdrawal", "Sensitivity", "Stress tests",
                          "Roth conversions", "Mortgage paydown"]
                from utils import persist
                tabs = st.tabs(labels, default=persist.tab_default("mc-tile-deepdives", labels))
                with tabs[0]:
                    _safe_render("components.trajectories_tab", results=results)
                with tabs[1]:
                    _safe_render("components.withdrawal_tab", results=results)
                with tabs[2]:
                    _safe_render("components.sensitivity_tab", results=results)
                with tabs[3]:
                    # The historical replay on top, then the one-click shocks.
                    _safe_render("components.historical_backtest", results=results)
                    st.markdown('<div class="mc-section">One-click shocks</div>',
                                unsafe_allow_html=True)
                    _safe_render("components.stress_presets", results=results)
                with tabs[4]:
                    _safe_render("components.roth_optimizer_tab", results=results)
                with tabs[5]:
                    _safe_render("components.mortgage_paydown_tab", results=results)
            else:
                _lazy_ph("deepdives", 600)
    _tile_deepdives()

    # After the page is drawn: a browser job the server must take over, then
    # the analyses queued for the server (one per run, each followed by a rerun).
    if browser_compute.take_over_one(st):
        st.rerun()
    if browser_compute.unsent(st):
        st.rerun()                      # hand the new jobs to the browser
    _server_extras_step()


if __name__ == "__main__":
    # One visitor's rerun at a time: the UI and the engine share one config module
    # (see sim_runner.CONFIG_LOCK), so overlapping sessions could see each other's
    # inputs. Reruns from cache take well under a second; a fresh simulation makes
    # other visitors wait for it to finish.
    from utils.sim_runner import CONFIG_LOCK
    from utils import session_wake
    with CONFIG_LOCK, session_wake.running(st):
        main()
