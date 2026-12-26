"""CI reliability regressions: session-wake lifecycle, test isolation, sharding.

Each test here pins a failure mode that made CI red or hung without naming a
culprit: a waker timer firing after its session's event loop closed, shared
state leaking between tests (order dependence), and the CI shard split
dropping or duplicating a test file.
"""
import asyncio
import glob
import importlib.util
import os
import sys
import types

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from utils import session_wake  # noqa: E402


def _live_request(loop):
    ctx = types.SimpleNamespace(query_string="", page_script_hash="",
                                cached_message_hashes=set(), context_info=None)
    return session_wake._LiveRequest(session=object(), loop=loop, ctx=ctx)


def test_live_request_on_a_closed_loop_stops_the_waker_instead_of_raising():
    """A timer can fire after the session (or a test's Runtime) tore its loop
    down. That used to raise RuntimeError('Event loop is closed') and leave
    the waker re-arming retries against a dead session."""
    loop = asyncio.new_event_loop()
    loop.close()
    request = _live_request(loop)
    waker = session_wake.Waker(request, delay=0, retry=0)
    request.waker = waker
    request()                                   # must not raise
    assert waker._stopped
    waker.poke()                                # and never re-arms
    waker.retry_later()
    assert waker._timer is None


def test_live_request_stops_the_waker_when_the_loop_closes_mid_call():
    class ClosingLoop:
        def is_closed(self):
            return False

        def call_soon_threadsafe(self, *args):
            raise RuntimeError("Event loop is closed")

    request = _live_request(ClosingLoop())
    waker = session_wake.Waker(request, delay=0, retry=0)
    request.waker = waker
    request()                                   # must not raise
    assert waker._stopped


def test_a_stopped_waker_takes_no_new_work():
    waker = session_wake.Waker(lambda: None, delay=0, retry=0)
    waker.stop()
    handle = types.SimpleNamespace(dropped=False, ready=lambda: True)
    waker.watch(handle)
    waker.poke()
    assert waker._handles == []
    assert waker._timer is None


def test_request_rerun_treats_a_shut_down_session_as_done():
    for name in ("SHUTDOWN_REQUESTED", "SHUTDOWN"):
        session = types.SimpleNamespace(
            _state=types.SimpleNamespace(name=name), _scriptrunner=object())
        assert session_wake.request_rerun(session, data=None) is True


# ------------------------------------------------------------- test isolation
# The pair below runs in definition order: the first test leaks into every
# piece of shared state conftest isolates, the second proves none of it
# survived. Run alone, the second test still passes (the defaults hold).

def test_a_leaks_into_shared_state():
    from retirement_sim import config as cfg
    cfg.YOUR_AGE = 999
    cfg.CI_RELIABILITY_LEAK = "leaked"
    os.environ["RETIREMENT_SIM_CI_LEAK"] = "1"
    os.environ["CI_LEAK_TEST_UI"] = "/nowhere"
    sys.path.insert(0, "/nowhere-ci-leak")


def test_b_shared_state_was_restored():
    from retirement_sim import config as cfg
    assert cfg.YOUR_AGE != 999
    assert not hasattr(cfg, "CI_RELIABILITY_LEAK")
    assert "RETIREMENT_SIM_CI_LEAK" not in os.environ
    assert "CI_LEAK_TEST_UI" not in os.environ
    assert "/nowhere-ci-leak" not in sys.path


def test_tests_do_not_use_the_disk_cache():
    """conftest turns the disk tier off, so a warm repo-root .sim_cache from
    using the app cannot change what a test computes or how long it takes."""
    assert os.environ.get("RETIREMENT_SIM_DISK_CACHE") == "0"


# ------------------------------------------------------------------ CI shards

def _shard_module():
    path = os.path.join(_ROOT, "tools", "ci_test_shard.py")
    spec = importlib.util.spec_from_file_location("ci_test_shard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ci_shards_partition_the_suite_without_overlap_or_gaps():
    module = _shard_module()
    files = glob.glob(os.path.join(_ROOT, "tests", "test_*.py"))
    shards = [module.shard_files(files, i, 6) for i in range(6)]
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == sorted(files)        # every file exactly once


def test_ci_shards_balance_estimated_duration_not_file_size():
    """Size balancing put persist+mc_jobs+results_tiles+fi_number in one
    shard, which hit the 30-minute job cap while another shard took ~10
    minutes (2026-12-20 CI). Shards must balance by estimated duration."""
    module = _shard_module()
    files = glob.glob(os.path.join(_ROOT, "tests", "test_*.py"))
    shards = [module.shard_files(files, i, 6) for i in range(6)]
    loads = [sum(module.file_weight(f) for f in shard) for shard in shards]
    assert max(loads) < 1.15 * (sum(loads) / len(loads)), loads
    # 4 shards at an estimated 25.7m still hit the 30m cap on PR #18, and
    # shard 2/6 (est. 18.8m) cancelled at 30m on 2026-12-25 because its
    # heavy files were underweighted; after reweighting those files the
    # honest estimate is ~20.5m/shard. Keep it under 21.7m so slow
    # runners keep ~8m of margin under the cap.
    assert max(loads) < 1300, loads
    # The measured heavy files must not pile into one shard again. (The
    # persist/mode-switch/top-card/collapsible AppTests left this set
    # 2026-12-25: cap_app_simulations cut them to layout-only sim counts.)
    heavy = {"test_mc_jobs.py", "test_results_tiles_wording.py",
             "test_fi_number.py", "test_page_script.py",
             "test_privacy.py", "test_widget_default_race.py"}
    for shard in shards:
        names = {os.path.basename(f) for f in shard}
        assert len(names & heavy) <= 2, names & heavy
        # The split-out persist AppTests must not recombine.
        assert len(names & {"test_persist_apptest.py", "test_persist_apptest_b.py",
                            "test_persist_apptest_c.py",
                            "test_persist_income_tile.py"}) <= 1
    # Deterministic: same checkout, same split.
    assert module.shard_files(files, 0, 6) == shards[0]


# ------------------------------------------------------- failure annotations

def test_ci_annotation_starts_on_its_own_line(capfd):
    """The Actions runner only parses workflow commands at a line start.
    sessionfinish runs while pytest's -q progress line is unterminated, so
    an annotation written without a leading newline is glued to "[100%]"
    and dropped -- red shards that name no failing test (2026-12-20)."""
    spec = importlib.util.spec_from_file_location(
        "retpy_tests_conftest", os.path.join(_ROOT, "tests", "conftest.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._annotation("error", "pytest failures 1/1 (1 failing)", "FAILED x::y")
    out = capfd.readouterr().out
    assert out.startswith("\n::error title=pytest failures 1/1 (1 failing)::FAILED x::y\n")


def test_slow_shards_partition_the_slow_files_without_overlap_or_gaps():
    """The slow+integration tier is one 42-minute job (2026-12-21) that
    collects every test file to run ~40 tests. ``--slow`` shards must cover
    exactly the files with slow/integration markers, once each, balanced
    enough that no shard re-creates the single-job critical path."""
    module = _shard_module()
    files = glob.glob(os.path.join(_ROOT, "tests", "test_*.py"))
    slow = module.slow_files(files)
    assert slow and len(slow) < len(files) // 4
    shards = [module.shard_files(slow, i, 4, weight=module.slow_weight) for i in range(4)]
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == sorted(slow)
    loads = [sum(module.slow_weight(f) for f in shard) for shard in shards]
    assert max(loads) < 0.4 * sum(loads), loads
    assert module.shard_files(slow, 0, 4, weight=module.slow_weight) == shards[0]
