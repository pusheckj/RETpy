"""Disk-backed persistence for the Monte Carlo result caches.

``sim_runner`` already memoises results in-process, which makes a browser
refresh cheap — but the process holds that memory, so restarting the app (or
editing any UI file, which makes Streamlit reload) throws it all away and the
user waits out a full cold recompute again.

This adds a second, on-disk tier underneath the in-memory one:

    memory hit -> instant
    disk hit   -> deserialise (milliseconds)
    miss       -> compute, then write both tiers

Two correctness properties matter more than speed here:

1. **Keys must be stable across processes.** Python's builtin ``hash()`` is
   randomised per-process for str/bytes (PYTHONHASHSEED), so the in-session
   fingerprints used for staleness detection are useless as filenames. Keys
   here are sha256 over a canonical repr instead.

2. **Cached numbers must never outlive the model that produced them.** Every
   key is salted with a fingerprint of the engine source (``retirement_sim``
   ``*.py``), so editing config.py or account_simulation.py silently
   invalidates every stored entry rather than serving numbers from the old
   model. This project changes the engine often; without that salt a stale
   cache would quietly present pre-fix results as current.

Failure is always non-fatal: a corrupt, unreadable, or unwritable cache
degrades to "recompute", never to an exception.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import logging
import math
import os
import sys
import tempfile
from typing import Any, Callable, Optional

logger = logging.getLogger("retirement_ui.disk_cache")

# Bump to invalidate every entry after changing the stored payload SHAPE
# (as opposed to the engine maths, which the source fingerprint already covers).
_FORMAT_VERSION = "v4"   # v2: primary_result gained p25/p75_final, n_simulations, sample_successes; spending over all runs
                         # v3: withdrawals/income/taxes by year are per-age medians across runs (+ withdrawals_basis)
                         # v4: JSON payloads (no pickle) in the per-user cache dir, not the project tree

_CACHE_ENV = "RETIREMENT_SIM_CACHE_DIR"
_MAX_FILES = 400          # generous; entries are small and pruned oldest-first

_engine_fp_cache: Optional[str] = None


def _project_root() -> str:
    # ui/utils/disk_cache.py -> <project root>
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def cache_dir() -> str:
    """Per-user cache directory, OUTSIDE the project tree.

    The cache holds derived numbers from the user's own inputs; keeping it in
    the checkout meant it could be committed, zipped up with the app, or read
    by anything with repo access -- and loading it meant unpickling a file
    from a shared folder. ``RETIREMENT_SIM_CACHE_DIR`` overrides the location
    (tests, containers); otherwise the platform cache dir is used.
    """
    override = os.environ.get(_CACHE_ENV, "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(base, "retirement-sim", "Cache", "sim_cache")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/retirement-sim/sim_cache")
    base = os.environ.get("XDG_CACHE_HOME", "").strip() or os.path.expanduser("~/.cache")
    return os.path.join(base, "retirement-sim", "sim_cache")


# --- JSON payload codec -----------------------------------------------------
# Results are plain data (dicts/lists/numbers/strings) plus tuples, int-keyed
# dicts and numpy scalars. Those three get explicit tags so a round trip is
# faithful; anything else raises and store() degrades to "recompute" instead
# of falling back to pickle. Loading never executes code.

def _encode(value: Any) -> Any:
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value):
            return {"__float__": "nan"}
        if math.isinf(value):
            return {"__float__": "inf" if value > 0 else "-inf"}
        return value
    if isinstance(value, tuple):
        return {"__tuple__": [_encode(v) for v in value]}
    if isinstance(value, (set, frozenset)):
        return {"__set__": [_encode(v) for v in sorted(value, key=repr)]}
    if isinstance(value, list):
        return [_encode(v) for v in value]
    if isinstance(value, dict):
        if all(isinstance(k, str) and not k.startswith("__") for k in value):
            return {k: _encode(v) for k, v in value.items()}
        return {"__dict__": [[_encode(k), _encode(v)] for k, v in value.items()]}
    # numpy scalars/arrays without importing numpy here.
    item = getattr(value, "item", None)
    if callable(item) and type(value).__module__.startswith("numpy"):
        return _encode(item())
    tolist = getattr(value, "tolist", None)
    if callable(tolist) and type(value).__module__.startswith("numpy"):
        return {"__array__": _encode(tolist())}
    raise TypeError(f"disk_cache cannot store {type(value).__name__} as JSON")


def _decode(value: Any) -> Any:
    if isinstance(value, list):
        return [_decode(v) for v in value]
    if isinstance(value, dict):
        if set(value) == {"__tuple__"}:
            return tuple(_decode(v) for v in value["__tuple__"])
        if set(value) == {"__set__"}:
            return {_decode(v) for v in value["__set__"]}
        if set(value) == {"__dict__"}:
            return {_decode(k): _decode(v) for k, v in value["__dict__"]}
        if set(value) == {"__array__"}:
            return _decode(value["__array__"])
        if set(value) == {"__float__"}:
            return float(value["__float__"])
        return {k: _decode(v) for k, v in value.items()}
    return value


def engine_fingerprint() -> str:
    """sha256 over the engine's and ui/utils' source so any model edit invalidates the cache.

    Computed once per process (the source cannot change under a running
    interpreter without a reload, which creates a new process anyway).
    """
    global _engine_fp_cache
    if _engine_fp_cache is not None:
        return _engine_fp_cache
    h = hashlib.sha256()
    # The engine reads the current year from the clock (config.CURRENT_YEAR),
    # so a new year must not serve last year's results.
    h.update(str(datetime.date.today().year).encode("utf-8"))
    # The engine AND the UI helpers that build its inputs and shape its results
    # (sim_runner, config_builder, ...): an edit to either must not serve old
    # results. Hashing all of ui/utils over-invalidates a little, which is safe.
    root = _project_root()
    try:
        for folder in ("retirement_sim", os.path.join("ui", "utils")):
            src = os.path.join(root, folder)
            for name in sorted(os.listdir(src)):
                if not name.endswith(".py"):
                    continue
                h.update(folder.encode("utf-8") + b"/" + name.encode("utf-8"))
                with open(os.path.join(src, name), "rb") as fh:
                    h.update(fh.read())
        # The engine's data tables (healthcare prices by area): re-vintaged data must not
        # serve results made from the old tables.
        for dirpath, _dirs, files in sorted(os.walk(os.path.join(root, "retirement_sim", "data"))):
            for name in sorted(files):
                if name.endswith(".json"):
                    h.update(name.encode("utf-8"))
                    with open(os.path.join(dirpath, name), "rb") as fh:
                        h.update(fh.read())
    except Exception:
        # Can't read the engine -> use a random-ish salt so we simply don't
        # serve stale results (degrades to always-miss rather than wrong-hit).
        h.update(os.urandom(16))
    _engine_fp_cache = h.hexdigest()[:16]
    return _engine_fp_cache


def stable_key(*parts: Any) -> str:
    """Process-stable key over arbitrary (already-frozen) values."""
    h = hashlib.sha256()
    h.update(_FORMAT_VERSION.encode("utf-8"))
    h.update(engine_fingerprint().encode("utf-8"))
    for p in parts:
        h.update(repr(p).encode("utf-8", errors="replace"))
        h.update(b"\x1f")
    return h.hexdigest()[:40]


def _path_for(key: str) -> str:
    return os.path.join(cache_dir(), f"{key}.json")


def load(key: str) -> Any:
    """Return the cached value, or None on any miss/corruption."""
    try:
        with open(_path_for(key), encoding="utf-8") as fh:
            return _decode(json.load(fh))
    except FileNotFoundError:
        return None
    except Exception as exc:
        logger.warning("disk_cache: discarding unreadable entry %s (%s)", key, exc)
        try:
            os.remove(_path_for(key))
        except Exception:
            pass
        return None


def store(key: str, value: Any) -> None:
    """Persist a value. Never raises."""
    try:
        d = cache_dir()
        os.makedirs(d, exist_ok=True)
        # Write to a temp file in the same dir then rename, so a crash or a
        # second process can never observe a half-written entry.
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(_encode(value), fh, separators=(",", ":"))
            os.replace(tmp, _path_for(key))
        except Exception:
            try:
                os.remove(tmp)
            except Exception:
                pass
            raise
        _prune(d)
    except Exception as exc:
        logger.warning("disk_cache: could not persist %s (%s)", key, exc)


def _prune(d: str) -> None:
    """Keep the directory bounded, dropping least-recently-modified first."""
    try:
        names = [f for f in os.listdir(d) if f.endswith((".json", ".pkl"))]
        if len(names) <= _MAX_FILES:
            return                      # common case: no stat per file per store
        entries = [(os.path.getmtime(os.path.join(d, f)), f) for f in names]
        for _mtime, name in sorted(entries)[: len(entries) - _MAX_FILES]:
            try:
                os.remove(os.path.join(d, name))
            except Exception:
                pass
    except Exception:
        pass


def get_or_compute(key: str, compute: Callable[[], Any]) -> Any:
    """Disk-tier wrapper: return the stored value or compute+store it."""
    hit = load(key)
    if hit is not None:
        return hit
    value = compute()
    if value is not None:
        store(key, value)
    return value


def clear() -> None:
    """Delete every persisted entry."""
    d = cache_dir()
    try:
        for f in os.listdir(d):
            if f.endswith((".json", ".pkl", ".tmp")):
                try:
                    os.remove(os.path.join(d, f))
                except Exception:
                    pass
    except FileNotFoundError:
        pass
    except Exception as exc:
        logger.warning("disk_cache: clear failed (%s)", exc)


def stats() -> dict:
    d = cache_dir()
    try:
        files = [f for f in os.listdir(d) if f.endswith((".json", ".pkl"))]
        size = sum(os.path.getsize(os.path.join(d, f)) for f in files)
        return {"dir": d, "entries": len(files), "bytes": size,
                "engine": engine_fingerprint()}
    except FileNotFoundError:
        return {"dir": d, "entries": 0, "bytes": 0, "engine": engine_fingerprint()}
