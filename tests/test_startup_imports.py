"""Startup/import budget: light paths must not drag in heavy modules.

Each check runs in a fresh interpreter (sys.modules is process-global, so
in-process asserts would depend on test order). KPI intent: the welcome
screen, money check-up and Learn home render without numpy / the full
simulation engine / the whole curriculum parsed first; those load on use.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _loaded(code):
    """Modules present in sys.modules after running ``code`` fresh."""
    script = (
        "import sys\n"
        f"sys.path.insert(0, {ROOT!r})\n"
        f"sys.path.insert(0, {os.path.join(ROOT, 'ui')!r})\n"
        + code
        + "\nprint(','.join(sorted(sys.modules)))\n"
    )
    out = subprocess.run([sys.executable, "-c", script], capture_output=True,
                         text=True, timeout=120, check=True)
    return set(out.stdout.strip().split(","))


def test_config_and_debts_do_not_load_engine_or_numpy():
    mods = _loaded("from retirement_sim import config, debts\n")
    assert "retirement_sim.account_simulation" not in mods
    assert "numpy" not in mods


def test_engine_names_still_load_lazily():
    mods = _loaded(
        "from retirement_sim import AccountPortfolio, config\n"
        "assert AccountPortfolio is not None and config is not None\n")
    assert "retirement_sim.account_simulation" in mods


def test_widget_guard_does_not_load_numpy():
    mods = _loaded("from utils import widget_guard\n")
    assert "numpy" not in mods


def test_widget_guard_toggle_accepts_numpy_bool():
    _loaded(
        "import numpy as np\n"
        "from utils.widget_guard import _own_toggle\n"
        "out = _own_toggle(['label'], {}, np.True_)\n"
        "assert out is not None and out[1].get('value') is True\n"
        "assert _own_toggle([True], {}, 1) is None\n")


def test_learn_dashboard_does_not_parse_curriculum():
    mods = _loaded("from education.dashboard import render_dashboard\n")
    assert "education.content_mvp" not in mods
    assert "education.content_mvp2" not in mods
    assert "education.topics" not in mods
    assert "numpy" not in mods


def test_simple_mode_does_not_load_plotly_or_engine():
    mods = _loaded("from components import simple_mode\n")
    assert "plotly.graph_objects" not in mods
    assert "retirement_sim.account_simulation" not in mods
    assert "numpy" not in mods
