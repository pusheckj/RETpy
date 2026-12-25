"""Stale-module guard: a pre-deploy sim_runner in the running server must
not crash the new app.py (live error Dec 25, 2026: no plan_primary_analysis)."""
import ast
import os
import sys
import types

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from utils import sim_runner as sr  # noqa: E402


def _helper():
    src = open(os.path.join(_ROOT, "ui", "app.py")).read()
    fn = next(n for n in ast.parse(src).body
              if isinstance(n, ast.FunctionDef) and n.name == "_fresh_sim_runner")
    ns = {}
    exec(compile(ast.Module([fn], []), "app.py", "exec"), ns)
    return ns["_fresh_sim_runner"]


def test_stale_module_is_reloaded(monkeypatch):
    stale = types.ModuleType("utils.sim_runner")
    stale.plan_full_analysis = sr.plan_full_analysis  # old copy: no new fns
    monkeypatch.setitem(sys.modules, "utils.sim_runner", stale)
    out = _helper()()
    assert hasattr(out, "plan_primary_analysis")
    assert hasattr(out, "plan_age_scan")


def test_fresh_module_untouched():
    assert _helper()() is sr
