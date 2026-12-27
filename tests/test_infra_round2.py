"""Infra round: historical data vintage, locked setup, CI failure naming,
moment-matched return draw, JSON cache outside the tree, profile isolation."""
import os
import re
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ui"))


# (20) historical data through 2025, 2024 no longer an estimate
def test_historical_data_through_2025():
    from retirement_sim import config as cfg
    from retirement_sim import historical_returns as hist

    assert max(hist.HISTORICAL_RETURNS) == 2025
    assert hist.HISTORICAL_RETURNS[2024] == (0.2137, -0.0440)
    assert hist.HISTORICAL_RETURNS[2025] == (0.1458, 0.0493)
    assert cfg.HISTORICAL_RETURNS[2024] == 0.249
    assert cfg.HISTORICAL_RETURNS[2025] == 0.177
    years = sorted(hist.HISTORICAL_RETURNS)
    assert years == list(range(1926, 2026))          # no gaps
    # Scenario means still describe the series (rounded as labeled).
    stocks = [v[0] for v in hist.HISTORICAL_RETURNS.values()]
    bonds = [v[1] for v in hist.HISTORICAL_RETURNS.values()]
    assert np.mean(stocks) == pytest.approx(0.087, abs=0.002)
    assert np.mean(bonds) == pytest.approx(0.031, abs=0.002)


# (19) every setup guide installs the same locked pieces
def _pins(path):
    out = {}
    for line in open(os.path.join(ROOT, path), encoding="utf-8"):
        m = re.match(r"([A-Za-z0-9_.-]+)==([^\s#]+)", line.strip())
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def test_setup_guides_use_locked_requirements():
    locked = _pins("ui/requirements.txt")
    assert locked and all("==" in line or not line.strip()
                          or line.startswith("#")
                          for line in open(os.path.join(ROOT, "ui/requirements.txt")))
    engine = _pins("requirements.txt")
    assert engine and all(locked[k] == v for k, v in engine.items())
    shim = open(os.path.join(ROOT, "ui/requirements-ui.txt"), encoding="utf-8").read()
    assert "-r requirements.txt" in shim
    for guide in ("README.md", "HOW_TO_RUN.md", "CONTRIBUTING.md",
                  "ui/README_UI.md", "ui/run.sh", "ui/run.bat"):
        text = open(os.path.join(ROOT, guide), encoding="utf-8").read()
        # Guides may mention the compatibility shim to explain it, but
        # must never tell anyone to install from it: the locked list is
        # ui/requirements.txt. (PR #39 added such an explanation to
        # ui/README_UI.md and tripped a blanket no-mention assert.)
        assert not re.search(r"pip3?\s+install[^\n]*requirements-ui", text), guide
        assert not re.search(r"-r\s+\S*requirements-ui", text), guide
        assert "ui/requirements.txt" in text or "ui\\requirements.txt" in text, guide
    # No guide installs an unpinned package list.
    for guide in ("README.md", "HOW_TO_RUN.md", "CONTRIBUTING.md",
                  "docs/GETTING_STARTED.md", "ui/README_UI.md"):
        for line in open(os.path.join(ROOT, guide), encoding="utf-8"):
            if "pip install" in line or "pip3 install" in line:
                assert ">=" not in line, (guide, line)


# (18) collection/fresh-machine failures are named in CI annotations
def test_ci_annotations_cover_collection_errors(monkeypatch, capfd):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "retpy_conftest", os.path.join(ROOT, "tests", "conftest.py"))
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(conftest, "_CI_FAILURES", [])
    monkeypatch.setattr(conftest, "_CI_DURATIONS", [])

    class Report:
        failed = True
        nodeid = "tests/test_broken.py"
        longrepr = "ModuleNotFoundError: No module named 'streamlit'"

    conftest.pytest_collectreport(Report())
    assert conftest._CI_FAILURES and "collection" in conftest._CI_FAILURES[0][0]
    conftest.pytest_sessionfinish(None, 2)
    out = capfd.readouterr().out
    assert "::error" in out and "test_broken.py" in out

    # A bare nonzero exit with no per-test report is still named.
    monkeypatch.setattr(conftest, "_CI_FAILURES", [])
    conftest.pytest_sessionfinish(None, 5)
    out = capfd.readouterr().out
    assert "exit status 5" in out


