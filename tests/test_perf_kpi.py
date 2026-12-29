"""Perf KPI harness stays importable and baseline file stays parseable."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_perf_kpi_harness_imports():
    spec = importlib.util.spec_from_file_location(
        "perf_kpi", ROOT / "tools" / "perf_kpi.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.OVERRIDES["CURRENT_ANNUAL_EXPENSES"] > 0


def test_perf_baseline_has_kpis():
    data = json.loads((ROOT / "docs" / "perf_baseline.json").read_text())
    for key in ("primary_500_s", "full_plan_s", "age_scan_s", "learn_render_s",
                "learn_rerun_s", "payload_static_bytes", "browser_calls_scan"):
        assert data[key] > 0
