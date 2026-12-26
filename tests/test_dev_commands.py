"""tools/dev.py groups must match real files and never be empty."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("dev", os.path.join(ROOT, "tools/dev.py"))
dev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dev)


def test_groups_nonempty_and_exist():
    for name in dev.GROUPS:
        files = dev.group_files(name)
        assert files, name
        for f in files:
            assert os.path.exists(os.path.join(ROOT, f)), f


def test_smoke_files_exist():
    for f in dev.SMOKE:
        assert os.path.exists(os.path.join(ROOT, f)), f


def test_unknown_command_fails():
    assert dev.main(["nope"]) == 2
