"""Split the test files into CI shards (one fresh pytest process per shard).

Usage: python tools/ci_test_shard.py <shard-index> <shard-count>

Prints the shard's test files, one per line. Files are assigned greedily by
size (largest first, each to the currently lightest shard), which is
deterministic for a given checkout and keeps the shards roughly balanced
without needing per-file duration data. Sharding by file -- rather than
pytest-xdist -- gives each shard a fresh process, so process-global state
(config module, caches, Streamlit Runtime) cannot leak between shards.
"""
import glob
import os
import sys


def shard_files(files, index, count):
    """The files belonging to shard ``index`` of ``count`` (sizes in bytes)."""
    shards = [[] for _ in range(count)]
    loads = [0] * count
    for path in sorted(files, key=lambda p: (-os.path.getsize(p), p)):
        lightest = min(range(count), key=lambda i: (loads[i], i))
        shards[lightest].append(path)
        loads[lightest] += os.path.getsize(path)
    return sorted(shards[index])


def main(argv):
    index, count = int(argv[1]), int(argv[2])
    if not 0 <= index < count:
        raise SystemExit(f"shard index {index} out of range for {count} shards")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = glob.glob(os.path.join(root, "tests", "test_*.py"))
    for path in shard_files(files, index, count):
        print(os.path.relpath(path, root))


if __name__ == "__main__":
    main(sys.argv)