# (10) clamped draw keeps the configured mean and volatility
def test_blended_draw_moments_match_configuration():
    import retirement_sim.account_simulation as sim
    import retirement_sim.config as cfg

    for alloc in (1.0, 0.8, 0.6):
        np.random.seed(7)
        draws = [sim.calculate_blended_return(alloc, 1 - alloc) for _ in range(40000)]
        mu = (alloc * (cfg.EXPECTED_STOCK_RETURN - cfg.INVESTMENT_FEE_RATE)
              + (1 - alloc) * (cfg.EXPECTED_BOND_RETURN - cfg.INVESTMENT_FEE_RATE))
        var = (alloc ** 2 * cfg.STOCK_VOLATILITY ** 2
               + (1 - alloc) ** 2 * cfg.BOND_VOLATILITY ** 2
               + 2 * alloc * (1 - alloc) * cfg.STOCK_BOND_CORRELATION
               * cfg.STOCK_VOLATILITY * cfg.BOND_VOLATILITY)
        assert np.mean(draws) == pytest.approx(mu, abs=0.004)
        assert np.std(draws) == pytest.approx(var ** 0.5, abs=0.004)
        assert min(draws) >= -0.35 and max(draws) <= 0.50


def test_clamped_moment_solver_is_exact():
    import retirement_sim.account_simulation as sim

    for mu, sigma in ((0.087, 0.20), (0.076, 0.157), (0.03, 0.087), (-0.02, 0.25)):
        m, s = sim._moment_matched_clamp_params(mu, sigma)
        mean, var = sim._clamped_moments(m, s)
        assert mean == pytest.approx(mu, abs=1e-9)
        assert var == pytest.approx(sigma ** 2, abs=1e-9)


def test_clamped_moment_cache_key_is_exact():
    # A rounded cache key let a warm cache answer a (mu, sigma) differing
    # only past the 12th decimal with an earlier plan's solve, so the same
    # seeded plan gave last-bit-different numbers serially vs in the pool
    # (PR #16 slow tier). Each exact pair must get its own solve.
    import retirement_sim.account_simulation as sim

    mu, sigma = 0.061234567890123, 0.141234567890123
    near = mu + 2e-13
    assert round(mu, 12) == round(near, 12)
    sim._CLAMP_SOLVE_CACHE.pop((mu, sigma), None)
    sim._CLAMP_SOLVE_CACHE.pop((near, sigma), None)
    first = sim._moment_matched_clamp_params(mu, sigma)
    second = sim._moment_matched_clamp_params(near, sigma)
    assert (mu, sigma) in sim._CLAMP_SOLVE_CACHE
    assert (near, sigma) in sim._CLAMP_SOLVE_CACHE
    assert first != second


# (9) cache: JSON, outside the project tree, no pickle anywhere
def test_disk_cache_json_outside_tree(tmp_path, monkeypatch):
    from utils import disk_cache

    monkeypatch.delenv("RETIREMENT_SIM_CACHE_DIR", raising=False)
    default_dir = disk_cache.cache_dir()
    assert not os.path.abspath(default_dir).startswith(os.path.abspath(ROOT) + os.sep)

    monkeypatch.setenv("RETIREMENT_SIM_CACHE_DIR", str(tmp_path / "cache"))
    value = {"a": (1, 2.5), 45: [float("inf"), None], "nested": {"x": np.float64(3.5)}}
    disk_cache.store("k1", value)
    files = os.listdir(tmp_path / "cache")
    assert files == ["k1.json"]
    loaded = disk_cache.load("k1")
    assert loaded["a"] == (1, 2.5) and loaded[45][0] == float("inf")
    assert loaded["nested"]["x"] == 3.5
    # A pickle payload is never executed: it is just unreadable JSON.
    (tmp_path / "cache" / "evil.json").write_bytes(b"\x80\x04\x95\x03\x00\x00\x00.")
    assert disk_cache.load("evil") is None
    src = open(os.path.join(ROOT, "ui/utils/disk_cache.py"), encoding="utf-8").read()
    assert "import pickle" not in src and "pickle.load" not in src


# (8) the suite never reads the owner's real profile/spending data
def test_suite_isolated_from_owner_profile():
    assert os.environ["RETIREMENT_SIM_PROFILE"].startswith("/nonexistent/")
    assert os.environ["SPENDING_DATA_DIR"].startswith("/nonexistent/")
    from utils.profile_io import personal_profile_path
    assert not os.path.exists(personal_profile_path())
