"""Affected-tests selector: PR CI runs mapped tests, main runs everything.

Pins the fail-safe contract: docs-only selects nothing, core/shared and
unrecognised changes select the full suite, and ordinary source changes
select a strict subset that includes the obviously-related tests.
"""
import importlib.util
import json
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _selector_module():
    path = os.path.join(_ROOT, "tools", "ci_affected_tests.py")
    spec = importlib.util.spec_from_file_location("ci_affected_tests", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _select(*paths):
    return _selector_module().Selector().select(list(paths))


def test_docs_only_selects_nothing():
    mode, files, _ = _select("README.md", "CHANGELOG.md", "AGENTS.md",
                             ".github/ISSUE_TEMPLATE/bug.yml")
    assert mode == "none" and files == []


def test_methodology_docs_select_their_pin_test():
    mode, files, _ = _select("docs/METHODOLOGY.md")
    assert mode == "selected"
    assert files == ["tests/test_docs_methodology_tax.py"]


def test_ui_readme_selects_its_pin_test_not_full_suite():
    # ui/README_UI.md is a setup guide pinned by test_infra_round2; it
    # used to fall through as unrecognised and run everything (PR #39).
    mode, files, _ = _select("ui/README_UI.md",
                             "docs/state_tax_research_prompt.md")
    assert mode == "selected"
    assert files == ["tests/test_infra_round2.py"]


def test_core_and_shared_changes_run_full_suite():
    for path in ("retirement_sim/config.py",
                 "retirement_sim/account_simulation.py",
                 "ui/app.py", "tests/conftest.py",
                 "ui/requirements.txt", ".github/workflows/ci.yml",
                 "ui/utils/persist.py", "ui/education/__init__.py"):
        mode, files, _ = _select(path)
        assert mode == "full", path
        assert len(files) > 100


def test_unknown_and_empty_changes_fail_safe_to_full():
    assert _select("mystery.xyz")[0] == "full"
    assert _select("tests/test_deleted_long_ago.py")[0] == "full"
    assert _select()[0] == "full"
    # A source file no test maps to must not silently skip CI.
    # (Use a collision-free name; "audit"/"helper" match existing test stems.)
    assert _select("tools/zzqxv_nonexistent_target.py")[0] == "full"


def test_changed_test_file_selects_itself():
    mode, files, _ = _select("tests/test_pension.py")
    assert mode == "selected" and files == ["tests/test_pension.py"]


def test_education_change_selects_education_tests_only():
    mode, files, _ = _select("ui/education/content_mvp.py")
    assert mode == "selected"
    assert "tests/test_education_content.py" in files
    assert all("education" in f for f in files)
    # Education suite grows with flagship tools; still a small subset.
    assert len(files) < 30


def test_component_and_style_changes_select_ui_subset():
    mode, files, _ = _select("ui/components/welcome.py")
    assert mode == "selected"
    assert "tests/test_welcome_routing.py" in files
    assert len(files) < 20

    mode, files, _ = _select("ui/styles/theme.css")
    assert mode == "selected"
    assert "tests/test_responsive_layout.py" in files
    assert "tests/test_accessibility.py" in files
    assert len(files) < 40


def test_engine_leaf_change_is_a_strict_subset():
    mode, files, _ = _select("retirement_sim/healthcare_data.py")
    assert mode == "selected"
    assert "tests/test_healthcare_data.py" in files
    assert 0 < len(files) < 60  # not the whole suite via hub imports


def test_healthcare_data_files_select_healthcare_tests():
    mode, files, _ = _select(
        "retirement_sim/data/healthcare/2027/fpl_2026.json")
    assert mode == "selected"
    assert "tests/test_healthcare_data.py" in files
    assert len(files) < 20


def test_mixed_docs_and_source_selects_source_tests():
    mode, files, _ = _select("README.md", "ui/components/welcome.py")
    assert mode == "selected"
    assert "tests/test_welcome_routing.py" in files


def test_cli_full_shards_partition_and_slow_tier(capsys):
    module = _selector_module()
    shards = []
    for i in range(6):
        assert module.main(["--full", "--shard", str(i), "6"]) == 0
        shards.append(capsys.readouterr().out.splitlines())
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == module.Selector().test_files

    assert module.main(["--full", "--tier", "slow"]) == 0
    slow = capsys.readouterr().out.splitlines()
    assert 0 < len(slow) < len(flat) // 4

    assert module.main(["README.md"]) == 0
    assert capsys.readouterr().out == ""


def test_cli_plan_shapes_the_workflow(capsys):
    module = _selector_module()

    # Docs-only: zero shards, no slow tier -- workflow skips test jobs.
    assert module.main(["--plan", "README.md"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["mode"] == "none" and plan["shard_count"] == 0
    assert plan["shards"] == [] and plan["slow"] is False

    # Small change: one shard, not six near-empty jobs.
    assert module.main(["--plan", "ui/components/welcome.py"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["mode"] == "selected" and plan["shard_count"] == 1

    # Full regression: the usual six shards plus the slow tier.
    assert module.main(["--plan", "--full"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["mode"] == "full" and plan["shard_count"] == 6
    assert plan["shards"] == [0, 1, 2, 3, 4, 5] and plan["slow"] is True
