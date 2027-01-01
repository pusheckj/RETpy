"""Cached Monte Carlo runner for the UI.

Wraps ``retirement_sim.account_simulation.run_monte_carlo_detailed`` to:
1. Apply user overrides onto the shared config module.
2. Run Monte Carlo at a TARGET retirement age and scan a range of ages.
3. Return a structured dict consumable by the UI components.
4. Cache results (keyed on hashable overrides) via ``functools.lru_cache``.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import logging
import os
import sys
import threading
import time
import concurrent.futures as _cf
from concurrent.futures.process import BrokenProcessPool
import multiprocessing as _mp
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, TypedDict

import numpy as np

# app.py is responsible for putting the project root on sys.path before importing us.
from retirement_sim import account_simulation as sim
from retirement_sim import config as cfg
from retirement_sim import mc_parallel as _mcp
from retirement_sim import mc_jobs

from utils import health_cliff
from utils.config_builder import build_config_overrides
from utils.config_builder import _UI_ONLY_KEYS as _BUILDER_UI_ONLY_KEYS

logger = logging.getLogger(__name__)

# The engine reads one shared ``retirement_sim.config`` module, and a run works by
# writing the user's inputs onto it (_apply_overrides) and putting the originals
# back afterwards (_restore_overrides). Streamlit serves every visitor from one
# process, so two overlapping runs would compute one person's plan with the
# other's inputs. CONFIG_LOCK is held from each apply to its matching restore
# (re-entrant, so nested runs in one thread are fine); app.py also holds it for
# every script and fragment rerun, because the UI reads cfg defaults too.
CONFIG_LOCK = threading.RLock()


# =============================================================================
# Override-wiring guard (root cause of the inert-control class)
#
# ``_apply_overrides`` only writes a key onto ``cfg`` when ``hasattr(cfg, key)``
# is true. Any override key that is neither declared on ``cfg`` nor a
# legitimately UI-only key is therefore SILENTLY DROPPED — the control looks
# wired in the UI but never reaches the Monte Carlo engine. That silent no-op
# is the shared mechanism behind the inert-control findings (filing status,
# retirement-spending mode, rent, spending-lifecycle preset, ...).
#
# ``UI_ONLY_KEYS`` enumerates the keys that are *intentionally* consumed before
# ``cfg`` (translated / dropped inside ``build_config_overrides``) and so must
# NOT be flagged. ``audit_override_keys`` returns every remaining key that a
# fresh ``cfg`` does not declare, so callers/tests can fail fast on new inert
# controls instead of silently no-op'ing.
# =============================================================================

# Keys that live only in UI state (translated or consumed before they would
# reach ``cfg``) and so are legitimately absent from the config module. Seeded
# from ``config_builder._UI_ONLY_KEYS`` (the single source of truth for the
# translation layer) and extended with any additional pure-UI-state keys.
UI_ONLY_KEYS: frozenset = frozenset(_BUILDER_UI_ONLY_KEYS) | frozenset({
    # (none beyond the builder set today — kept explicit for future additions,
    #  e.g. theme / active-profile selectors that never map onto cfg.)
})


def audit_override_keys(built_overrides: dict) -> List[str]:
    """Return override keys that would be silently dropped by ``_apply_overrides``.

    A key is "dropped" when it is neither a legitimately UI-only key nor a real
    attribute on a fresh ``cfg``. Such keys are genuine inert controls: the UI
    sets them but the engine never reads them.

    ``built_overrides`` should be the output of ``build_config_overrides`` (i.e.
    after the UI->config translation layer has run). An old profile's legacy
    keys are not "dropped": ``_write_overrides`` translates them first.
    """
    return sorted(
        key
        for key in cfg.migrate_legacy_overrides(built_overrides)
        if key not in UI_ONLY_KEYS and not hasattr(cfg, key)
    )


# =============================================================================
# Chart row TypedDicts
#
# These document the per-year dict shapes returned by the "best-effort
# per-year annotations" helpers below (``_approximate_income_sources``,
# ``_compute_allocation_by_year``, ``_approximate_savings_contributions``,
# ``_approximate_taxes``). They exist purely for readability/IDE support —
# the functions still build and return plain ``dict`` instances at runtime,
# so this is a documentation/type-hint-only addition with no behavior change.
# =============================================================================

class IncomeSourceYearRow(TypedDict):
    """One row of ``income_sources_by_year`` (see ``_approximate_income_sources``)."""
    age: int
    ss: float
    traditional: float
    roth: float
    taxable: float
    hsa: float
    # finding #14 — Roth-conversion TRANSFER (traditional -> Roth), not
    # spending/income. Kept as its own field so chart code can render it as a
    # clearly-labeled band/line distinct from the withdrawal/income series
    # above (none of which include it) rather than have it silently vanish.
    roth_conversion: float


class AllocationYearRow(TypedDict):
    """One row of ``allocation_by_year`` (see ``_compute_allocation_by_year``)."""
    age: int
    stock_pct: float
    bond_pct: float


class SavingsContributionYearRow(TypedDict):
    """One row of ``savings_contributions_by_year`` (see ``_approximate_savings_contributions``)."""
    age: int
    your_401k: float
    your_employer_match: float
    your_hsa: float
    your_roth: float
    your_aftertax_roth: float
    your_brokerage: float
    partner_401k: float
    partner_employer_match: float
    partner_roth: float
    partner_brokerage: float
    # Household income that year, for the savings-rate chart. gross_income is
    # pre-tax total comp (you) + partner salary; after_tax_income is take-home.
    # Both drop when a partner has retired early (their income is zeroed).
    gross_income: float
    after_tax_income: float


class TaxYearRow(TypedDict):
    """One row of ``taxes_by_year`` (see ``_approximate_taxes``)."""
    age: int
    federal: float
    state: float
    ltcg: float
    niit: float
    fica: float
    gross_income: float


# =============================================================================
# Overrides management
# =============================================================================

def _apply_overrides(overrides: dict) -> dict:
    """Apply overrides onto the shared config module. Return the previous values.

    Takes CONFIG_LOCK and keeps it until the matching _restore_overrides, so
    callers must pair the two (try/finally), as every caller here does."""
    CONFIG_LOCK.acquire()
    try:
        return _write_overrides(overrides)
    except BaseException:
        CONFIG_LOCK.release()
        raise


def _write_overrides(overrides: dict) -> dict:
    """Unlocked body of _apply_overrides."""
    # Old saved profiles (and anything built from them) may still carry the
    # two-child keys or the retired wedding flag: translate them here, the one
    # place overrides reach cfg, so they keep giving the same results.
    overrides = cfg.migrate_legacy_overrides(overrides)
    # Root-cause guard: warn (do not crash) about any override that will be
    # silently dropped because it is neither UI-only nor a real cfg attribute.
    dropped = audit_override_keys(overrides)
    if dropped:
        logger.warning(
            "sim_runner: %d override key(s) silently dropped (not on cfg, not UI-only) "
            "and will NOT reach the Monte Carlo engine: %s",
            len(dropped),
            ", ".join(dropped),
        )

    original: dict = {}
    try:
        for key, value in overrides.items():
            if hasattr(cfg, key):
                original[key] = getattr(cfg, key)
                setattr(cfg, key, value)

        # Then, recompute derived values so downstream sim sees consistent state
        _recompute_derived(original)
    except BaseException:
        # A bad override (e.g. a text age) must not leave the shared cfg half
        # written: the caller never gets ``original`` back, so nothing else
        # would restore it, and every later run would start from the corruption.
        # ``original`` already holds every derived value _recompute_derived reached.
        _put_back(original)
        raise
    return original


def _recompute_derived(original: dict) -> None:
    """Recompute every derived constant on cfg. Snapshot originals into `original` so we can restore.

    COUPLING WARNING: the formulas below are a hand-maintained MIRROR of the
    derived-value calculations in ``config.py`` (each block cites the
    ``config.py`` line it mirrors, e.g. "config.py:608"). They must be kept
    in sync manually — this module does not import or call config.py's
    derivation logic, it duplicates it so overrides can be recomputed without
    re-importing/reloading the whole config module. Whenever a derivation
    formula in ``config.py`` changes (new inputs, changed multipliers, a
    renamed source attribute, etc.), the corresponding block here MUST be
    updated to match, or UI-driven overrides will silently compute stale/
    incorrect derived values while a fresh run of config.py would be correct.
    """
    derived_keys = [
        "MORTGAGE_ANNUAL", "UTILITIES_ANNUAL", "YOUR_OTHER_ANNUAL",
        "PARTNER_ANNUAL_SPENDING", "CURRENT_ANNUAL_EXPENSES",
        "HOME_EQUITY", "BASE_RETIREMENT_EXPENSES_NO_MORTGAGE",
        "RETIREMENT_ANNUAL_EXPENSES", "YOUR_HSA_TOTAL",
        "TOTAL_RETIREMENT_ACCOUNTS", "TOTAL_TAXABLE", "TOTAL_CASH",
        "TOTAL_INVESTMENTS", "TOTAL_NET_WORTH",
        # Bond partners derived from their stock-allocation knobs (finding #1).
        "BOND_ALLOCATION",
        "GLIDE_PATH_START_BOND_PCT", "GLIDE_PATH_END_BOND_PCT",
        # Return-scenario parameters copied from the active scenario (finding #2).
        "EXPECTED_STOCK_RETURN", "EXPECTED_BOND_RETURN",
        "STOCK_VOLATILITY", "BOND_VOLATILITY", "STOCK_BOND_CORRELATION",
        # Annual health premiums derived from the monthly overrides (finding #12).
        "ACA_BASE_ANNUAL_PREMIUM", "MEDICARE_ANNUAL_PREMIUM",
        # Lifecycle preset: the explicit-dict override is cleared, the empty-nest
        # age follows the children inputs (finding #11).
        "SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE", "SPEND_EMPTY_NEST_AGE",
        # Birth years (and the primary's RMD start age) follow from age.
        "YOUR_BIRTH_YEAR", "PARTNER_BIRTH_YEAR", "RMD_START_AGE",
    ]
    for k in derived_keys:
        if k not in original and hasattr(cfg, k):
            original[k] = getattr(cfg, k)

    # Now recompute
    if hasattr(cfg, "MORTGAGE_MONTHLY"):
        cfg.MORTGAGE_ANNUAL = cfg.MORTGAGE_MONTHLY * 12
    if hasattr(cfg, "UTILITIES_MONTHLY"):
        cfg.UTILITIES_ANNUAL = cfg.UTILITIES_MONTHLY * 12
    if hasattr(cfg, "YOUR_OTHER_MONTHLY"):
        cfg.YOUR_OTHER_ANNUAL = cfg.YOUR_OTHER_MONTHLY * 12
    if hasattr(cfg, "PARTNER_MONTHLY_SPENDING"):
        cfg.PARTNER_ANNUAL_SPENDING = cfg.PARTNER_MONTHLY_SPENDING * 12
    if hasattr(cfg, "HOME_VALUE") and hasattr(cfg, "MORTGAGE_BALANCE"):
        cfg.HOME_EQUITY = cfg.HOME_VALUE - cfg.MORTGAGE_BALANCE
    # Non-housing living-expense base: prefer the granular SPEND_* categories when
    # any are present (so editing them in the Expenses section flows into the sim),
    # otherwise fall back to the legacy YOUR_OTHER / UTILITIES bundle. Mirrors
    # config.granular_nonhousing_annual() so UI overrides and a fresh config agree.
    granular_base = None
    granular_fn = getattr(cfg, "granular_nonhousing_annual", None)
    if callable(granular_fn):
        granular_base = granular_fn()
    if granular_base is not None:
        cfg.BASE_RETIREMENT_EXPENSES_NO_MORTGAGE = granular_base
    else:
        # CONSERVATION (#18d): the household EXPENSE totals must use
        # PARTNER_OTHER_MONTHLY (the knob granular_nonhousing_annual() /
        # CURRENT_ANNUAL_EXPENSES / BASE_RETIREMENT_EXPENSES_NO_MORTGAGE actually
        # consume), NOT PARTNER_MONTHLY_SPENDING (which is the partner-savings-math
        # knob). The two default to the same value today, but overriding only
        # PARTNER_OTHER_MONTHLY (the expense knob) previously left this legacy
        # fallback silently using the stale PARTNER_MONTHLY_SPENDING.
        if hasattr(cfg, "YOUR_OTHER_ANNUAL") and hasattr(cfg, "UTILITIES_ANNUAL") and hasattr(cfg, "PARTNER_OTHER_MONTHLY"):
            cfg.BASE_RETIREMENT_EXPENSES_NO_MORTGAGE = cfg.YOUR_OTHER_ANNUAL + cfg.UTILITIES_ANNUAL + (cfg.PARTNER_OTHER_MONTHLY * 12)
    # config.current_annual_expenses(): the living base just set + TODAY'S housing
    # (cfg.housing_annual: mortgage, or rent for a renter), the engine's own term.
    if hasattr(cfg, "BASE_RETIREMENT_EXPENSES_NO_MORTGAGE") and callable(getattr(cfg, "housing_annual", None)):
        cfg.CURRENT_ANNUAL_EXPENSES = (cfg.BASE_RETIREMENT_EXPENSES_NO_MORTGAGE
                                       + cfg.housing_annual(cfg.YOUR_AGE))
    # config.py:608 — RETIREMENT_ANNUAL_EXPENSES = BASE_RETIREMENT_EXPENSES_NO_MORTGAGE.
    # Route through cfg.retirement_living_base() so the RETIREMENT_SPENDING_MODE
    # (% of today / absolute / same) is reflected in this display constant too
    # (finding #7). The engine derives its own base via calculate_annual_expenses
    # (retirement=True); this keeps the snapshot value consistent with it.
    if hasattr(cfg, "BASE_RETIREMENT_EXPENSES_NO_MORTGAGE"):
        living_base_fn = getattr(cfg, "retirement_living_base", None)
        if callable(living_base_fn):
            cfg.RETIREMENT_ANNUAL_EXPENSES = living_base_fn()
        else:
            cfg.RETIREMENT_ANNUAL_EXPENSES = cfg.BASE_RETIREMENT_EXPENSES_NO_MORTGAGE
    # config.py:165 — YOUR_HSA_TOTAL = YOUR_HSA_CONTRIBUTION + YOUR_HSA_MATCH
    if hasattr(cfg, "YOUR_HSA_CONTRIBUTION") and hasattr(cfg, "YOUR_HSA_MATCH"):
        cfg.YOUR_HSA_TOTAL = cfg.YOUR_HSA_CONTRIBUTION + cfg.YOUR_HSA_MATCH
    # (Children, their costs and their 529s are read live from cfg.CHILDREN, so
    # nothing about them needs recomputing here.)

    # finding #1 (PHANTOM LEVERAGE) — the UI exposes only the STOCK side of each
    # allocation pair; the engine reads STOCK_ALLOCATION *and* BOND_ALLOCATION
    # (account_simulation.py:1853-1857) and the glide-path stock/bond pairs
    # (config.py:1517-1518). If a stock knob is overridden but its bond partner
    # is left at the config default, stock+bond no longer sums to 1.0 and the
    # engine silently invests >100% (e.g. STOCK_ALLOCATION=1.0 + default
    # BOND_ALLOCATION=0.20 = 120% invested). Derive each bond partner as
    # 1 - stock (clamped to [0,1]) so the sleeves always sum to 1.0.
    _clamp01 = lambda x: max(0.0, min(1.0, x))
    if hasattr(cfg, "STOCK_ALLOCATION"):
        cfg.BOND_ALLOCATION = _clamp01(1.0 - cfg.STOCK_ALLOCATION)
    if hasattr(cfg, "GLIDE_PATH_START_STOCK_PCT"):
        cfg.GLIDE_PATH_START_BOND_PCT = _clamp01(1.0 - cfg.GLIDE_PATH_START_STOCK_PCT)
    if hasattr(cfg, "GLIDE_PATH_END_STOCK_PCT"):
        cfg.GLIDE_PATH_END_BOND_PCT = _clamp01(1.0 - cfg.GLIDE_PATH_END_STOCK_PCT)

    # finding #2 (RETURN SCENARIO) — the Conservative/Historical/Pessimistic
    # dropdown sets ACTIVE_RETURN_SCENARIO, but the engine reads the static
    # EXPECTED_STOCK_RETURN / EXPECTED_BOND_RETURN / STOCK_VOLATILITY /
    # BOND_VOLATILITY globals (account_simulation.py:149-179), not
    # get_return_parameters(). Copy the active scenario's parameters into those
    # globals so flipping the dropdown actually moves the Monte Carlo. Uses
    # cfg.get_return_parameters (config.py:796) — the single source of truth for
    # the scenario dict keys (stock_return/bond_return/stock_volatility/
    # bond_volatility) — so this stays in sync if a scenario is retuned.
    get_params = getattr(cfg, "get_return_parameters", None)
    if hasattr(cfg, "ACTIVE_RETURN_SCENARIO") and callable(get_params):
        params = get_params(cfg.ACTIVE_RETURN_SCENARIO)
        cfg.EXPECTED_STOCK_RETURN = params["stock_return"]
        cfg.EXPECTED_BOND_RETURN = params["bond_return"]
        cfg.STOCK_VOLATILITY = params["stock_volatility"]
        cfg.BOND_VOLATILITY = params["bond_volatility"]
        if "stock_bond_correlation" in params:   # only the forward-looking set has its own
            cfg.STOCK_BOND_CORRELATION = params["stock_bond_correlation"]

    # config.py — YOUR_BIRTH_YEAR / PARTNER_BIRTH_YEAR = CURRENT_YEAR - age, and
    # RMD_START_AGE = get_rmd_start_age(YOUR_BIRTH_YEAR).
    cfg.YOUR_BIRTH_YEAR = int(cfg.CURRENT_YEAR) - int(cfg.YOUR_AGE)
    cfg.PARTNER_BIRTH_YEAR = int(cfg.CURRENT_YEAR) - int(cfg.PARTNER_AGE)
    cfg.RMD_START_AGE = cfg.get_rmd_start_age(cfg.YOUR_BIRTH_YEAR)

    # finding #12 (HEALTH PREMIUMS) — calculate_aca_premium / the Medicare cost
    # path read the *_ANNUAL_PREMIUM derived constants (config.py:1445/1462),
    # not the *_MONTHLY_PREMIUM overrides. Mirror config.py:1307/1332.
    if hasattr(cfg, "ACA_BASE_MONTHLY_PREMIUM"):
        cfg.ACA_BASE_ANNUAL_PREMIUM = cfg.ACA_BASE_MONTHLY_PREMIUM * 12
    if hasattr(cfg, "MEDICARE_MONTHLY_PREMIUM"):
        cfg.MEDICARE_ANNUAL_PREMIUM = cfg.MEDICARE_MONTHLY_PREMIUM * 12

    # finding #11 (SPENDING LIFECYCLE PRESET) — the UI writes only the preset
    # NAME (SPEND_LIFECYCLE_PRESET) and the engine computes the multipliers per
    # year from it (cfg.lifecycle_multiplier), because the retirement-relative
    # ages depend on the retirement age being simulated, which a dict built here
    # can't know. Clear the explicit-dict override so a stale one saved in an old
    # profile can't win, and re-derive config.py's SPEND_EMPTY_NEST_AGE (the age
    # the last child has left) from the children inputs.
    if hasattr(cfg, "SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE"):
        cfg.SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE = {}
    if callable(getattr(cfg, "empty_nest_age", None)):
        cfg.SPEND_EMPTY_NEST_AGE = cfg.empty_nest_age(
            end_age=cfg.plan_end_age() if callable(getattr(cfg, "plan_end_age", None)) else None)

    # Totals
    acct_retirement_keys = ["YOUR_401K", "YOUR_ROTH_IRA", "YOUR_TRADITIONAL_IRA", "YOUR_HSA", "PARTNER_401K", "PARTNER_ROTH_IRA"]
    if all(hasattr(cfg, k) for k in acct_retirement_keys):
        cfg.TOTAL_RETIREMENT_ACCOUNTS = sum(getattr(cfg, k) for k in acct_retirement_keys)
    if hasattr(cfg, "YOUR_BROKERAGE") and hasattr(cfg, "PARTNER_BROKERAGE"):
        cfg.TOTAL_TAXABLE = cfg.YOUR_BROKERAGE + cfg.PARTNER_BROKERAGE
    if hasattr(cfg, "YOUR_CASH") and hasattr(cfg, "PARTNER_CASH"):
        cfg.TOTAL_CASH = cfg.YOUR_CASH + cfg.PARTNER_CASH
    if hasattr(cfg, "TOTAL_RETIREMENT_ACCOUNTS") and hasattr(cfg, "TOTAL_TAXABLE") and hasattr(cfg, "TOTAL_CASH"):
        cfg.TOTAL_INVESTMENTS = cfg.TOTAL_RETIREMENT_ACCOUNTS + cfg.TOTAL_TAXABLE + cfg.TOTAL_CASH
    if hasattr(cfg, "TOTAL_INVESTMENTS") and hasattr(cfg, "HOME_EQUITY"):
        # config.py: net of the consumer debts (DEBTS).
        from retirement_sim import debts as _debts
        cfg.TOTAL_NET_WORTH = (cfg.TOTAL_INVESTMENTS + cfg.HOME_EQUITY
                               - _debts.total_owed(getattr(cfg, "DEBTS", [])))

    # An EXPECTED_INFLATION override (the slider) must propagate into the already-built
    # INFLATION_RATES dict so general CPI stays the single source of truth. Snapshot the
    # prior nested value under a sentinel key so _restore_overrides can revert it (the
    # dict object itself is shared by reference, so a top-level snapshot won't restore it).
    if hasattr(cfg, "INFLATION_RATES") and hasattr(cfg, "EXPECTED_INFLATION"):
        if "INFLATION_RATES.general" not in original:
            original["INFLATION_RATES.general"] = cfg.INFLATION_RATES["general"]
        cfg.INFLATION_RATES["general"] = cfg.EXPECTED_INFLATION


def _put_back(original: dict) -> None:
    """Write the values saved in ``original`` back onto cfg."""
    for key, value in original.items():
        if key == "INFLATION_RATES.general":
            cfg.INFLATION_RATES["general"] = value
        else:
            setattr(cfg, key, value)


def _restore_overrides(original: dict) -> None:
    """Put back the values _apply_overrides replaced, then release CONFIG_LOCK."""
    try:
        _put_back(original)
    finally:
        CONFIG_LOCK.release()


def _freeze(value: Any) -> Any:
    """Recursively convert a value into a hashable form."""
    if isinstance(value, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, set):
        return tuple(sorted(_freeze(v) for v in value))
    return value


# Saved UI state that never reaches the engine (Freedom milestones' places, the budget
# area): leaving it out of the cache keys keeps editing it from marking the plan's results stale.
_HASH_IGNORED_KEYS = frozenset({"MS_PLACES", "BENCH_AREA", "BENCH_INCOME_GROUP"})


def _hashable(overrides: dict) -> tuple:
    """Flatten a (possibly deeply-nested) dict into a hashable tuple for cache keys."""
    return tuple(sorted((k, _freeze(v)) for k, v in overrides.items()
                        if k not in _HASH_IGNORED_KEYS))


# ---------------------------------------------------------------------------
# Disk tier (see utils/disk_cache.py). Wrapped in try/except at every call so a
# missing/broken cache degrades to plain recompute and never breaks a run.
# ---------------------------------------------------------------------------

def _disk():
    # RETIREMENT_SIM_DISK_CACHE=0 turns the disk tier off (the test suite sets
    # it, so tests never read or leave behind a repo-root .sim_cache whose
    # warmth would otherwise depend on which test ran first).
    if os.environ.get("RETIREMENT_SIM_DISK_CACHE", "").strip().lower() in ("0", "false", "no", "off"):
        return None
    # Hosted for other people: write NO server-side file of anyone's numbers.
    # (Results still cache in memory, keyed on a sha256 of the inputs, for at most
    # _MEM_TTL_S each, so nothing outlives a restart and no key holds raw inputs.)
    from utils.hosting import is_hosted
    if is_hosted():
        return None
    try:
        from utils import disk_cache
    except ImportError:  # pragma: no cover - unusual sys.path layouts
        try:
            from ui.utils import disk_cache  # type: ignore
        except ImportError:
            return None
    return disk_cache


def _disk_key(kind: str, key) -> "str | None":
    d = _disk()
    if d is None:
        return None
    try:
        return d.stable_key(kind, key)
    except Exception:
        return None


def _disk_load(dk: "str | None"):
    d = _disk()
    if d is None or dk is None:
        return None
    try:
        return d.load(dk)
    except Exception:
        return None


def _disk_store(dk: "str | None", value) -> None:
    d = _disk()
    if d is None or dk is None or value is None:
        return
    try:
        d.store(dk, value)
    except Exception:
        pass


# =============================================================================
# Public API
# =============================================================================

def run_full_analysis(
    user_overrides: dict,
    n_simulations: int = 1000,
    target_retirement_age: int = 55,
    scan_age_range: tuple = (25, 76, 1),
    progress_callback=None,
) -> Dict[str, Any]:
    """Run the full simulation suite for the UI.

    Scans retirement ages to build a success-by-age curve, then runs the full
    Monte Carlo at the target age to gather trajectories and detailed annual
    breakdowns. See ``plan_full_analysis`` for the work itself.

    ``progress_callback`` (optional) is invoked as ``callback(fraction, message)``
    during a fresh compute. It is deliberately NOT part of the cache key: a cache
    hit returns instantly and simply skips the progress calls.
    """
    return execute_plan(plan_full_analysis(user_overrides, n_simulations, target_retirement_age,
                                           scan_age_range), progress_callback)


# Manual LRU cache: ``functools.lru_cache`` requires all arguments hashable
# (dicts are not), so we keep the user-facing signature ergonomic and maintain
# our own bounded LRU keyed on a pre-flattened tuple.
def _mem_key(key) -> str:
    """The in-memory cache key: a sha256 of the flattened inputs. Hosted, these
    caches are shared by every visitor, so a key must never hold anyone's raw
    inputs. (The disk tier hashes the same way.) ``repr`` tells 1 from 1.0, so a
    rerun whose value changes from int to float misses, as it does on disk."""
    return hashlib.sha256(repr(key).encode("utf-8", errors="replace")).hexdigest()


# Hosted memory entries live this long, then drop on the next cache access. Locally
# there is no limit: the disk tier already outlives the process.
_MEM_TTL_S = 30 * 60
_MEM_STAMPS: Dict[str, float] = {}      # digest -> when it was stored (hosted only)


def _mem_now() -> float:
    return time.monotonic()


def _mem_stamp(mk: str) -> None:
    from utils.hosting import is_hosted
    if is_hosted():
        _MEM_STAMPS[mk] = _mem_now()


def _mem_expire() -> None:
    """Drop every hosted memory entry older than ``_MEM_TTL_S`` from every cache.

    Stamps are shared by digest, not per cache: if two caches ever stored the same
    key tuple, storing it again in one would refresh the other's stamp too. Today
    the key shapes differ, so that cannot happen.

    No lock here. Cache access relies on CONFIG_LOCK (main() and every fragment run
    under it). A background pool must not call this or _SimCache.drop from another
    thread without taking CONFIG_LOCK first."""
    if not _MEM_STAMPS:
        return
    cutoff = _mem_now() - _MEM_TTL_S
    for mk in [m for m, t in _MEM_STAMPS.items() if t < cutoff]:
        del _MEM_STAMPS[mk]
        _CACHE.drop(mk)
        for cache in _SMALL_CACHES:
            cache.pop(mk, None)


class _SimCache:
    """Bounded LRU of full-analysis results, in front of the disk tier.
    ``functools.lru_cache`` needs hashable arguments (dicts are not), so results
    are keyed on a sha256 of a pre-flattened tuple (``_mem_key``)."""

    def __init__(self, maxsize: int = 32):
        self.maxsize = maxsize
        self._data: Dict[str, Dict[str, Any]] = {}
        self._order: List[str] = []

    def lookup(self, key) -> Optional[Dict[str, Any]]:
        _mem_expire()
        mk = _mem_key(key)
        if mk in self._data:
            self._order.remove(mk)
            self._order.append(mk)
            return self._data[mk]
        # Disk tier: survives a process restart (Streamlit reloads the whole
        # process on any UI-file edit, which used to throw away every result).
        hit = _disk_load(_disk_key("full", key))
        if hit is not None:
            self._remember(mk, hit)
        return hit

    def store(self, key, result: Dict[str, Any]) -> None:
        _disk_store(_disk_key("full", key), result)
        self._remember(_mem_key(key), result)

    def _remember(self, key: str, result) -> None:
        if key in self._data:
            self._order.remove(key)
        self._data[key] = result
        self._order.append(key)
        _mem_stamp(key)
        if len(self._order) > self.maxsize:
            self._data.pop(self._order.pop(0), None)

    def drop(self, key: str) -> None:
        # Not locked: relies on CONFIG_LOCK, like _mem_expire.
        if self._data.pop(key, None) is not None:
            self._order.remove(key)

    def clear(self):
        self._data.clear()
        self._order.clear()
        _MEM_STAMPS.clear()


_CACHE = _SimCache()

# Separate small cache for the net-worth ("FI number") sweep, keyed on frozen
# overrides + sim count + work cap.
_NW_CACHE: Dict[str, Any] = {}

# Separate small cache for the safe-withdrawal-rate sweep.
_SWR_CACHE: Dict[str, Any] = {}

# Small cache for the Freedom milestones "Confirm with simulation" check.
_PLACE_CACHE: Dict[str, Any] = {}

# Every small cache, for clear_cache(): a new one must be added here (the
# mortgage cache, defined further down, appends itself) or "Recompute
# everything" would keep serving its old results.
_SMALL_CACHES: List[Dict[str, Any]] = [_NW_CACHE, _SWR_CACHE, _PLACE_CACHE]
# Success-by-age scans of the full analysis, which do not depend on the target
# retirement age (see plan_full_analysis).
_SCAN_CACHE: Dict[str, Any] = {}
_SMALL_CACHES.append(_SCAN_CACHE)
# Primary-only results (scan deferred to a background extra): keyed like the
# full analysis, but never served as a complete result.
_PRIMARY_CACHE: Dict[str, Any] = {}
_SMALL_CACHES.append(_PRIMARY_CACHE)
_SMALL_CACHE_MAX = 24


def clear_cache(include_disk: bool = True) -> None:
    """Clear the cached simulation results (call after editing the underlying model).

    Clears the persisted tier too by default. Note the disk tier is already
    salted with a fingerprint of the engine source, so an actual model edit
    invalidates it automatically -- this is for the explicit "recompute
    everything now" case.
    """
    _CACHE.clear()
    for cache in _SMALL_CACHES:
        cache.clear()
    if include_disk:
        d = _disk()
        if d is not None:
            try:
                d.clear()
            except Exception:
                pass


def _small_cache_insert(cache: Dict[str, Any], key: tuple, value: Any) -> None:
    """Add to a small cache, evicting the oldest entries above the bound.
    Entries are stored under ``_mem_key(key)``: look them up the same way."""
    mk = _mem_key(key)
    cache[mk] = value
    _mem_stamp(mk)
    while len(cache) > _SMALL_CACHE_MAX:
        cache.pop(next(iter(cache)))


def _small_cache_lookup(cache: Dict[str, Any], kind: str, key: tuple):
    _mem_expire()
    mk = _mem_key(key)
    if mk in cache:
        return cache[mk]
    hit = _disk_load(_disk_key(kind, key))
    if hit is not None:
        _small_cache_insert(cache, key, hit)
    return hit


def _small_cache_writer(cache: Dict[str, Any], kind: str, key: tuple):
    def store(result):
        _small_cache_insert(cache, key, result)
        _disk_store(_disk_key(kind, key), result)
    return store


def plan_networth_analysis(user_overrides: dict, n_simulations: int = 1000,
                           max_work_age: int = 70) -> Plan:
    """The net-worth sweep as one "networth" call per candidate target."""
    key = (_hashable(user_overrides), int(n_simulations), int(max_work_age))
    hit = _small_cache_lookup(_NW_CACHE, "networth", key)
    if hit is not None:
        return Plan("networth", key, user_overrides, result=hit)
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        target = float(getattr(cfg, "TARGET_SUCCESS_RATE", 0.80))
        already_retired = (int(user_overrides.get("TARGET_RETIREMENT_AGE", 99) or 99)
                           <= int(getattr(cfg, "YOUR_AGE", 0)))
        current_inv = float(sim.create_initial_portfolio().get_investable_balance())
        exp = float(getattr(cfg, "CURRENT_ANNUAL_EXPENSES", 100_000) or 100_000)
        your_age = float(getattr(cfg, "YOUR_AGE", 0))
        # Sweep from "retire right now" (today's investable balance) upward. Starting
        # at current_inv -- rather than an arbitrary 0.9*current_inv floor -- means an
        # already-FI household is detected honestly (grid[0] = retire-now) instead of
        # being pinned to a fabricated floor figure below their own balance.
        lo = max(0.0, current_inv)
        # The top must reach any number the plan can actually meet: working to the
        # cap, you retire with about ``cap_inv`` (bigger targets only retire at the cap
        # with that), so nothing above it adds information. Expenses alone can
        # understate a household that saves hard (rent, RSUs), hence the balance at the cap.
        try:
            cap_inv = float(_investable_at_retirement(max(int(max_work_age), int(your_age) + 1), 20))
        except Exception:  # noqa: BLE001
            cap_inv = 0.0
        hi = max(lo * 1.5, 45.0 * exp, lo + 1_000_000.0, 1.15 * cap_inv)
        # Squared spacing: fine steps where most numbers are, a long tail for the rare big one.
        grid = [float(lo + (hi - lo) * (i / 15.0) ** 2) for i in range(16)]
        # Cap the per-point sim count so the sweep stays responsive even when the
        # main selector is set high (e.g. 25k) -- precision past ~1k/point is
        # dwarfed by the grid spacing anyway.
        scan_sims = max(300, min(int(n_simulations), 3000) // 3)
        # One seed for every target: the targets replay the same market paths.
        calls = [["networth", -1, [N, scan_sims, int(max_work_age), mc_jobs.PATH_SEED]]
                 for N in grid]
        job = {"base": mc_jobs.snapshot(), "patches": [], "calls": calls}
    finally:
        _restore_overrides(original)

    def finish(results: List[Any]) -> Dict[str, Any]:
        curve = [{
            "networth": N,
            "success": float(r["success_rate"]),
            "median_retire_age": r["median_retire_age"],
            "p10_retire_age": r["p10_retire_age"],
            "p90_retire_age": r["p90_retire_age"],
        } for N, r in zip(grid, results)]

        # FI number = smallest target meeting the plan threshold. Two guards vs.
        # naive first-crossing: (1) if retiring today already clears the target the
        # household is already FI (don't report a target above their balance); (2)
        # a crossing must be *confirmed* by the next grid point (or be the last),
        # so a single upward-noisy point on a flat curve can't understate the number.
        already_fi = bool(curve) and curve[0]["success"] >= target

        def _confirmed(j: int) -> bool:
            return curve[j]["success"] >= target and (
                j == len(curve) - 1 or curve[j + 1]["success"] >= target
            )

        fi_number = fi_age = fi_age_low = fi_age_high = None
        if already_fi:
            fi_number = current_inv
            fi_age = fi_age_low = fi_age_high = your_age
        else:
            for j in range(1, len(curve)):
                if _confirmed(j):
                    a, b = curve[j - 1], curve[j]
                    span_ = b["success"] - a["success"]
                    frac = ((target - a["success"]) / span_) if span_ > 1e-9 else 0.0
                    frac = min(1.0, max(0.0, frac))
                    fi_number = a["networth"] + frac * (b["networth"] - a["networth"])
                    aa, ba = (a["median_retire_age"] or 0), (b["median_retire_age"] or 0)
                    fi_age = aa + frac * (ba - aa)

                    # Blend the p10/p90 range with the SAME frac as the median, so the
                    # displayed "usually X-Y" range and the headline age come from one
                    # consistent interpolation (median stays inside the range).
                    def _blend(k):
                        av, bv = a.get(k), b.get(k)
                        if av is None or bv is None:
                            return bv if bv is not None else av
                        return av + frac * (bv - av)
                    fi_age_low = _blend("p10_retire_age")
                    fi_age_high = _blend("p90_retire_age")
                    break

        return {
            "fi_number": fi_number,
            "fi_median_retire_age": fi_age,
            "fi_age_low": fi_age_low,
            "fi_age_high": fi_age_high,
            "already_fi": already_fi,
            "already_retired": already_retired,
            "target_success": target,
            "current_investable": current_inv,
            # Already past the target: the points far above today's balance only add a flat
            # line (and stretch the axis), so keep the first few.
            "success_by_networth": curve[:4] if already_fi else curve,
            "max_work_age": int(max_work_age),
        }

    return Plan("networth", key, user_overrides, job, finish,
                store=_small_cache_writer(_NW_CACHE, "networth", key))


def run_networth_analysis(
    user_overrides: dict,
    n_simulations: int = 1000,
    max_work_age: int = 70,
    progress_callback=None,
) -> Dict[str, Any]:
    """Find the investable net worth at which the household can stop working.

    Sweeps candidate portfolio targets; for each, ``run_monte_carlo_networth``
    simulates working until the investable balance first hits the target (or the
    work cap), then retiring. Returns the ``fi_number`` (smallest target meeting
    ``TARGET_SUCCESS_RATE``, interpolated between grid points), the typical age it
    is reached, the success-vs-net-worth curve, and today's investable balance.
    """
    return execute_plan(plan_networth_analysis(user_overrides, n_simulations, max_work_age),
                        progress_callback)


# Moved to the engine side (retirement_sim/mc_jobs.py) so the browser can run them.
_investable_at_retirement = mc_jobs.investable_at_retirement


_median_year1_withdrawal = mc_jobs.median_year1_withdrawal


def _swr_crossing(curve: List[dict], target: float):
    """Largest realized withdrawal rate whose success still meets target (success
    is monotonically DESCENDING in rate). None if even the lowest rate misses."""
    if not curve:
        return None
    if curve[0]["success"] < target:
        return None
    if curve[-1]["success"] >= target:
        return curve[-1]["realized_rate"]
    for j in range(1, len(curve)):
        if curve[j]["success"] < target:
            a, b = curve[j - 1], curve[j]
            span = a["success"] - b["success"]
            frac = ((a["success"] - target) / span) if span > 1e-9 else 0.0
            frac = min(1.0, max(0.0, frac))
            return a["realized_rate"] + frac * (b["realized_rate"] - a["realized_rate"])
    return curve[-1]["realized_rate"]


def plan_swr_analysis(user_overrides: dict, n_simulations: int = 1000,
                      target_retirement_age: int = 55) -> Plan:
    """The SWR sweep as calls: per spending level (a config patch), its realized
    year-1 withdrawal ("w1") and its success rate ("mc")."""
    key = (_hashable(user_overrides), int(n_simulations), int(target_retirement_age))
    hit = _small_cache_lookup(_SWR_CACHE, "swr", key)
    if hit is not None:
        return Plan("swr", key, user_overrides, result=hit)
    store = _small_cache_writer(_SWR_CACHE, "swr", key)
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        target = float(getattr(cfg, "TARGET_SUCCESS_RATE", 0.80))
        ra = int(target_retirement_age)
        inv0 = _investable_at_retirement(ra)
        if inv0 <= 0:
            result = {"error": "no-investable", "investable_at_retirement": 0.0,
                      "success_by_rate": [], "swr_rate": None, "target_success": target,
                      "retirement_age": ra}
            store(result)
            return Plan("swr", key, user_overrides, result=result)

        # Anchor the sweep on the user's ACTUAL plan. Total first-full-retirement-year
        # (both of you stopped working) withdrawal W0 =
        # living base (the knob) + c, where c is everything layered on top by the engine
        # (housing, healthcare, kids) MINUS income that covers it (Social Security, RMDs):
        # c is negative when income covers more than the fixed costs. To hit a target
        # draw W = r * inv0 we set the living base to W - c.
        # The rates run from below the plan's own (or 2%) up to the larger of 1.6x the
        # plan's rate and 10%, in geometric steps: a household with real headroom (a $25M
        # couple at 0.7%) or one whose income covers most spending (a 0.3% draw) still has its
        # crossing inside the sweep. If the top still passes, the result says so ("above X").
        living_0 = float(getattr(cfg, "retirement_living_base", lambda: 0.0)())
        rate_age = mc_jobs.first_full_retirement_age(ra)
        w0 = _median_year1_withdrawal(ra)
        if w0 <= 0:
            w0 = 0.04 * inv0  # fallback anchor if the baseline draw is unavailable
        c = w0 - living_0
        actual_rate = w0 / inv0
        r_lo = max(0.003, min(0.6 * actual_rate, 0.02))
        r_hi = max(1.6 * actual_rate, 0.10)
        r_grid = [float(r_lo * (r_hi / r_lo) ** (i / 17.0)) for i in range(18)]
        living_grid, kept = [], []
        for r in r_grid:
            living = float(max(0.0, r * inv0 - c))
            if living <= 0.0 and any(v <= 0.0 for v in living_grid):
                continue  # the same plan again: spending can't go below zero
            living_grid.append(living)
            kept.append(r)
        r_grid = kept
        scan_sims = max(300, min(int(n_simulations), 3000))
        patches = [{"RETIREMENT_SPENDING_MODE": "Absolute amount ($/yr)",
                    "RETIREMENT_SPENDING_ABSOLUTE": living} for living in living_grid]
        calls = []
        for i in range(len(r_grid)):
            # One seed for every spending level: the levels replay the same paths.
            calls += [["w1", i, [ra]], ["mc", i, [ra, scan_sims, mc_jobs.PATH_SEED]]]
        job = {"base": mc_jobs.snapshot(), "patches": patches, "calls": calls}
    finally:
        _restore_overrides(original)

    def finish(results: List[Any]) -> Dict[str, Any]:
        curve = []
        for i, r in enumerate(r_grid):
            w1, mc = results[2 * i], results[2 * i + 1]
            curve.append({
                "realized_rate": float(w1 / inv0) if inv0 > 0 else float(r),
                "spending": float(r * inv0),
                "success": float(mc.get("success_rate", 0.0)),
            })
        # Order by realized rate for a monotone x-axis; success DESCENDS with rate.
        curve.sort(key=lambda c: c["realized_rate"])
        return {
            "success_by_rate": curve,
            "swr_rate": _swr_crossing(curve, target),
            # Even the highest rate tested met the target: the safe rate is "at least" it.
            "swr_is_lower_bound": bool(curve) and curve[-1]["success"] >= target,
            "actual_rate": float(actual_rate),
            "target_success": target,
            "investable_at_retirement": inv0,
            "retirement_age": ra,
            "rate_age": rate_age,
        }

    return Plan("swr", key, user_overrides, job, finish, store=store)


def run_swr_analysis(user_overrides: dict, n_simulations: int = 1000,
                     target_retirement_age: int = 55, progress_callback=None) -> Dict[str, Any]:
    """Personalized safe-withdrawal-rate sweep.

    Sweeps the initial retirement spending from about 2% to 10% (or 1.6x the plan's
    own rate if higher) of the investable balance AT retirement, runs the Monte Carlo at each, and returns success rate vs the
    REALIZED initial total-withdrawal rate (so the curve shares an axis with the
    user's actual plan). ``swr_rate`` is the highest rate still meeting
    TARGET_SUCCESS_RATE (``swr_is_lower_bound`` when even the top of the sweep met it).
    NOTE: RETIREMENT_SPENDING_ABSOLUTE sets the non-housing
    living base; housing/healthcare/kids are layered on top by the engine, which
    is exactly why we plot the REALIZED total rate rather than the input rate.
    """
    return execute_plan(plan_swr_analysis(user_overrides, n_simulations, target_retirement_age),
                        progress_callback)


# =============================================================================
# Freedom milestones (utils/milestones.py, components/freedom_milestones.py)
# =============================================================================

def retirement_spending_basis(user_overrides: dict, retirement_age: int) -> dict:
    """What the plan spends a year in retirement, in today's dollars, WITHOUT
    simulating: the config's own expense helpers under the user's inputs.

    ``core`` is everyday spending, housing and children at the retirement age
    (``calculate_annual_expenses``, retirement mode and lifecycle preset included).
    ``health`` is health insurance and care for the household
    (``healthcare_cost_per_adult`` per adult). ``living`` is the part of ``core``
    the retirement-spending knob replaces (``retirement_living_base``), and
    ``today`` is what the household spends now. Taxes and one-off items are left
    out; the simulation adds them.

    For pricing places (utils/milestones.place_cost): ``weights`` is today's
    yearly amount per everyday category (place_costs categories; the legacy
    YOUR_OTHER / UTILITIES bundle when no SPEND_* category is set), in the same
    terms as the living base. ``housing`` is the config housing term at that age
    (``cfg.housing_annual``), ``pre_medicare`` whether that age is before
    Medicare, and ``health_knobs`` the pre-Medicare price inputs a place scales.

    Health follows the engine's pricing at that age (AccountPortfolio.
    quote_health_insurance_cost), not the flat 'early_retirement' band: the
    age-rated marketplace premium after subsidy plus out-of-pocket before
    Medicare (none while a working partner's employer plan covers you), the
    Medicare band / IRMAA after, grown by the expected healthcare real excess
    since today. MAGI: half the year's spending (``core``, the engine's own
    first estimate), plus a still-working partner's pay, plus the Roth
    conversion the engine would make that year. ``health_params``
    is that pricing as plain data, so utils/milestones.health_cost can re-price
    each place (its spending sets the MAGI, its price level the premiums).
    """
    try:
        from utils import place_costs as pc
        from utils import milestones as ms
    except ImportError:  # pragma: no cover
        from ui.utils import place_costs as pc  # type: ignore
        from ui.utils import milestones as ms  # type: ignore
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        age = max(int(retirement_age), int(getattr(cfg, "YOUR_AGE", 25)))
        if cfg.granular_nonhousing_annual() is not None:
            weights = {cat: float(getattr(cfg, key, 0) or 0) * 12.0
                       for key, cat in pc.CONFIG_KEYS.items()}
        else:
            weights = {pc.CAT_UTILITIES: float(getattr(cfg, "UTILITIES_MONTHLY", 0) or 0) * 12.0,
                       pc.CAT_FUN: float(getattr(cfg, "YOUR_OTHER_MONTHLY", 0) or 0) * 12.0,
                       pc.CAT_PARTNER: float(getattr(cfg, "PARTNER_OTHER_MONTHLY", 0) or 0) * 12.0}
        bands = getattr(cfg, "HEALTHCARE_COSTS_BY_AGE", None)
        core = float(cfg.calculate_annual_expenses(age, 1.0, 1.0, retirement=True,
                                                   retirement_age=age))
        health_params = _health_params(age, core)
        return {
            "core": core,
            "health": float(ms.health_cost(health_params, 0.5 * core)),
            "health_params": health_params,
            "living": float(cfg.retirement_living_base()),
            "today": float(getattr(cfg, "CURRENT_ANNUAL_EXPENSES", 0.0) or 0.0),
            "discretionary_ratio": float(getattr(cfg, "DISCRETIONARY_EXPENSE_RATIO", 0.30)),
            "retirement_age": age,
            "weights": {c: w for c, w in weights.items() if w > 0},
            "housing": float(cfg.housing_annual(age)),
            "pre_medicare": age < int(getattr(cfg, "MEDICARE_AGE", 65)),
            "health_knobs": {
                "ACA_BENCHMARK_MONTHLY_AT_40": _price_in_use("ACA_BENCHMARK_MONTHLY_AT_40", 40),
                "ACA_CHILD_MONTHLY": _price_in_use("ACA_CHILD_MONTHLY", 10),
                "HEALTHCARE_COSTS_BY_AGE": dict(bands) if isinstance(bands, dict) else None,
            },
        }
    finally:
        _restore_overrides(original)


def _price_in_use(key: str, age: int):
    """The marketplace price box ``key`` as the engine prices it now: with an area set that is
    the area's own price at ``age``, not whatever the box holds (the box may be absent or
    stale). A place then scales it, and ``health_area_overrides`` reads the scaled figure
    back as a rescaling of the area's prices."""
    table = getattr(cfg, "ACA_AREA_SILVER_MONTHLY", None)
    tiers = getattr(cfg, "ACA_AREA_TIERS", None)
    if table:
        return float(table[age])
    if tiers:
        return float(tiers["single"]) if key == "ACA_BENCHMARK_MONTHLY_AT_40" else getattr(cfg, key, None)
    return getattr(cfg, key, None)


_AREA_HEALTH_KEYS = ("ACA_AREA_SILVER_MONTHLY", "ACA_AREA_TIERS", "ACA_AREA_PLAN_RATIO",
                     "ACA_AREA_OOP_ANNUAL", "ACA_PREMIUM_GROWTH_NOMINAL",
                     "ACA_APPLICABLE_PCT_BANDS", "ACA_FPL_FIRST_PERSON",
                     "ACA_FPL_PER_ADDITIONAL_PERSON", "ACA_SUBSIDY_CLIFF_PCT",
                     "ACA_BELOW_100_FPL_POLICY")


def _health_params(age: int, core: float) -> dict:
    """The engine's health pricing as plain data (cfg must hold the plan): who
    is covered, the expected healthcare factor, a working partner's pay, the
    year's Roth conversion, the Medicare part, and the marketplace price inputs. Read by
    ``utils.milestones.health_cost``.

    Priced at ``age``, except while a still-working partner's employer plan
    covers the household (the engine then charges no marketplace premium): the
    quick rule wants the lasting cost, so it is priced at your age in the
    partner's first retired year (``age`` in the result) instead."""
    has_partner = cfg.has_partner()
    gap = cfg.YOUR_AGE - cfg.PARTNER_AGE
    pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    working = has_partner and pra is not None and age - gap < int(pra)
    if working and getattr(cfg, "PARTNER_EMPLOYER_HEALTH_COVERAGE", False):
        age = max(age, min(int(pra) + gap, int(cfg.plan_end_age())))
        working = age - gap < int(pra)          # still working at the plan's end
    partner_age = age - gap
    adults = [age] + ([partner_age] if has_partner else [])
    excess = float((getattr(cfg, "INFLATION_REAL_EXCESS", {}) or {}).get("healthcare", 0.0))
    factor = (1.0 + excess) ** max(0, age - int(cfg.YOUR_AGE))
    income = (float(sim.working_year_cashflow(age, partner_working=True, you_working=False)["partner_agi"])
              if working else 0.0)
    # Roth conversions fill ordinary income up to the target each early-retirement
    # year (AccountPortfolio.perform_roth_conversion), and they count in MAGI.
    conversion = 0.0
    trad = sum(float(getattr(cfg, k, 0) or 0) for k in (
        "YOUR_401K", "YOUR_TRADITIONAL_IRA", "PARTNER_401K", "PARTNER_TRADITIONAL_IRA",
        "YOUR_401K_CONTRIBUTION", "PARTNER_401K_CONTRIBUTION"))
    if getattr(cfg, "ENABLE_ROTH_CONVERSION", False) and age < cfg.ROTH_CONVERSION_STOP_AGE and trad > 0:
        target = cfg.roth_conversion_target(cfg.return_status("you"))
        if cfg.files_two_returns():
            target += cfg.roth_conversion_target(cfg.return_status("partner"))
        conversion = min(max(0.0, target - income), float(cfg.ROTH_CONVERSION_MAX_ANNUAL))
    on_medicare = [a for a in adults if a >= cfg.MEDICARE_AGE]
    magi = 0.5 * core + income + conversion
    medicare = 0.0
    if on_medicare:
        if cfg.files_two_returns():
            # Quick-rule estimate only: the split of this proxy MAGI between
            # the two returns is unknown here, so assume it evenly and price
            # each enrollee on their own return's tiers. The engine itself
            # prices each return's actual two-year-old MAGI.
            medicare = float(cfg.calculate_medicare_irmaa(
                magi / 2.0, factor, enrollees=len(on_medicare),
                status=cfg.return_status("you")))
        else:
            medicare = float(cfg.calculate_medicare_irmaa(
                magi, factor, enrollees=len(on_medicare)))
        if getattr(cfg, "MODEL_HEALTHCARE_COST_FLOOR", False):
            medicare = max(medicare, sum(cfg.healthcare_cost_per_adult(a, factor) for a in on_medicare))
    bands = getattr(cfg, "HEALTHCARE_COSTS_BY_AGE", None)
    return {
        "age": age, "adult_ages": adults, "kid_ages": list(cfg.children_at_home_ages(age)),
        "factor": factor, "income": income, "conversion": conversion, "medicare": medicare,
        "employer": bool(working and getattr(cfg, "PARTNER_EMPLOYER_HEALTH_COVERAGE", False)),
        # Unmarried couple: the marketplace quote prices two tax households
        # (proxy MAGI split evenly), as the engine does per return.
        "two_returns": bool(cfg.files_two_returns()),
        "source": {
            "ACA_ENABLED": bool(getattr(cfg, "ACA_ENABLED", True)),
            "MODEL_ACA_AGE_RATED": bool(getattr(cfg, "MODEL_ACA_AGE_RATED", False)),
            "MEDICARE_AGE": int(cfg.MEDICARE_AGE),
            "ACA_BENCHMARK_MONTHLY_AT_40": float(cfg.ACA_BENCHMARK_MONTHLY_AT_40),
            "ACA_CHILD_MONTHLY": float(cfg.ACA_CHILD_MONTHLY),
            "ACA_OOP_PER_PERSON_ANNUAL": float(cfg.ACA_OOP_PER_PERSON_ANNUAL),
            "SPEND_HEALTH_MONTHLY": float(getattr(cfg, "SPEND_HEALTH_MONTHLY", 0) or 0),
            "HEALTHCARE_COSTS_BY_AGE": dict(bands) if isinstance(bands, dict) else {},
            "ACA_BASE_ANNUAL_PREMIUM": float(getattr(cfg, "ACA_BASE_ANNUAL_PREMIUM", 0) or 0),
            # Healthcare by area: the plan's own prices, credit table and poverty line.
            **{k: copy.deepcopy(getattr(cfg, k, None)) for k in _AREA_HEALTH_KEYS},
            "INFLATION_REAL_EXCESS": dict(getattr(cfg, "INFLATION_REAL_EXCESS", {}) or {}),
        },
        "years": max(0, age - int(cfg.YOUR_AGE)),
    }


#: Rough tax rate on the part of a home-sale gain above the exclusion, for the
#: quick rule only (the engine taxes it exactly: federal LTCG, state, NIIT).
ROUGH_HOME_GAIN_TAX = 0.20


def home_sale_path(user_overrides: dict, last_age: int = None) -> dict:
    """What selling your home would bring at each age, the engine's way, WITHOUT
    simulating. For "sell, then buy or rent there" in Freedom milestones.

    Follows ``AccountPortfolio``: the home's value is flat in today's dollars;
    the loan amortizes a year per age at its own rate (extra principal
    included) in NOMINAL dollars and is deflated by ``cfg.cpi_index``; the
    basis and the exclusion are nominal too; the plan's own moves
    (``cfg.housing_events``) switch the home and loan at their ages, a new loan
    set in dollars of its year. ``proceeds[age]`` is the cash a sale AT that age, before
    that age's planned moves, leaves: value - loan - selling costs - a rough tax
    on any gain above the exclusion (``ROUGH_HOME_GAIN_TAX``). 0 while renting.
    ``housing[age]`` is what the plan itself pays for housing that year, its own
    moves included (``AccountPortfolio.housing_expense_for_age``).

    Also returns the plan's normalized ``events``, ``owner`` (owns today), the
    move inputs (``moving_costs``, ``mortgage_rate`` for a new loan,
    ``carry_after_payoff``) and ``legacy_move`` (the old single house move is on).
    """
    try:
        from retirement_sim.account_simulation import _level_payment
    except ImportError:  # pragma: no cover
        from account_simulation import _level_payment  # type: ignore
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        start = int(cfg.YOUR_AGE)
        end = max(start, int(cfg.plan_end_age() if last_age is None else last_age))
        events = cfg.housing_events()
        value = float(cfg.HOME_VALUE or 0)
        owns = value > 0 or float(cfg.MORTGAGE_MONTHLY or 0) > 0
        basis_raw = getattr(cfg, "HOME_COST_BASIS", None)
        basis = None if basis_raw is None else float(basis_raw)
        bal = float(cfg.MORTGAGE_BALANCE or 0)
        rate = float(cfg.MORTGAGE_RATE_FOR_PAYOFF)
        pi = _level_payment(bal, rate, int(cfg.MORTGAGE_YEARS_REMAINING or 0))
        sell_pct = float(getattr(cfg, "HOME_SELLING_COST_PCT", 0.06))
        exclusion = float(cfg.home_sale_exclusion())
        extra_fn = getattr(cfg, "extra_mortgage_payment_for_age", None)
        # Housing the plan itself pays at each age (its own moves included), the
        # engine's AccountPortfolio.housing_expense_for_age. Without moves that is
        # exactly the config term.
        monthly = float(cfg.MORTGAGE_MONTHLY or 0)
        payoff = start + int(cfg.MORTGAGE_YEARS_REMAINING or 0)
        rent = float(getattr(cfg, "SPEND_RENT_MONTHLY", 0) or 0) if cfg.is_renter() else 0.0
        carrying = None
        origin = start                     # the year the loan's dollars are fixed in
        proceeds, housing = {}, {}
        for age in range(start, end + 1):
            cpi = cfg.cpi_index(age)
            if owns and value > 0:
                fees = value * sell_pct
                net = max(0.0, value - max(0.0, bal) / cpi - fees)
                gain = (value - fees - (value if basis is None else basis / cpi)
                        - exclusion / cpi)
                proceeds[age] = max(0.0, net - max(0.0, gain) * ROUGH_HOME_GAIN_TAX)
            else:
                proceeds[age] = 0.0
            for e in (ev for ev in events if ev["age"] == age):
                if e["action"] == cfg.HOME_SELL_RENT:
                    value, bal, pi, owns, basis = 0.0, 0.0, 0.0, False, None
                    monthly, payoff, rent, carrying = 0.0, age, float(e["rent"]), None
                else:
                    value, rate = float(e["price"]), float(e["rate"])
                    bal = float(e["loan"]) * cpi
                    pi = _level_payment(bal, rate, e["years"])
                    owns, basis, origin = True, value * cpi, age
                    monthly, payoff, rent = float(e["monthly"]), age + int(e["years"]), 0.0
                    carrying = e.get("carrying_pct")
            if not events:
                housing[age] = float(cfg.housing_annual(age))
            elif not owns:
                housing[age] = rent * 12.0
            elif age < payoff:
                housing[age] = float(cfg.mortgage_real_annual(monthly * 12.0, value, age,
                                                              origin, carrying))
            else:
                housing[age] = float(cfg.home_carrying_cost_annual(value, carrying))
            if bal > 0 and pi > 0:
                extra = float(extra_fn(age)) * cpi if callable(extra_fn) else 0.0
                r = max(0.0, rate) / 12.0
                for _ in range(12):
                    after = bal * (1.0 + r) - pi
                    if after <= 0:
                        bal = 0.0
                        break
                    bal = after - min(extra / 12.0, after)
                    if bal < 0.01:
                        bal = 0.0
                        break
        return {
            "proceeds": proceeds,
            "housing": housing,
            "events": [dict(e) for e in events],
            "owner": float(cfg.HOME_VALUE or 0) > 0 or float(cfg.MORTGAGE_MONTHLY or 0) > 0,
            "moving_costs": float(getattr(cfg, "HOUSE_MOVING_COSTS", 10_000) or 0),
            "mortgage_rate": float(cfg.new_mortgage_rate()),
            "carry_after_payoff": bool(getattr(cfg, "MODEL_HOME_CARRYING_COST_AFTER_PAYOFF", True)),
            "legacy_move": bool(getattr(cfg, "HOUSE_MOVE_ENABLED", False)),
        }
    finally:
        _restore_overrides(original)


def plan_place_check(user_overrides: dict, place_overrides: dict, n_simulations: int = 1000,
                     target_retirement_age: int = 55, age_patch=None) -> Plan:
    """The success-by-age scan plus the target-age run for ONE place, as plain
    "scan" and "batch" calls (so the visitor's browser can run them).

    ``place_overrides`` are engine keys on top of the user's inputs (see
    milestones.place_overrides). ``age_patch(age)`` optionally gives config keys
    for retiring at that age (a move to the place AT that age:
    milestones.place_home_events); each scanned age and the target age run under
    their own patch. The scan uses the same seeds and run counts as
    ``plan_full_analysis``, so a place that changes nothing reproduces the plan's
    own earliest age."""
    merged = {**user_overrides, **place_overrides}
    n = max(1, int(n_simulations))
    your_age0 = int(merged.get("YOUR_AGE", getattr(cfg, "YOUR_AGE", 25)) or 25)
    scan_ages = list(range(max(25, your_age0), max(76, your_age0 + 5)))
    target0 = max(int(target_retirement_age), your_age0)
    patch_for = {}
    if age_patch is not None:
        for a in sorted(set(scan_ages) | {target0}):
            p = age_patch(a)
            if p:
                patch_for[a] = dict(p)
    key = (_hashable(merged), n, int(target_retirement_age), _freeze(patch_for))
    hit = _small_cache_lookup(_PLACE_CACHE, "place", key)
    if hit is not None:
        return Plan("place", key, merged, result=hit)
    original = _apply_overrides(build_config_overrides(merged))
    try:
        your_age = int(getattr(cfg, "YOUR_AGE", 25))
        target_age = max(int(target_retirement_age), your_age)
        target_success = float(getattr(cfg, "TARGET_SUCCESS_RATE", 0.80))
        scan_sims = max(200, n // 4)
        ages = list(range(max(25, your_age), max(76, your_age + 5)))
        patches, index = [], {}
        for a, p in patch_for.items():
            index[a] = len(patches)
            patches.append(p)
        calls = [["scan", index.get(age, -1), [age, scan_sims, mc_jobs.PATH_SEED, target_success]]
                 for age in ages]
        # The target age runs as the main analysis does (same paths, no per-path
        # detail), so a place that changes nothing gives the plan's own numbers.
        calls += _batch_calls(target_age, min(n, 5000), 0, index.get(target_age, -1))
        job = {"base": mc_jobs.snapshot(), "patches": patches, "calls": calls}
    finally:
        _restore_overrides(original)
    n_scans = len(ages)

    def finish(results: List[Any]) -> Dict[str, Any]:
        scans, chunks = results[:n_scans], results[n_scans:]
        by_age = {int(r["age"]): (r["successes"] / r["n"]) if r["n"] else 0.0 for r in scans}
        runs = sum(int(c["n"]) for c in chunks)
        at_target = (sum(int(c["successes"]) for c in chunks) / runs) if runs else 0.0
        by_age[target_age] = at_target
        earliest = next((a for a in sorted(by_age) if by_age[a] >= target_success), None)
        return {"earliest_retirement_age": earliest, "success_at_target": at_target,
                "target_age": target_age, "target_success": target_success,
                "success_rate_by_age": by_age}

    return Plan("place", key, merged, job, finish,
                store=_small_cache_writer(_PLACE_CACHE, "place", key))


def run_place_check(user_overrides: dict, place_overrides: dict, n_simulations: int = 1000,
                    target_retirement_age: int = 55, progress_callback=None,
                    age_patch=None) -> Dict[str, Any]:
    """Run ``plan_place_check`` here (the server)."""
    return execute_plan(plan_place_check(user_overrides, place_overrides, n_simulations,
                                         target_retirement_age, age_patch), progress_callback)


#: Lifecycle toggle flags that gate one-off/recurring life events in the engine.
#: When ANY of these is on, the plan diverges from a toggle-free baseline —
#: see ``run_whatif_delta``.
LIFECYCLE_TOGGLE_KEYS = (
    "CAR_ONETIME_ENABLED",
    "CAR_RECURRING_ENABLED",
    "HOUSE_MOVE_ENABLED",
    "RETIREMENT_VACATION_ENABLED",
)


def active_lifecycle_toggles(user_overrides: dict) -> List[str]:
    """Return the subset of ``LIFECYCLE_TOGGLE_KEYS`` that are truthy, plus
    "HOME_EVENTS" when the plan has planned home moves.

    Falls back to ``cfg``'s default for a key the caller hasn't overridden,
    so this reflects the toggle state that will actually be simulated.
    """
    active = []
    for key in LIFECYCLE_TOGGLE_KEYS:
        value = user_overrides.get(key, getattr(cfg, key, False))
        if bool(value):
            active.append(key)
    if user_overrides.get("HOME_EVENTS", getattr(cfg, "HOME_EVENTS", None)):
        active.append("HOME_EVENTS")
    return active


def run_whatif_delta(
    user_overrides: dict,
    n_simulations: int = 1000,
    target_retirement_age: int = 55,
    scan_age_range: tuple = (25, 76, 1),
    progress_callback=None,
) -> Dict[str, Any]:
    """Run the scenario (overrides as-is) and a baseline (all lifecycle
    toggles forced off), returning both full results plus the deltas.

    Both runs reuse ``run_full_analysis`` (same caching, same engine entry
    point) — no engine changes. Intended to be called only when at least one
    lifecycle toggle is active; callers should check ``active_lifecycle_toggles``
    first to avoid the extra baseline simulation when nothing is toggled on.

    Returns:
        {
          "scenario": <run_full_analysis result>,
          "baseline": <run_full_analysis result, all 4 toggles False>,
          "active_toggles": [str, ...],
          "delta": {
            "earliest_retirement_age": int | None,   # scenario - baseline (None if either is None)
            "success_rate": float,                    # scenario - baseline, at target age
            "median_final": float,                    # scenario - baseline
          },
        }
    """
    # Two full analyses run here, so split the progress bar in half: the
    # scenario drives the first 50%, the baseline the second 50%. Only forward
    # the callback when one was actually provided (keeps the no-progress path —
    # and callers that monkeypatch run_full_analysis without the kwarg — intact).
    scenario_kwargs: dict = {}
    baseline_kwargs: dict = {}
    if progress_callback is not None:
        def scenario_cb(frac, msg):
            progress_callback(frac * 0.5, msg)

        def baseline_cb(frac, msg):
            progress_callback(0.5 + frac * 0.5, msg)

        scenario_kwargs["progress_callback"] = scenario_cb
        baseline_kwargs["progress_callback"] = baseline_cb

    scenario = run_full_analysis(
        user_overrides, n_simulations=n_simulations,
        target_retirement_age=target_retirement_age, scan_age_range=scan_age_range,
        **scenario_kwargs,
    )

    baseline_overrides = whatif_baseline_overrides(user_overrides)
    baseline = run_full_analysis(
        baseline_overrides, n_simulations=n_simulations,
        target_retirement_age=target_retirement_age, scan_age_range=scan_age_range,
        **baseline_kwargs,
    )

    return whatif_from(user_overrides, scenario, baseline)

def whatif_baseline_overrides(user_overrides: dict) -> dict:
    """The same plan with every lifecycle toggle off and no planned moves."""
    return {**user_overrides, **{key: False for key in LIFECYCLE_TOGGLE_KEYS}, "HOME_EVENTS": []}


def whatif_from(user_overrides: dict, scenario: Dict[str, Any], baseline: Dict[str, Any]) -> Dict[str, Any]:
    """``run_whatif_delta``'s result from the two full analyses."""
    active_toggles = active_lifecycle_toggles(user_overrides)
    scenario_earliest = scenario.get("earliest_retirement_age")
    baseline_earliest = baseline.get("earliest_retirement_age")
    if scenario_earliest is None or baseline_earliest is None:
        earliest_delta = None
    else:
        earliest_delta = int(scenario_earliest) - int(baseline_earliest)

    scenario_primary = scenario.get("primary_result", {}) or {}
    baseline_primary = baseline.get("primary_result", {}) or {}

    return {
        "scenario": scenario,
        "baseline": baseline,
        "active_toggles": active_toggles,
        "delta": {
            "earliest_retirement_age": earliest_delta,
            "success_rate": float(scenario_primary.get("success_rate", 0.0)) - float(baseline_primary.get("success_rate", 0.0)),
            "median_final": float(scenario_primary.get("median_final", 0.0)) - float(baseline_primary.get("median_final", 0.0)),
        },
    }


def sweep_break_even(
    user_overrides: dict,
    param_name: str,
    values: List[float],
    target_retirement_age: int,
    target_success_rate: float,
    n_simulations: int = 500,
) -> Dict[str, Any]:
    """Sweep one numeric override across ``values`` at a fixed retirement age and
    find the break-even value: the first (lowest) value whose success rate is
    >= ``target_success_rate``.

    Reuses ``run_full_analysis`` for every point (same caching, same engine
    entry point) — no changes to the simulation engine itself. Intended for a
    small grid (e.g. 5-15 points); each point is a fresh Monte Carlo run.

    Args:
        user_overrides: The base overrides dict (as held in session state).
        param_name: Key to vary. Must be a key ``run_full_analysis`` will pass
            through ``build_config_overrides`` onto ``cfg`` (e.g. a plain
            numeric config attribute like ``YOUR_401K_CONTRIBUTION``).
        values: Candidate values to try, in ascending order.
        target_retirement_age: Retirement age held fixed for every point.
        target_success_rate: The success rate threshold to cross.
        n_simulations: Monte Carlo count per point (kept small by callers).

    Returns:
        {
          "param_name": str,
          "values": [float, ...],
          "success_rates": [float, ...],
          "break_even_value": float | None,   # first value crossing target, or None
          "target_success_rate": float,
        }
    """
    success_rates: List[float] = []
    break_even_value = None

    for value in values:
        merged = {**user_overrides, param_name: value}
        try:
            res = run_full_analysis(
                merged, n_simulations=n_simulations, target_retirement_age=target_retirement_age
            )
            primary = res.get("primary_result", {}) or {}
            rate = float(primary.get("success_rate", 0.0))
        except Exception:
            rate = 0.0
        success_rates.append(rate)
        if break_even_value is None and rate >= target_success_rate:
            break_even_value = value

    return {
        "param_name": param_name,
        "values": list(values),
        "success_rates": success_rates,
        "break_even_value": break_even_value,
        "target_success_rate": target_success_rate,
    }


# =============================================================================
# Work functions (uncached)
# =============================================================================

# --- Parallel Monte Carlo (worker pool) with an identical in-process fallback --
# Each unit of work is a ``mc_parallel.sim_task`` batch: (age, n_sims, detail_k,
# seed). Deterministic per-task seeds mean the PARALLEL result and the SERIAL
# fallback are byte-identical — the pool only changes HOW the work runs, not the
# numbers. Workers are forkserver/spawn processes (never forked from the
# threaded Streamlit process, where fork can deadlock and warns on Python
# 3.12+); each chunk carries the job's config snapshot, which the worker
# applies itself (``mc_jobs.run_local``), and ``_workers_skip_main`` keeps
# workers from re-importing the Streamlit app. The pool is long-lived, so
# worker startup is paid once per process, not once per analysis. On any
# pool failure we transparently run the same tasks in-process, so the
# result is identical either way.

_PARALLEL_MIN_TASKS = 4  # not worth spinning up a pool for trivially small work
_POOL_TIMEOUT_S = 300    # past this the pool is dropped and the calls run serially

# Number of chunks the target-age Monte Carlo is split into (the unit of work
# handed to a pool worker or a browser worker). The numbers don't depend on it:
# every path carries its own seed (see _batch_calls).
_PRIMARY_CHUNKS = 8


def _split_count(total: int, parts: int) -> List[int]:
    """Split ``total`` into up to ``parts`` near-equal positive chunk sizes."""
    if total <= 0:
        return []
    parts = max(1, min(parts, total))
    base, rem = divmod(total, parts)
    return [base + (1 if i < rem else 0) for i in range(parts)]


def _batch_calls(age: int, n: int, detail: int, patch: int = -1,
                 balances: bool = False) -> List[list]:
    """``n`` simulations at ``age`` as "batch" calls of up to _PRIMARY_CHUNKS
    chunks. Path ``k`` of the run is seeded ``mc_jobs.PATH_SEED + k`` (a chunk's
    seed is the base plus the index of its first path), so the paths -- and the
    results -- are the same however the run is split, and the same as the
    success-by-age scan's at that age. The first ``detail`` paths keep their
    trajectories and logs for the charts. ``balances`` asks each chunk for
    every path's balance by age (``mc_parallel.sim_task``), so per-age
    balance percentiles cover all ``n`` paths, not the detail sample."""
    calls, start = [], 0
    for size in _split_count(n, max(1, min(_PRIMARY_CHUNKS, n))):
        keep = max(0, min(size, detail - start))
        calls.append(["batch", patch,
                      [age, size, keep, mc_jobs.PATH_SEED + start, bool(balances)]])
        start += size
    return calls


def _emit_progress(progress_callback, done: int, total: int) -> None:
    if progress_callback is None:
        return
    try:
        progress_callback(done / total if total else 1.0,
                          f"Running Monte Carlo… ({done}/{total} batches)")
    except Exception:
        pass


def _available_cpus() -> int:
    """CPUs this process may use. On Linux, sched_getaffinity respects a
    container's CPU set, where os.cpu_count() reports every host CPU."""
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:  # macOS / Windows
        return os.cpu_count() or 1


def _max_workers() -> int:
    """Pool size cap: RETIREMENT_SIM_MAX_WORKERS (1 = never start workers). Defaults to 8
    locally and 2 when hosted (small shared containers)."""
    from utils.hosting import is_hosted
    default = 2 if is_hosted() else 8
    try:
        return max(1, int(os.environ.get("RETIREMENT_SIM_MAX_WORKERS", default)))
    except ValueError:
        return default


@dataclass
class Plan:
    """An analysis as independent, seeded engine calls (``job``, see
    retirement_sim/mc_jobs.py) plus ``finish``, which turns their results into
    the analysis result. Any mix of executors can fill the results -- this
    process, its worker pool, or the visitor's browser (utils/browser_compute.py)
    -- because every call seeds itself. ``result`` is set instead when nothing
    needs computing (cache hit, or an analysis that doesn't apply)."""
    kind: str
    key: tuple
    overrides: dict
    job: Optional[Dict[str, Any]] = None
    finish: Optional[Callable[[List[Any]], Dict[str, Any]]] = None
    local: Tuple[int, ...] = ()                 # calls the server runs itself even with a browser
    store: Optional[Callable[[Dict[str, Any]], None]] = None
    result: Optional[Dict[str, Any]] = None


def run_plan_calls(plan: Plan, indices: Optional[List[int]] = None,
                   progress_callback=None) -> List[Any]:
    """Run some (default: all) of a plan's calls here, under its overrides."""
    idx = list(range(len(plan.job["calls"]))) if indices is None else list(indices)
    if not idx:
        return []
    original = _apply_overrides(build_config_overrides(plan.overrides))
    try:
        return _run_calls(plan.job, idx, progress_callback)
    finally:
        _restore_overrides(original)


def finish_plan(plan: Plan, results: List[Any], from_browser: bool = False) -> Dict[str, Any]:
    """Results of all calls -> the analysis result (cached).

    ``from_browser``: some call results came from a visitor's browser. Those are
    untrusted, so the result is NOT written to the process-wide or disk cache,
    where it would be served to other visitors with the same inputs."""
    original = _apply_overrides(build_config_overrides(plan.overrides))
    try:
        result = plan.finish(results)
    finally:
        _restore_overrides(original)
    if plan.store is not None and not from_browser:
        plan.store(result)
    return result


def execute_plan(plan: Plan, progress_callback=None) -> Dict[str, Any]:
    """Run a whole plan on the server."""
    if plan.result is not None:
        return plan.result
    return finish_plan(plan, run_plan_calls(plan, None, progress_callback))


# --- Background execution of a plan (process pool, never forked from a thread) --
# The follow-up analyses (levers, FI, SWR, mortgage) used to run on the script
# thread, one per script run, so a click waited behind a sweep. ``submit_plan_bg``
# sends a plan's calls to a long-lived pool of "forkserver" workers instead and
# returns at once. A fork from the threaded Streamlit process could deadlock, and
# a forkserver worker starts clean, so each task carries its own config snapshot
# (``mc_jobs.run_local`` applies ``job["base"]``) and no CONFIG_LOCK is held while
# the workers compute. ``collect_bg`` (script thread) turns finished chunks into
# the result with ``finish_plan``, which takes the lock briefly. The numbers are the
# same as ``execute_plan``'s: every call seeds itself.

_BG_TIMEOUT_S = 900          # a plan not done by then is queued for the script thread (one per run)
_BG_NICE = 8                 # workers yield to the page: the server stays quick to answer
_bg_pool = None
_bg_pool_lock = threading.Lock()
# "forkserver" starts workers from a small clean helper process. It needs a local
# socket; where that is not allowed (some sandboxes), the pool uses "spawn" (a
# fresh interpreter per worker, a little slower to start).
_bg_methods = ["forkserver", "spawn"]


def bg_extras_enabled() -> bool:
    """On by default. RETIREMENT_SIM_BG_EXTRAS=0 returns to the old one-analysis-
    per-script-run path; RETIREMENT_SIM_MAX_WORKERS=1 (never start worker
    processes) turns it off too."""
    if os.environ.get("RETIREMENT_SIM_BG_EXTRAS", "").strip().lower() in ("0", "false", "no", "off"):
        return False
    return _max_workers() > 1 and hasattr(_mp, "get_context")


def _bg_executor():
    """The shared pool, started on first use. One worker fewer than the CPUs, so
    the server keeps a core for the page."""
    global _bg_pool
    with _bg_pool_lock:
        if _bg_pool is None:
            import atexit
            ctx = _mp.get_context(_bg_methods[0])
            if _bg_methods[0] == "forkserver":
                ctx.set_forkserver_preload(["retirement_sim.mc_jobs"])
            n = max(1, min(_available_cpus() - 1, _max_workers()))
            kw = {"initializer": os.nice, "initargs": (_BG_NICE,)} if hasattr(os, "nice") else {}
            _bg_pool = _cf.ProcessPoolExecutor(max_workers=n, mp_context=ctx, **kw)
            atexit.register(_bg_shutdown)
        return _bg_pool


_prep_local = threading.local()
_prep_lock = threading.Lock()
_prep_filtered = False
_MAIN_KEYS = ("init_main_from_name", "init_main_from_path", "main_path")


def _install_prep_filter() -> None:
    """Wrap ``multiprocessing.spawn.get_preparation_data`` once. The wrapper drops the
    main-file entries only on a thread that is inside ``_workers_skip_main``; for every
    other thread the data is what it always was."""
    global _prep_filtered
    with _prep_lock:
        if _prep_filtered:
            return
        from multiprocessing import spawn
        original = spawn.get_preparation_data

        def get_preparation_data(name):
            data = original(name)
            if getattr(_prep_local, "skip_main", False):
                for key in _MAIN_KEYS:
                    data.pop(key, None)
            return data

        spawn.get_preparation_data = get_preparation_data
        _prep_filtered = True


@contextlib.contextmanager
def _workers_skip_main():
    """Worker processes of the spawn and forkserver kinds re-import the parent's
    ``__main__`` file. Under ``streamlit run`` that file is app.py, and importing it
    in every worker (bare mode, all the components) costs seconds and does nothing
    useful: a task only needs ``retirement_sim``. While this thread starts workers,
    leave the main file out of their launch data. ``sys.modules["__main__"]`` is shared
    by every session (another session's script reads its ``__file__``), so it is not edited."""
    _install_prep_filter()
    previous = getattr(_prep_local, "skip_main", False)
    _prep_local.skip_main = True
    try:
        yield
    finally:
        _prep_local.skip_main = previous


def _bg_shutdown() -> None:
    global _bg_pool
    with _bg_pool_lock:
        pool, _bg_pool = _bg_pool, None
    if pool is not None:
        _terminate_pool(pool)
        pool.shutdown(wait=False, cancel_futures=True)


def _bg_reset_pool(broken) -> None:
    """Forget a pool that broke, so the next submit starts a fresh one."""
    global _bg_pool
    with _bg_pool_lock:
        if _bg_pool is broken:
            _bg_pool = None
    try:
        broken.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass


@dataclass
class BgHandle:
    """A plan whose calls are running in the background pool. ``generation``
    belongs to the session: a result from an older generation is dropped."""
    plan: "Plan"
    futures: List[Any]
    generation: int = 0
    submitted: float = 0.0
    executor: Any = None
    chunks: List[List[int]] = field(default_factory=list)   # call indices per future
    dropped: bool = False

    def ready(self) -> bool:
        """Every chunk has finished (or failed) and nobody has taken or dropped the plan."""
        return not self.dropped and all(f.done() for f in self.futures)


def submit_plan_bg(plan: Plan, generation: int = 0, executor=None,
                   on_done: Optional[Callable[[], None]] = None) -> BgHandle:
    """Send ``plan``'s calls to the background pool, in one chunk per worker (a
    chunk's calls are interleaved, so the slow and quick ones spread out).
    Returns at once. ``on_done()`` runs on a pool thread as each chunk finishes
    (the session waker's poke; it must be quick and must not touch Streamlit).
    Raises if the pool cannot take the work: the caller then runs the plan the
    old way."""
    ex = executor if executor is not None else _bg_executor()
    n_calls = len(plan.job["calls"])
    # Two chunks per worker: call costs vary widely, so one chunk per
    # worker leaves a worker holding the slow calls while the others idle.
    # More chunks than that only adds per-chunk job setup and on_done pokes
    # (bg extras have no progress bar to feed, unlike the main run).
    n_chunks = max(1, min(n_calls, 2 * (getattr(ex, "_max_workers", None) or _available_cpus())))
    chunks = [list(range(k, n_calls, n_chunks)) for k in range(n_chunks)]
    # The pool pickles the job later, on its own thread. The config snapshot shares its lists
    # and dicts with the live config, which the next edit changes: send a copy.
    job = {**plan.job, "base": copy.deepcopy(plan.job["base"])}
    if "patches" in job:
        job["patches"] = copy.deepcopy(job["patches"])
    try:
        with _workers_skip_main():
            futures = [ex.submit(mc_jobs.run_local, job, idx) for idx in chunks if idx]
    except Exception as e:
        if executor is None:
            _bg_reset_pool(ex)
            if isinstance(e, OSError) and len(_bg_methods) > 1:     # no local socket for forkserver
                logger.warning("background pool: %s unavailable (%s); trying %s",
                               _bg_methods[0], e, _bg_methods[1])
                del _bg_methods[0]
                return submit_plan_bg(plan, generation, on_done=on_done)
        raise
    handle = BgHandle(plan, futures, generation, time.time(), ex, [idx for idx in chunks if idx])
    if on_done is not None:
        for fut in futures:
            fut.add_done_callback(lambda _f: on_done())
    return handle


def cancel_bg(handle: BgHandle) -> None:
    """Drop a plan: chunks that have not started never will. A chunk already
    running finishes and is ignored."""
    handle.dropped = True
    for fut in handle.futures:
        fut.cancel()


class BgFailed(Exception):
    """The pool failed or took too long for ``plan``. The caller decides where to run it."""

    def __init__(self, plan: "Plan", reason: str = ""):
        super().__init__(f"{plan.kind}: {reason}")
        self.plan = plan


def collect_bg(handle: BgHandle, generation: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """The plan's result once every chunk is done, else None. Call it on the
    script thread. A handle of an older ``generation`` than the one given is
    cancelled and gives None, as does a dropped handle. If the pool failed, or
    took too long, this raises ``BgFailed`` (the handle is dropped) and runs nothing:
    the caller queues the plan, so a broken pool never blocks a page."""
    if handle.dropped:
        return None
    if generation is not None and handle.generation != generation:
        cancel_bg(handle)
        return None
    if not all(f.done() for f in handle.futures):
        if time.time() - handle.submitted <= _BG_TIMEOUT_S:
            return None
        logger.warning("background analysis %s timed out", handle.plan.kind)
        cancel_bg(handle)
        raise BgFailed(handle.plan, "timed out")
    plan = handle.plan
    handle.dropped = True                               # taken: not collected twice
    try:
        results: List[Any] = [None] * len(plan.job["calls"])
        for idx, fut in zip(handle.chunks, handle.futures):
            for i, r in zip(idx, fut.result()):
                results[i] = r
    except (Exception, _cf.CancelledError) as e:        # a broken pool, a cancelled chunk, ...
        logger.warning("background pool failed for %s (%s)", plan.kind, e)
        # Only a broken pool is reset. A plain error in one plan's task stays with that plan:
        # resetting cancels every other session's queued work (they would then run inline).
        if (isinstance(e, BrokenProcessPool) and handle.executor is not None
                and handle.executor is _bg_pool):
            _bg_reset_pool(handle.executor)
        raise BgFailed(plan, str(e)) from e
    return finish_plan(plan, results)


def cancel_entries(entries) -> None:
    """Cancel every ``(kind, handle, store)`` entry (a new run, a profile switch)."""
    for _kind, handle, _store in entries or []:
        cancel_bg(handle)


def drain_bg(entries: List[tuple], generation: int):
    """Poll ``(kind, handle, store)`` entries: ``(arrived, remaining, failed)``.
    ``arrived`` is ``[(kind, store, result)]`` for plans that finished. ``failed`` is
    ``[(kind, plan, store)]`` for plans the pool could not do (the caller queues them
    to run later). Plans of an older generation are cancelled and dropped."""
    arrived, remaining, failed = [], [], []
    for kind, handle, store in entries:
        try:
            result = collect_bg(handle, generation)
        except BgFailed as e:
            failed.append((kind, e.plan, store))
            continue
        except Exception:
            logger.exception("Background analysis %s failed", kind)
            continue
        if result is not None:
            arrived.append((kind, store, result))
        elif not handle.dropped:
            remaining.append((kind, handle, store))
    return arrived, remaining, failed


def _terminate_pool(ex) -> None:
    """Kill a pool's worker processes (best effort) and reap them, so a hung
    or abandoned worker cannot linger as a zombie that blocks interpreter
    exit (which is how a pool failure used to hang the whole test process)."""
    procs = list((getattr(ex, "_processes", None) or {}).values())
    for proc in procs:
        try:
            proc.terminate()
        except Exception:
            pass
    deadline = time.time() + 5
    for proc in procs:
        try:
            proc.join(max(0.0, deadline - time.time()))
            if proc.is_alive() and hasattr(proc, "kill"):
                proc.kill()
                proc.join(1)
        except Exception:
            pass


# The synchronous analysis pool: separate from the background-extras pool so a
# visitor's main run never queues behind another session's follow-up sweeps
# (the background workers are niced; these are not). Long-lived like it.
_sync_pool = None
_sync_pool_lock = threading.Lock()
_sync_methods = ["forkserver", "spawn"]


def _sync_executor():
    """The shared synchronous pool, started on first use."""
    global _sync_pool
    with _sync_pool_lock:
        if _sync_pool is None:
            import atexit
            ctx = _mp.get_context(_sync_methods[0])
            if _sync_methods[0] == "forkserver":
                ctx.set_forkserver_preload(["retirement_sim.mc_jobs"])
            n = max(2, min(_available_cpus() - 1, _max_workers()))
            _sync_pool = _cf.ProcessPoolExecutor(max_workers=n, mp_context=ctx)
            atexit.register(_sync_shutdown)
        return _sync_pool


def _sync_shutdown() -> None:
    global _sync_pool
    with _sync_pool_lock:
        pool, _sync_pool = _sync_pool, None
    if pool is not None:
        _terminate_pool(pool)
        pool.shutdown(wait=False, cancel_futures=True)


def _sync_reset_pool(broken) -> None:
    """Forget a pool that broke or hung, killing its workers; the next run
    starts a fresh one."""
    global _sync_pool
    with _sync_pool_lock:
        if _sync_pool is broken:
            _sync_pool = None
    _terminate_pool(broken)
    try:
        broken.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass


def _run_calls(job: Dict[str, Any], indices: List[int], progress_callback=None,
               executor=None, _retried: bool = False) -> List[Any]:
    """Run ``job``'s calls at ``indices`` (cfg already configured by the caller).

    Tries the forkserver/spawn worker pool first -- each chunk carries the
    job's config snapshot, so no worker inherits this process's state and
    nothing is forked from a Streamlit script thread; on ANY failure falls
    back to running the same calls in-process. Because each call carries its
    own seed, both paths yield identical results -- the pool is a pure speed
    optimization. ``executor`` is a test seam for the timeout/fallback path.
    """
    calls, patches = job["calls"], job.get("patches", [])
    total = len(indices)
    if (executor is not None or (total >= _PARALLEL_MIN_TASKS and _available_cpus() > 1
            and _max_workers() > 1 and "base" in job and hasattr(_mp, "get_context"))):
        ex = executor
        try:
            if ex is None:
                ex = _sync_executor()
            # Interleaved chunks, so slow and quick calls spread over workers.
            # Many small chunks (not 2 per worker): progress only fires when a
            # chunk finishes, and at 2 chunks/worker on a hosted 2-worker box
            # the first update took ~a quarter of the whole run -- the page sat
            # on "starting simulations" for a minute-plus and looked stuck.
            # Pickling the job per chunk is ~16KB, so granularity is cheap;
            # it also balances load when call costs vary (scan ages run
            # 50-200 sims each).
            n_chunks = max(1, min(total, 16 * (getattr(ex, "_max_workers", None) or _available_cpus())))
            chunks = [indices[k::n_chunks] for k in range(n_chunks)]
            chunks = [c for c in chunks if c]
            # The pool pickles the job on its own thread; the snapshot shares
            # lists/dicts with the live config, which the next edit changes.
            pool_job = {**job, "base": copy.deepcopy(job.get("base")),
                        "patches": copy.deepcopy(patches)}
            with _workers_skip_main():
                futs = {ex.submit(mc_jobs.run_local, pool_job, chunk): chunk for chunk in chunks}
            results: Dict[int, Any] = {}
            done = 0
            # Generous overall timeout: a hung worker raises TimeoutError ->
            # the pool is reset (workers killed and reaped) and the calls run
            # serially, instead of freezing the UI or the test process.
            for fut in _cf.as_completed(futs, timeout=_POOL_TIMEOUT_S):
                for i, r in zip(futs[fut], fut.result()):
                    results[i] = r
                done += len(futs[fut])
                _emit_progress(progress_callback, done, total)
            return [results[i] for i in indices]
        except Exception as e:  # BrokenProcessPool, pickle issues, timeout, task error...
            for fut in list(locals().get("futs", {})):
                fut.cancel()
            if executor is None and ex is not None:
                # TimeoutError is an OSError subclass, but a pool that merely
                # ran past _POOL_TIMEOUT_S is not a forkserver socket failure:
                # retrying it as spawn re-runs every call, then the serial
                # fallback runs them a third time.
                if (isinstance(e, OSError) and not isinstance(e, TimeoutError)
                        and len(_sync_methods) > 1 and not _retried):
                    # No local socket for forkserver (some sandboxes): spawn.
                    logger.warning("worker pool: %s unavailable (%s); trying %s",
                                   _sync_methods[0], e, _sync_methods[1])
                    _sync_reset_pool(ex)
                    del _sync_methods[0]
                    return _run_calls(job, indices, progress_callback, _retried=True)
                if isinstance(e, (_cf.TimeoutError, BrokenProcessPool)):
                    _sync_reset_pool(ex)    # hung/broken workers must not be reused
            logger.warning("parallel MC pool unavailable (%s); running serially in-process", e)
    out = []
    for pos, i in enumerate(indices, 1):
        out.append(mc_jobs.run_call(calls[i], patches))
        _emit_progress(progress_callback, pos, total)
    return out


# Withdrawal buckets that add up to a log row's ``total`` (traditional is split
# into discretionary + spent mandatory draws so
# ``traditional == chosen + rmd_spent + sepp_spent`` holds).
_WD_BUCKETS = ("cash", "taxable", "traditional_chosen", "rmd_spent", "sepp_spent", "roth", "hsa")
# Fields summarized by their own per-age median.
_WD_MEDIAN_FIELDS = ("portfolio_value", "total_taxes", "ss_tax", "niit", "state_tax", "penalties",
                     "rmd_gross", "sepp_gross", "roth_conversion", "roth_conversion_tax")


def _f(row: dict, key: str) -> float:
    return float(row.get(key, 0.0) or 0.0)


def _bucket_parts(row: dict) -> List[float]:
    """A log row's draws by ``_WD_BUCKETS``. Rows from before the engine split
    traditional count it all as discretionary (as the drawdown chart does)."""
    if "traditional_chosen" in row:
        chosen, rmd = _f(row, "traditional_chosen"), _f(row, "rmd_spent")
        sepp = _f(row, "sepp_spent")
    else:
        chosen, rmd, sepp = _f(row, "traditional"), 0.0, 0.0
    return [_f(row, "cash"), _f(row, "taxable"), chosen, rmd, sepp,
            _f(row, "roth"), _f(row, "hsa")]


def _withdrawal_pool(n: int, successes) -> List[int]:
    """Runs the per-year withdrawal statistic is taken over: the ones that last
    the plan (a depleted run's log stops early), or every run if none do."""
    survivors = [i for i in range(n) if successes[i]]
    return survivors if survivors else list(range(n))


def _withdrawals_basis(successes) -> dict:
    """What ``withdrawals_by_year`` summarizes, for the chart captions."""
    successes = list(successes or [])
    pool = _withdrawal_pool(len(successes), successes)
    return {"n_runs": len(pool), "survivors_only": any(successes)}


def _median_withdrawal_log_from_data(paths, logs, successes=None) -> List[dict]:
    """Per-age withdrawal breakdown across simulated runs (per-path LOGS, as the
    parallel workers return them), shaped like a ``withdrawal_log``.

    For each age: ``total`` is the MEDIAN of the runs' totals, split by source
    in the runs' average mix (each run's share of its own total, averaged with
    equal weight, so a huge year in one run cannot dominate the split); taxes,
    portfolio value, RMD and Roth-conversion amounts are their own medians.
    Buckets add up to ``total`` and ``traditional == traditional_chosen +
    rmd_spent + sepp_spent``, like an engine row. The statistic is taken over the runs that
    last the plan (every run if none do).

    One representative run used to be shown instead: its one-off years (a
    long-term-care year, a giant forced RMD on a lucky path) then read as the
    typical plan.
    """
    if not paths or not logs:
        return []
    n = min(len(paths), len(logs))
    if successes is None:
        successes = [True] * n
    usable = [i for i in range(n) if paths[i] and logs[i]]
    pool = [usable[j] for j in _withdrawal_pool(len(usable), [successes[i] for i in usable])]
    by_age: Dict[int, List[dict]] = {}
    for i in pool:
        for src in logs[i]:
            by_age.setdefault(int(src["age"]), []).append(src)

    rows: List[dict] = []
    for age in sorted(by_age):
        year = by_age[age]
        total = float(np.median([_f(r, "total") for r in year]))
        shares = [[p / s for p in parts] for parts in map(_bucket_parts, year)
                  if (s := sum(parts)) > 0]
        mix = np.mean(shares, axis=0) if shares else np.zeros(len(_WD_BUCKETS))
        row = {"age": age}
        row.update({k: float(total * m) for k, m in zip(_WD_BUCKETS, mix)})
        row["traditional"] = (row["traditional_chosen"] + row["rmd_spent"]
                              + row["sepp_spent"])
        row["total"] = total
        row.update({k: float(np.median([_f(r, k) for r in year])) for k in _WD_MEDIAN_FIELDS})
        row["rmd_gross"] = max(row["rmd_gross"], row["rmd_spent"])
        row["sepp_gross"] = max(row["sepp_gross"], row["sepp_spent"])
        pv = row["portfolio_value"]
        row["withdrawal_pct"] = total / max(1.0, pv)
        # A negligible pre-withdrawal balance makes the fraction meaningless:
        # flag the year and cap it rather than paint a spurious ~100%+ bar.
        row["depleted"] = pv <= max(1.0, total)
        if row["depleted"]:
            row["withdrawal_pct"] = min(row["withdrawal_pct"], 1.0)
        row["n_paths"] = len(year)
        rows.append(row)
    return rows


def _spending_by_age(spending_logs, field: str = "living") -> Dict[int, List[float]]:
    """``{age: [dollars, ...]}`` from per-path ``portfolio.spending_log`` rows."""
    from collections import defaultdict
    by_age = defaultdict(list)
    for log in spending_logs or []:
        for row in (log or []):
            try:
                a = int(row.get("age"))
                v = float(row.get(field, 0.0))
            except (TypeError, ValueError):
                continue
            if v == v and abs(v) != float("inf"):    # a NaN would poison every percentile
                by_age[a].append(v)
    return by_age


def _spending_percentiles(spending_logs, field: str = "living") -> List[dict]:
    """Per-age spending percentiles across MC paths, for the spending-range boxplot.

    ``spending_logs`` is a list of per-path logs (each a list of
    ``{'age','living','total'}`` rows from ``portfolio.spending_log``). Returns
    ``[{age, p10, p25, p50, p75, p90, n}, ...]`` sorted by age, using ``field``
    ('living' = guardrail-adjusted base spending, the market/guardrail-driven
    quantity; 'total' also includes healthcare/LTC/car). Values are today's
    (real) dollars — the chart may inflate them for a nominal view.
    """
    return _percentiles_by_age(_spending_by_age(spending_logs, field))


def _median_by_age(by_age: Dict[int, List[float]]) -> List[dict]:
    """``[{age, p50}, ...]`` from ``{age: [dollars, ...]}`` (empty ages left out)."""
    return [{"age": int(a), "p50": float(np.median(v))} for a, v in sorted(by_age.items()) if v]


def _percentiles_by_age(by_age: Dict[int, List[float]]) -> List[dict]:
    """``_spending_percentiles`` rows from ``{age: [dollars, ...]}``."""
    out: List[dict] = []
    for a in sorted(by_age):
        vals = by_age[a]
        if not vals:
            continue
        # Capped, evenly-spaced sample of raw values for the point-cloud/violin view.
        n = len(vals)
        idx = (np.linspace(0, n - 1, 80).astype(int) if n > 80 else np.arange(n))
        out.append({
            "age": a,
            "p10": float(np.percentile(vals, 10)),
            "p25": float(np.percentile(vals, 25)),
            "p50": float(np.percentile(vals, 50)),
            "p75": float(np.percentile(vals, 75)),
            "p90": float(np.percentile(vals, 90)),
            "samples": [round(float(vals[i]), 2) for i in idx],
            "n": len(vals),
        })
    return out


def spending_cut_stats(cuts_by_run) -> Optional[dict]:
    """How often the spending rules trim, from per-run lists of trim years
    (``mc_parallel.run_cuts``: ``[dollars, deep]`` per year; a bare number counts as
    a loss-year-only trim). One list per simulated run, empty = never trimmed.

    ``share``: runs with any trim. ``deep_share``: runs where the portfolio rule (a
    deep fall) ever trimmed. Loss-year trims happen in almost every run, so
    ``deep_share`` is the figure that tells plans apart. ``median_monthly``: the middle
    trim in dollars a month over every trim year. ``median_years``: the middle number
    of trim years among runs that trim. None when no run is given."""
    runs = [list(r) for r in (cuts_by_run or []) if isinstance(r, (list, tuple))]
    if not runs:
        return None

    def _year(y):
        return (float(y[0]), bool(y[1])) if isinstance(y, (list, tuple)) else (float(y), False)

    years = [[_year(y) for y in r] for r in runs]
    trimmed = [r for r in years if r]
    every = [d for r in trimmed for d, _deep in r]
    return {
        "share": len(trimmed) / len(runs),
        "deep_share": sum(1 for r in years if any(deep for _d, deep in r)) / len(runs),
        "median_monthly": float(np.median(every)) / 12.0 if every else 0.0,
        "median_years": float(np.median([len(r) for r in trimmed])) if trimmed else 0.0,
        "n": len(runs),
    }


def _error_totals(results: List[dict]) -> Tuple[int, Optional[str]]:
    """Total engine errors across ``sim_task`` / ``scan_age`` results, and the
    first error message (None if there was none)."""
    errors = sum(int(r.get("errors", 0) or 0) for r in results)
    first = next((str(r["first_error"]) for r in results if r.get("first_error")), None)
    return errors, first


def _assemble_primary_from_chunks(retirement_age: int, chunks: List[dict]) -> dict:
    """Build the ``primary_result`` dict from parallel ``sim_task`` chunk outputs.

    Aggregate stats (success rate / percentiles) use ALL sims across chunks; the
    trajectory + withdrawal-log detail uses the per-path samples the workers
    kept. Per-age balance/spending/health percentiles also use all sims (the
    chunks' ``balances_by_age`` / ``spending_by_age``), with a path that ran
    out counting as $0 after its last year -- the same denominator at every
    age as the success rate, not a survivor-conditional subset and not the
    ~300-path detail sample. This runs the primary sims ONCE (no separate
    trajectory batch), so it also removes the old redundant ~300-sim re-run.
    """
    finals: List[float] = []
    successes = 0
    n = 0
    details: List[dict] = []
    spending_by_age: Dict[int, List[float]] = {}
    health_by_age: Dict[int, List[float]] = {}
    balances_by_age: Dict[int, List[float]] = {}
    cuts_by_run: List[list] = []
    full_s = reduced_s = depleted_s = 0
    has_outcome_counts = bool(chunks)
    sim_errors, sim_first_error = _error_totals(chunks)
    for r in chunks:
        cuts = r.get("cuts_by_run")
        if isinstance(cuts, list):
            cuts_by_run.extend(cuts)
        oc = r.get("outcome_counts")
        if isinstance(oc, dict):
            full_s += int(oc.get("full_success", 0))
            reduced_s += int(oc.get("reduced_success", 0))
            depleted_s += int(oc.get("depleted", 0))
        else:
            has_outcome_counts = False
        finals.extend(r.get("finals", []))
        successes += int(r.get("successes", 0))
        n += int(r.get("n", 0))
        details.extend(r.get("details", []))
        for age, vals in (r.get("spending_by_age") or {}).items():
            spending_by_age.setdefault(int(age), []).extend(
                v for v in vals if v == v and abs(v) != float("inf"))
        for age, vals in (r.get("health_by_age") or {}).items():
            health_by_age.setdefault(int(age), []).extend(vals)
        for age, vals in (r.get("balances_by_age") or {}).items():
            balances_by_age.setdefault(int(age), []).extend(
                v for v in vals if v == v and abs(v) != float("inf"))
    aca_cliff_by_year = health_cliff.compact(
        health_cliff.merge(r.get("aca_cliff_by_age") for r in chunks))

    if n == 0:
        # Nothing ran (all errored) — defer to the legacy serial path.
        fallback = _run_primary_at_age(retirement_age, 200)
        fallback["sim_errors"], fallback["sim_first_error"] = sim_errors, sim_first_error
        return fallback

    success_rate = successes / n
    # Final-balance percentiles over ALL n runs (the stat tiles and the
    # trajectories table both read these, so they describe one population).
    median_final = float(np.median(finals)) if finals else 0.0
    p10_final = float(np.percentile(finals, 10)) if finals else 0.0
    p25_final = float(np.percentile(finals, 25)) if finals else 0.0
    p75_final = float(np.percentile(finals, 75)) if finals else 0.0
    p90_final = float(np.percentile(finals, 90)) if finals else 0.0

    paths = [d["trajectory"] for d in details if d.get("trajectory")]
    det_successes = [bool(d.get("success")) for d in details if d.get("trajectory")]
    logs = [d.get("withdrawal_log", []) for d in details if d.get("trajectory")]
    trajectory_is_synthetic = not paths
    if trajectory_is_synthetic:
        logger.warning("sim_runner: no simulated path returned a trajectory; "
                       "charting a placeholder curve instead")
        paths = [_synthetic_trajectory(retirement_age)]
        det_successes = [False]
        logs = [[]]

    # Per-age balance percentiles over ALL n paths when the chunks collected
    # them (balances_by_age); older chunk payloads without it fall back to
    # the detail-sample trajectories. The detail sample is capped at 300
    # paths however large n is, so its p10/p90 were much noisier than the
    # final-balance percentiles beside them.
    if balances_by_age and max(len(v) for v in balances_by_age.values()) >= n:
        networth_by_year = _percentiles_by_age(balances_by_age)
        median_traj = [(r["age"], r["p50"]) for r in networth_by_year]
        p10_traj = [(r["age"], r["p10"]) for r in networth_by_year]
        p90_traj = [(r["age"], r["p90"]) for r in networth_by_year]
    else:
        networth_by_year = _networth_percentiles(paths)
        median_traj, p10_traj, p90_traj = _percentile_trajectories(paths)
    sample_paths = paths[: min(20, len(paths))]
    allocation_by_year = _compute_allocation_by_year(median_traj, retirement_age)
    savings_contributions_by_year = _approximate_savings_contributions(retirement_age)
    withdrawals_by_year = _median_withdrawal_log_from_data(paths, logs, det_successes)
    income_sources_by_year = _approximate_income_sources(withdrawals_by_year, retirement_age)
    taxes_by_year = _approximate_taxes(withdrawals_by_year, retirement_age)
    # Every run's spending (sim_task.spending_by_age), not just the detail
    # sample, so the spending-range chart covers the same runs as the success
    # rate. A path that ran out stops logging spending; pad it as $0 funded
    # spending after that year (as balances already count it as $0), rather
    # than silently switching to a survivor-conditional distribution at
    # older ages while the caption says "all simulated runs". Health is
    # padded the same way so living + health stays one population.
    for by_age in (spending_by_age, health_by_age):
        for vals in by_age.values():
            if len(vals) < n:
                vals.extend([0.0] * (n - len(vals)))
    spending_by_year = _percentiles_by_age(spending_by_age)
    health_by_year = _median_by_age(health_by_age)
    bytype_logs = [d.get("bytype", []) for d in details if d.get("trajectory")]
    total_split = full_s + reduced_s + depleted_s
    outcome_split = (
        {
            "n": total_split,
            "full_success": full_s,
            "reduced_success": reduced_s,
            "depleted": depleted_s,
            "full_success_rate": full_s / total_split,
            "reduced_success_rate": reduced_s / total_split,
            "depleted_rate": depleted_s / total_split,
            "success_rate": (full_s + reduced_s) / total_split,
        }
        if has_outcome_counts and total_split > 0
        else None
    )

    return {
        "retirement_age": retirement_age,
        "success_rate": success_rate,
        "median_final": median_final,
        "p10_final": p10_final,
        "p25_final": p25_final,
        "p75_final": p75_final,
        "p90_final": p90_final,
        "n_simulations": n,
        # Paths the engine raised on (left out of n and the success rate) and the
        # first error, so a rate over survivors is not shown as a clean one.
        "sim_errors": sim_errors,
        "sim_first_error": sim_first_error,
        # True when no real path was available and the chart curve is made up.
        "trajectory_is_synthetic": trajectory_is_synthetic,
        "median_trajectory": median_traj,
        "p10_trajectory": p10_traj,
        "p90_trajectory": p90_traj,
        "sample_paths": sample_paths,
        "sample_successes": det_successes[: len(sample_paths)],
        "income_sources_by_year": income_sources_by_year,
        "allocation_by_year": allocation_by_year,
        "taxes_by_year": taxes_by_year,
        "savings_contributions_by_year": savings_contributions_by_year,
        "withdrawals_by_year": withdrawals_by_year,
        "withdrawals_basis": _withdrawals_basis(det_successes),
        "spending_by_year": spending_by_year,
        "health_by_year": health_by_year,
        "spending_cut_stats": spending_cut_stats(cuts_by_run),
        "outcome_split": outcome_split,

        # Per age: runs on the marketplace, runs over the 400% FPL cliff, median credit lost.
        "aca_cliff_by_year": aca_cliff_by_year,
        "networth_by_year": networth_by_year,
        "accessible_by_year": _accessible_percentiles(bytype_logs, logs, retirement_age),
    }


def _full_setup(user_overrides, n_simulations, target_retirement_age, scan_age_range):
    """Shared keys/calls for the full analysis and its deferred halves, so the
    primary-only and scan-only plans hit exactly the caches the combined plan
    would (a deferred scan is the same scan, just later)."""
    from utils.hosting import is_hosted
    if is_hosted():
        scan_sims_cap, scan_min_n = 100, 25
    else:
        scan_sims_cap, scan_min_n = 200, 50
    key = (_hashable(user_overrides), n_simulations, target_retirement_age,
           tuple(scan_age_range), scan_sims_cap, scan_min_n)
    scan_overrides = {k: v for k, v in user_overrides.items() if k != "TARGET_RETIREMENT_AGE"}
    scan_key = (_hashable(scan_overrides), n_simulations, tuple(scan_age_range),
                scan_sims_cap, scan_min_n)
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        your_age = int(getattr(cfg, "YOUR_AGE", 25))
        target = max(target_retirement_age, your_age)
        scan_sims = max(scan_sims_cap, n_simulations // 4) if not is_hosted() \
            else min(scan_sims_cap, max(scan_min_n, n_simulations // 4))
        start = max(scan_age_range[0], your_age)
        stop = max(scan_age_range[1], your_age + 5)
        scan_ages = list(range(start, stop, scan_age_range[2]))
        target_success = float(getattr(cfg, "TARGET_SUCCESS_RATE", 0.80))
        detail_cap = min(300, max(50, n_simulations // 3))
        primary_calls = _batch_calls(target, n_simulations, detail_cap, balances=True)
        scan_calls = [["scan", -1, [age, scan_sims, mc_jobs.PATH_SEED, target_success,
                                    scan_min_n, scan_min_n]] for age in scan_ages]
        base = mc_jobs.snapshot()
        snap = _snapshot_config()
        snap["NUM_SIMULATIONS"] = int(n_simulations)
    finally:
        _restore_overrides(original)
    return {"key": key, "scan_key": scan_key, "target": target,
            "target_success": target_success, "primary_calls": primary_calls,
            "scan_calls": scan_calls, "base": base, "snap": snap}


def _scan_finish(setup, scans, primary_success_rate):
    success_by_age = {int(r["age"]): (r["successes"] / r["n"]) if r["n"] else 0.0
                      for r in scans}
    if setup["target"] in success_by_age and primary_success_rate is not None:
        success_by_age[setup["target"]] = float(primary_success_rate)
    earliest = next((age for age in sorted(success_by_age)
                     if success_by_age[age] >= setup["target_success"]), None)
    scan_errors, scan_first_error = _error_totals(scans)
    return {"earliest_retirement_age": earliest,
            "success_rate_by_age": success_by_age,
            "scan_sim_errors": scan_errors,
            "scan_sim_first_error": scan_first_error,
            "scan_pending": False}


def plan_full_analysis(
    user_overrides: dict,
    n_simulations: int = 1000,
    target_retirement_age: int = 55,
    scan_age_range: tuple = (25, 76, 1),
) -> "Plan":
    """The full analysis as engine calls: the target age's N simulations in
    per-core chunks WITH trajectory/log detail ("batch", the first calls --
    ``Plan.local``, so the server runs them even when a browser helps), then one
    "scan" per retirement age for the success-by-age curve. Each scan stops early
    once its age is plainly far from the target (mc_jobs.scan_age), so the
    earliest age keeps full precision at a fraction of the cost."""
    setup = _full_setup(user_overrides, n_simulations, target_retirement_age, scan_age_range)
    key, scan_key = setup["key"], setup["scan_key"]
    hit = _CACHE.lookup(key)
    if hit is not None:
        return Plan("full", key, user_overrides, result=hit)
    cached_scans = _small_cache_lookup(_SCAN_CACHE, "scan", scan_key)
    calls = list(setup["primary_calls"])
    n_primary = len(calls)
    if cached_scans is None:
        calls += setup["scan_calls"]
    job = {"base": setup["base"], "patches": [], "calls": calls}
    fresh_scans: List[Any] = []

    def finish(results: List[Any]) -> Dict[str, Any]:
        primary = _assemble_primary_from_chunks(setup["target"], results[:n_primary])
        scans = cached_scans if cached_scans is not None else results[n_primary:]
        fresh_scans[:] = [] if cached_scans is not None else scans
        return {**_scan_finish(setup, scans, primary["success_rate"]),
                "primary_result": primary, "config_snapshot": setup["snap"]}

    def store(result: Dict[str, Any]) -> None:
        _CACHE.store(key, result)
        if fresh_scans:
            _small_cache_writer(_SCAN_CACHE, "scan", scan_key)(list(fresh_scans))

    return Plan("full", key, user_overrides, job, finish, local=tuple(range(n_primary)),
                store=store)


def plan_primary_analysis(user_overrides: dict, n_simulations: int = 1000,
                          target_retirement_age: int = 55,
                          scan_age_range: tuple = (25, 76, 1)) -> "Plan":
    """Primary result only; the success-by-age scan is deferred to
    ``plan_age_scan`` as a background extra, so the page renders after the
    target-age run instead of waiting for ~51 scan ages. The result carries
    ``scan_pending=True`` and empty by-age fields. Cached separately from the
    full analysis: a scanless result is never served as complete."""
    setup = _full_setup(user_overrides, n_simulations, target_retirement_age, scan_age_range)
    key = setup["key"]
    hit = _CACHE.lookup(key)
    if hit is not None:
        return Plan("full", key, user_overrides, result=hit)
    cached = _small_cache_lookup(_PRIMARY_CACHE, "primary", key)
    if cached is not None:
        return Plan("primary", key, user_overrides, result=cached)
    calls = list(setup["primary_calls"])
    job = {"base": setup["base"], "patches": [], "calls": calls}

    def finish(results: List[Any]) -> Dict[str, Any]:
        primary = _assemble_primary_from_chunks(setup["target"], results)
        return {"earliest_retirement_age": None, "success_rate_by_age": {},
                "scan_sim_errors": 0, "scan_sim_first_error": None,
                "scan_pending": True,
                "primary_result": primary, "config_snapshot": setup["snap"]}

    return Plan("primary", key, user_overrides, job, finish,
                local=tuple(range(len(calls))),
                store=_small_cache_writer(_PRIMARY_CACHE, "primary", key))


def plan_age_scan(user_overrides: dict, n_simulations: int = 1000,
                  target_retirement_age: int = 55, primary_success_rate=None,
                  scan_age_range: tuple = (25, 76, 1)) -> "Plan":
    """The deferred success-by-age scan. Same calls/cache key as the combined
    plan's scan half; finish returns just the by-age fields to merge into the
    primary result. ``primary_success_rate`` pins the target age on the curve
    to the main run's rate, as the combined plan does."""
    setup = _full_setup(user_overrides, n_simulations, target_retirement_age, scan_age_range)
    scan_key = setup["scan_key"]
    cached_scans = _small_cache_lookup(_SCAN_CACHE, "scan", scan_key)
    if cached_scans is not None:
        return Plan("agescan", scan_key, user_overrides,
                    result=_scan_finish(setup, cached_scans, primary_success_rate))
    job = {"base": setup["base"], "patches": [], "calls": list(setup["scan_calls"])}
    fresh: List[Any] = []

    def finish(results: List[Any]) -> Dict[str, Any]:
        fresh[:] = results
        return _scan_finish(setup, results, primary_success_rate)

    def store(_result: Dict[str, Any]) -> None:
        if fresh:
            _small_cache_writer(_SCAN_CACHE, "scan", scan_key)(list(fresh))

    return Plan("agescan", scan_key, user_overrides, job, finish, store=store)


def _run_primary_at_age(retirement_age: int, n_simulations: int) -> dict:
    """Full Monte Carlo at ``retirement_age`` + trajectory collection for charts."""
    overall = sim.run_monte_carlo_detailed(
        retirement_age=retirement_age, n_simulations=n_simulations, random_seed=7000
    )
    if isinstance(overall, dict):
        success_rate = float(overall.get("success_rate", 0.0))
        median_final = float(overall.get("median_final", 0.0))
        p10_final = float(overall.get("percentile_10", overall.get("p10_final", 0.0)))
        p25_final = float(overall.get("percentile_25", 0.0))
        p75_final = float(overall.get("percentile_75", 0.0))
        p90_final = float(overall.get("percentile_90", overall.get("p90_final", 0.0)))
    else:
        success_rate = median_final = p10_final = p25_final = p75_final = p90_final = 0.0

    # Collect per-year trajectories by running N individual sims and reading
    # portfolio.yearly_history. This is the ACTUAL model output — no fallback
    # needed because run_detailed_simulation returns (success, portfolio).
    # Seeded per path so this legacy/degraded fallback is reproducible run-to-run.
    n_paths = min(300, max(50, n_simulations // 3))
    paths, portfolios, successes = _collect_trajectories(retirement_age, n_paths=n_paths, seed=7001)
    median_traj, p10_traj, p90_traj = _percentile_trajectories(paths)
    sample_paths = paths[: min(20, len(paths))]

    allocation_by_year = _compute_allocation_by_year(median_traj, retirement_age)
    savings_contributions_by_year = _approximate_savings_contributions(retirement_age)

    # Per-age median withdrawal breakdown across the runs that last the plan.
    # income_sources_by_year and taxes_by_year for retirement years derive from
    # these same rows so the three charts stay internally consistent.
    withdrawals_by_year = _median_withdrawal_log(paths, portfolios, successes)

    income_sources_by_year = _approximate_income_sources(withdrawals_by_year, retirement_age)
    taxes_by_year = _approximate_taxes(withdrawals_by_year, retirement_age)
    spending_logs = [getattr(p, "spending_log", []) or [] for p in portfolios if p is not None]
    spending_by_year = _spending_percentiles(spending_logs)
    health_by_year = _median_by_age(_spending_by_age(spending_logs, "health"))
    bytype_logs = [_bytype_log_from_portfolio(p) for p in portfolios if p is not None]
    wlogs = [list(getattr(p, "withdrawal_log", []) or []) for p in portfolios if p is not None]
    cuts_by_run = [_mcp.run_cuts(log) for log in spending_logs]
    split_successes = [s for p, s in zip(portfolios, successes) if p is not None]
    from retirement_sim.outcome_split import summarize_outcome_split
    
    return {
        "retirement_age": retirement_age,
        "success_rate": success_rate,
        "median_final": median_final,
        "p10_final": p10_final,
        "p25_final": p25_final,
        "p75_final": p75_final,
        "p90_final": p90_final,
        "n_simulations": int(n_simulations),
        "trajectory_is_synthetic": all(p is None for p in portfolios),
        "median_trajectory": median_traj,
        "p10_trajectory": p10_traj,
        "p90_trajectory": p90_traj,
        "sample_paths": sample_paths,
        "sample_successes": successes[: len(sample_paths)],
        "income_sources_by_year": income_sources_by_year,
        "allocation_by_year": allocation_by_year,
        "taxes_by_year": taxes_by_year,
        "savings_contributions_by_year": savings_contributions_by_year,
        "withdrawals_by_year": withdrawals_by_year,
        "withdrawals_basis": _withdrawals_basis(successes),
        "spending_by_year": spending_by_year,
        "health_by_year": health_by_year,
        "spending_cut_stats": spending_cut_stats(
            cuts_by_run),
        "outcome_split": summarize_outcome_split(split_successes, cuts_by_run),
        "aca_cliff_by_year": health_cliff.from_spending_logs(spending_logs),
        "networth_by_year": _networth_percentiles(paths),
        "accessible_by_year": _accessible_percentiles(bytype_logs, wlogs, retirement_age),
    }


def _collect_trajectories(retirement_age: int, n_paths: int, seed: Optional[int] = None):
    """Run N individual sims; return (trajectories, portfolios, successes).
    With ``seed``, path ``i`` is seeded ``seed + i``.

    Returns three parallel lists so callers that need per-portfolio state
    (e.g. withdrawal_log) or per-path survival (whether the path lasted the
    full horizon) can index into the actual results.
    """
    paths: List[List[Tuple[int, float]]] = []
    portfolios: list = []
    successes: List[bool] = []
    first_error = None
    for i in range(n_paths):
        try:
            success, portfolio = sim.run_detailed_simulation(
                retirement_age, verbose=False, random_seed=sim.path_seed(seed, i))
        except Exception as exc:
            if first_error is None:
                first_error = exc
                logger.warning("sim_runner: trajectory run failed (%r); skipping such paths", exc)
            continue
        traj = _trajectory_from_portfolio(portfolio)
        if traj:
            paths.append(traj)
            portfolios.append(portfolio)
            successes.append(bool(success))
    if not paths:
        logger.warning("sim_runner: no trajectory run succeeded; charting a placeholder curve")
        paths = [_synthetic_trajectory(retirement_age)]
        portfolios = [None]
        successes = [False]
    return paths, portfolios, successes


def _trajectory_from_portfolio(portfolio) -> List[Tuple[int, float]]:
    """Read ``portfolio.yearly_history`` into [(age, total_balance), ...]."""
    out: List[Tuple[int, float]] = []
    history = getattr(portfolio, "yearly_history", None) or []
    for record in history:
        try:
            age = int(record["age"])
            total = float(record["total"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append((age, total))
    return out


def _synthetic_trajectory(retirement_age: int) -> List[Tuple[int, float]]:
    """Fallback only if no simulation succeeded; purely for chart placeholder."""
    start_age = int(getattr(cfg, "YOUR_AGE", 35))
    end_age = int(cfg.plan_end_age())
    value = float(getattr(cfg, "TOTAL_INVESTMENTS", 100_000))
    path: List[Tuple[int, float]] = []
    for age in range(start_age, end_age + 1):
        if age <= retirement_age:
            value = value * 1.05 + 20_000
        else:
            value = max(0.0, value * 1.03 - 60_000)
        path.append((age, value))
    return path


def _horizon_ages(all_ages: List[int]) -> List[int]:
    """Ages from the first one a path recorded to the plan's last year. A path
    that depleted stops recording, so when every run fails early the recorded
    ages alone end almost at once (a plan that is broke in year one would chart
    a single point); the percentile charts run to the plan's end, with the
    depleted paths at $0."""
    try:
        end = max(all_ages[-1], int(cfg.plan_end_age()))
    except Exception:  # pragma: no cover - defensive: no engine config
        end = all_ages[-1]
    return list(range(all_ages[0], end + 1))


def _percentile_trajectories(paths: List[List[Tuple[int, float]]]):
    """p10/p50/p90 of balances at each age, across the FULL horizon.

    Paths have different lengths: a path that depletes stops recording, so its
    trajectory ends early (last balance ~$0). We align every path on the union
    age axis and treat a depleted path as $0 for the years AFTER it ran out,
    rather than truncating ALL paths to the shortest one (the old ``min_len``
    approach clipped the median/band to the earliest failure age). Survivors
    dominate the upper percentiles; the low percentiles correctly fall toward
    $0 in years where many paths have already failed.
    """
    if not paths:
        return [], [], []
    all_ages = sorted({int(a) for p in paths for (a, _) in p})
    if not all_ages:
        return [], [], []
    ages = _horizon_ages(all_ages)
    rows = []
    for p in paths:
        by_age = {int(a): float(v) for a, v in p}
        # Missing years (after a depletion) count as $0 — the path is broke.
        rows.append([by_age.get(age, 0.0) for age in ages])
    matrix = np.array(rows)
    p10 = np.percentile(matrix, 10, axis=0)
    p50 = np.percentile(matrix, 50, axis=0)
    p90 = np.percentile(matrix, 90, axis=0)
    return (
        list(zip(ages, p50.tolist())),
        list(zip(ages, p10.tolist())),
        list(zip(ages, p90.tolist())),
    )


def _networth_percentiles(paths: List[List[Tuple[int, float]]]) -> List[dict]:
    """Per-age p10/p25/p50/p75/p90 of net worth across paths, for the net-worth
    box plot. Uses the SAME full-horizon alignment as _percentile_trajectories
    (a depleted path counts as $0 in years after it ran out). Returns
    ``[{age, p10, p25, p50, p75, p90}, ...]`` sorted by age (today's dollars)."""
    if not paths:
        return []
    all_ages = sorted({int(a) for p in paths for (a, _) in p})
    if not all_ages:
        return []
    ages = _horizon_ages(all_ages)
    rows = []
    for p in paths:
        by_age = {int(a): float(v) for a, v in p}
        rows.append([by_age.get(age, 0.0) for age in ages])
    matrix = np.array(rows)
    q = {p: np.percentile(matrix, p, axis=0) for p in (10, 25, 50, 75, 90)}
    # A capped, evenly-spaced sample of raw path values per age drives the
    # optional point-cloud / violin view (percentiles alone can't reconstruct it).
    n_paths = matrix.shape[0]
    idx = (np.linspace(0, n_paths - 1, 80).astype(int) if n_paths > 80
           else np.arange(n_paths))
    return [
        {"age": int(a), "p10": float(q[10][i]), "p25": float(q[25][i]),
         "p50": float(q[50][i]), "p75": float(q[75][i]), "p90": float(q[90][i]),
         "samples": [round(float(v), 2) for v in matrix[idx, i]]}
        for i, a in enumerate(ages)
    ]


# =============================================================================
# Best-effort per-year annotations (the simulator does not expose these directly).
# =============================================================================

def _bytype_log_from_portfolio(portfolio) -> List[dict]:
    """Per-year balance-by-category from a portfolio's yearly_history (serial
    path); mirrors mc_parallel._bytype_from_portfolio."""
    out: List[dict] = []
    for record in (getattr(portfolio, "yearly_history", None) or []):
        try:
            bt = record.get("by_type") or {}
            row = {"age": int(record["age"])}
            for k, v in bt.items():
                row[str(k)] = float(v)
            # The partner's own balances, as "partner_<category>" (bridge to 59½).
            for k, v in (record.get("partner_by_type") or {}).items():
                row["partner_" + str(k)] = float(v)
            if record.get("roth_penalty_free") is not None:
                row["roth_penalty_free"] = float(record["roth_penalty_free"])
            out.append(row)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _accessible_percentiles(bytype_logs: List[List[dict]], withdrawal_logs: List[List[dict]],
                            retirement_age: int) -> List[dict]:
    """Per bridge-year (retirement_age .. the 59.5 threshold), the median
    penalty-free ("accessible") balance by source PLUS the median annual
    withdrawal and penalty — all cross-path medians so the bridge chart and its
    verdict are computed on the SAME statistical object.

    Accessible = cash + taxable brokerage + penalty-free Roth (owner-specific
    basis/seasoned conversion layers from the engine; full Roth balance only
    for older logs without that field), plus the 401(k) when Rule of 55 applies, the partner's
    401(k) once THEY pass 59.5, and one year's 72(t) payment while a schedule runs. Penalized = traditional 401k/IRA + HSA
    (shown in full, including any part Rule of 55 frees). The
    reported ``accessible`` is the SUM of the per-source medians (so the stacked
    chart height equals the accessible figure). ``burn`` = median total annual
    withdrawal; ``penalty`` = median early-withdrawal penalty paid. A path that
    depleted before an age contributes $0 there.
    """
    early = float(getattr(cfg, "EARLY_WITHDRAWAL_AGE_401K_IRA", 59.5))
    if retirement_age > early:
        return []
    hi_age = int(early) + 1  # include the 59->60 transition around 59.5
    per_bt = [{int(r["age"]): r for r in (log or []) if "age" in r} for log in bytype_logs]
    per_wd = [{int(r["age"]): r for r in (log or []) if "age" in r} for log in (withdrawal_logs or [])]
    if not per_bt:
        return []
    # Early-access rules the engine honours: Rule of 55 frees the 401(k) (not IRAs)
    # once you separate at 55 or later; a 72(t) schedule pays a fixed penalty-free
    # amount each year of its run. Each owner's age decides their own accounts: your
    # 401(k) by your age, the partner's by theirs (open outright at 59.5, or at 55
    # with the Rule of 55 once they have stopped working).
    r55_on = bool(getattr(cfg, "RULE_OF_55_ENABLED", False))
    r55_min = int(getattr(cfg, "RULE_OF_55_MIN_SEPARATION_AGE", 55))
    r55 = r55_on and int(retirement_age) >= r55_min
    has_partner = cfg.has_partner()
    age_gap = int(getattr(cfg, "YOUR_AGE", 0)) - int(getattr(cfg, "PARTNER_AGE", 0))
    p_ret = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    partner_sep = float(p_ret) if p_ret is not None else float(retirement_age - age_gap)
    p_r55 = r55_on and has_partner and partner_sep >= r55_min
    sepp_on = bool(getattr(cfg, "SEPP_72T_ENABLED", False))
    sepp_start = int(getattr(cfg, "SEPP_72T_START_AGE", 45) or 45)
    sepp_amount = None
    out: List[dict] = []
    for a in range(int(retirement_age), hi_age + 1):
        p_age = a - age_gap
        you_r55_now = r55 and a >= r55_min
        p_free_now = has_partner and p_age >= early
        p_r55_now = p_r55 and not p_free_now and p_age >= partner_sep and p_age >= r55_min
        cash, taxable, roth, penal, rule55_paths, p_free, trad = [], [], [], [], [], [], []
        for d in per_bt:
            r = d.get(a)
            cash.append(float(r.get("cash", 0.0)) if r else 0.0)
            taxable.append(float(r.get("taxable", 0.0)) if r else 0.0)
            roth.append(float(r["roth_penalty_free"]) if r and r.get("roth_penalty_free") is not None
                        else (float(r.get("roth_ira", 0.0)) + float(r.get("roth_401k", 0.0))) if r else 0.0)
            k401_all = float(r.get("traditional_401k", 0.0)) if r else 0.0
            k401_partner = float(r.get("partner_traditional_401k", 0.0)) if r else 0.0
            ira_partner = float(r.get("partner_traditional_ira", 0.0)) if r else 0.0
            rule55_paths.append((k401_all - k401_partner if you_r55_now else 0.0)
                                + (k401_partner if p_r55_now else 0.0))
            p_free.append(k401_partner + ira_partner if p_free_now else 0.0)
            trad.append((k401_all + float(r.get("traditional_ira", 0.0))) if r else 0.0)
            penal.append((k401_all + float(r.get("traditional_ira", 0.0)) + float(r.get("hsa", 0.0))
                          - p_free[-1]) if r else 0.0)
        if not cash:
            continue
        rule55_m = float(np.percentile(rule55_paths, 50))
        partner_m = float(np.percentile(p_free, 50))
        sepp_m = 0.0
        if sepp_on and a >= sepp_start and cfg.sepp_72t_must_continue(a, sepp_start):
            if sepp_amount is None:  # locked at the schedule's first year
                basis = float(np.percentile(trad, 50))
                carve = float(getattr(cfg, "SEPP_72T_CARVEOUT", 0.0) or 0.0)
                sepp_amount = cfg.sepp_72t_annual_amount(min(carve, basis) if carve > 0 else basis, max(a, sepp_start))
            sepp_m = float(sepp_amount)
        burn, pen = [], []
        for d in per_wd:
            r = d.get(a)
            burn.append(float(r.get("total", 0.0)) if r else 0.0)
            pen.append(float(r.get("penalties", 0.0)) if r else 0.0)
        cash_m = float(np.percentile(cash, 50))
        tax_m = float(np.percentile(taxable, 50))
        roth_m = float(np.percentile(roth, 50))
        out.append({
            "age": a,
            "cash": cash_m,
            "taxable": tax_m,
            "roth": roth_m,
            "rule55": rule55_m,
            "partner_open": partner_m,   # an older partner's 401(k), open by THEIR age
            "sepp": sepp_m,
            "penalized": float(np.percentile(penal, 50)),
            "accessible": cash_m + tax_m + roth_m + rule55_m + partner_m + sepp_m,  # = stacked chart height
            "burn": float(np.percentile(burn, 50)) if burn else 0.0,
            "penalty": float(np.percentile(pen, 50)) if pen else 0.0,
        })
    return out


def _median_withdrawal_log(paths, portfolios, successes=None) -> List[dict]:
    """``_median_withdrawal_log_from_data`` for the serial path, which holds
    portfolio objects rather than plain logs."""
    logs = [list(getattr(p, "withdrawal_log", None) or []) if p is not None else []
            for p in (portfolios or [])]
    return _median_withdrawal_log_from_data(paths, logs, successes)


def social_security_path(user_overrides: dict, ages, retirement_age: int) -> Dict[int, float]:
    """The household's Social Security at each age under ``user_overrides``
    (today's dollars), the engine's own figure: after the earnings test, which
    withholds an early claimant's benefit while they work and credits it back
    after full retirement age (account_simulation.social_security_for_year).
    0 everywhere when Social Security is off. ``retirement_age`` is when you
    stop work."""
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        if not bool(getattr(cfg, "INCLUDE_SOCIAL_SECURITY", False)):
            return {int(a): 0.0 for a in ages}
        return {int(a): float(sim.social_security_for_year(
                    int(a), None if int(a) < int(retirement_age) else int(retirement_age))["total"])
                for a in ages}
    finally:
        _restore_overrides(original)


def working_year_flows(user_overrides: dict, age: int, retirement_age: int) -> dict:
    """Where one working year's pay goes, in today's dollars, for the Income
    tile's "Where this year's pay goes" chart. No simulation, no randomness.

    * Pay, pre-tax savings, taxes and take-home: the engine's own
      ``account_simulation.working_year_cashflow`` (as the tax and savings
      charts use it), so a comp row's fixed ``after_tax``, two returns for an
      unmarried couple and the after-tax 401(k) are all handled there.
    * Spending: the engine's own figure for that year. The working years up to
      ``age`` are replayed with ``simulate_accumulation_year`` at a 0% return
      (returns change balances, not what a year spends), and the year's
      ``spending_log`` total is used: housing as the engine has it that year
      (a housing timeline, extra principal), children, college after the 529s
      pay their part, and debt payments. It is split into the expense
      categories (``utils.expense_categories``); what the split can't name
      (college after the 529s) is the remainder, so the parts add up to the
      engine's total.
    * Brokerage: what is left of take-home after spending and the after-tax
      savings (Roth IRAs, after-tax 401(k), 529s), the engine's Auto sweep
      (a brokerage floor counts). A negative remainder is ``shortfall``, the
      amount the engine draws from savings. Manual mode invests set amounts,
      so the rest is ``left_over`` (not invested).
    * Employer money (401(k) match, HSA deposit, ESPP discount) is extra
      compensation, not pay, so it is reported apart (``employer``).

    Partner pay follows the partner's own retirement age, as in the engine.
    ``coasting`` is True past a Coast FIRE age: the engine saves nothing that
    year, so the flows above don't apply (the chart says so instead).
    """
    try:
        from utils.expense_categories import CATEGORIES
    except ImportError:  # pragma: no cover
        from ui.utils.expense_categories import CATEGORIES  # type: ignore
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        start = int(cfg.YOUR_AGE)
        age = max(start, int(age))
        retirement_age = int(retirement_age)
        has_partner = cfg.has_partner()
        pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
        gap = start - int(getattr(cfg, "PARTNER_AGE", 0) or 0)

        def partner_working(a: int) -> bool:
            if not has_partner:
                return False
            return a < retirement_age if pra is None else (a - gap) < int(pra)

        cf = sim.working_year_cashflow(age, partner_working=partner_working(age))

        # The engine's spending for the year (see the docstring).
        portfolio = sim.create_initial_portfolio()
        for a in range(start, age + 1):
            sim.simulate_accumulation_year(portfolio, a, 0.0, partner_working=partner_working(a))
        coasting = bool(getattr(portfolio, "coasting", False))
        log = [r for r in portfolio.spending_log if int(r.get("age", -1)) == age]

        if sim._mortgage_swap_active(portfolio):
            housing = float(portfolio.housing_expense_for_age(age))
            owns = bool(portfolio.owns_home())
            has_loan = float(portfolio.mortgage_expense_for_age(age)) > 0
        else:
            housing = float(cfg.housing_annual(age))
            owns = not cfg.is_renter()
            has_loan = bool(cfg.has_mortgage(age))
        housing_label = ("Mortgage" if owns and has_loan
                         else "Property tax + insurance" if owns else "Rent")

        spending: Dict[str, float] = {}
        if cfg.granular_nonhousing_annual() is not None:
            for c in CATEGORIES:
                if has_partner or not c.partner_only:
                    spending[c.label] = float(getattr(cfg, c.key, 0) or 0) * 12.0
        else:   # the legacy bundle (no SPEND_* category set)
            spending["Utilities"] = float(getattr(cfg, "UTILITIES_ANNUAL", 0) or 0)
            spending["Other"] = float(getattr(cfg, "YOUR_OTHER_ANNUAL", 0) or 0)
            if has_partner:
                spending["Partner spending"] = float(getattr(cfg, "PARTNER_OTHER_MONTHLY", 0) or 0) * 12.0
        # The lifecycle preset's change (food, fun) on its own category.
        by_label = {c.key: c.label for c in CATEGORIES}
        mults = getattr(cfg, "SPEND_LIFECYCLE_MULTIPLIERS_BY_AGE", None) or {}
        kids_home = bool(cfg.children_at_home_ages(age))
        for key in cfg._LIFECYCLE_CATEGORIES:
            monthly = getattr(cfg, key, None)
            if monthly is None or by_label.get(key) not in spending:
                continue
            if mults:
                m = float((mults.get(key) or {}).get(age, 1.0))
            else:
                m = cfg.lifecycle_multiplier(key, age, None, None, False, kids_at_home=kids_home)
            spending[by_label[key]] += float(monthly) * 12.0 * (m - 1.0)
        spending[housing_label] = housing
        spending["Children"] = float(cfg.calculate_child_expenses(age))
        spending["Debt payments"] = float(cfg.debt_payment_for_age(age))
        named = sum(spending.values())
        college_bill = float(cfg.calculate_college_expenses(age)["total"])
        if log:
            living = float(log[-1]["living"])
        else:   # coasting: the year is not logged
            living = named + college_bill
        rest = living - named
        if college_bill > 0:
            spending["College (after 529s)"] = max(0.0, rest)
        elif abs(rest) > 0.5:
            spending["Other"] = spending.get("Other", 0.0) + rest
        spending = {k: v for k, v in spending.items() if v > 0.5}
        spend_total = sum(spending.values())

        you = float(cf["your_wages"] + cf["your_other"])
        partner = float(cf["partner_wages"] + cf["partner_other"])
        ss = float(cf["social_security"])
        your_401k, partner_401k = float(cf["your_401k"]), float(cf["partner_401k"])
        your_hsa = float(cf["your_hsa"])
        your_take, partner_take = float(cf["your_take_home"]), float(cf["partner_take_home"])
        # Each earner's tax is what is left of their pay after deferrals and take-home
        # (a comp row's fixed take-home included); Social Security sits on your return.
        you_tax = max(0.0, you + ss - your_401k - your_hsa - your_take)
        partner_tax = max(0.0, partner - partner_401k - partner_take)
        take_home = your_take + partner_take

        roth = float(cf["your_roth"] + cf["partner_roth"])
        after_tax_401k = float(cf["your_after_tax_401k"])
        plan_529 = float(sum(cfg.child_529_contributions(age)))
        electives = roth + after_tax_401k + plan_529
        residual = take_home - living - electives
        your_floor = getattr(cfg, "YOUR_BROKERAGE_CONTRIBUTION", None)
        partner_floor = getattr(cfg, "PARTNER_BROKERAGE_CONTRIBUTION", None) if has_partner else None
        auto = str(getattr(cfg, "SAVINGS_MODE", "Auto")).startswith("Auto")
        if auto:
            brokerage = max(residual, float(your_floor or 0) + float(partner_floor or 0), 0.0)
        else:
            if your_floor is not None and float(your_floor) > 0:
                mine = float(your_floor)
            else:
                mine = max(0.0, float(cf["saved"]) - float(cf["your_roth"]) - plan_529 - after_tax_401k)
            if partner_floor is not None and float(partner_floor) > 0:
                theirs = float(partner_floor)
            elif has_partner:
                theirs = max(0.0, partner_take - float(cf["partner_roth"])
                             - float(getattr(cfg, "PARTNER_ANNUAL_SPENDING", 0) or 0))
            else:
                theirs = 0.0
            brokerage = mine + theirs
        outflow = spend_total + roth + after_tax_401k + plan_529 + brokerage
        shortfall = max(0.0, outflow - take_home)
        left_over = max(0.0, take_home - outflow)

        espp = float(cf["base_salary"]) * float(getattr(cfg, "YOUR_ESPP_PCT", 0.0) or 0.0) \
            * float(getattr(cfg, "YOUR_ESPP_DISCOUNT", 0.0) or 0.0)
        employer = {
            "401(k) match": float(cf["your_match"] + cf["partner_match"]),
            "HSA deposit": float(cf["your_hsa_employer"]),
            "ESPP discount": espp,
        }
        state = str(getattr(cfg, "STATE_CHOICE", "") or "")
        return {
            "age": age,
            "you": you, "partner": partner, "social_security": ss,
            "gross": you + partner + ss,
            "you_tax": you_tax, "partner_tax": partner_tax,
            "federal": float(cf["federal"]), "state": float(cf["state"]), "fica": float(cf["fica"]),
            "state_label": f"State ({state})" if len(state) == 2 else "State",
            "two_returns": bool(cf["two_returns"]),
            "your_401k": your_401k, "partner_401k": partner_401k, "your_hsa": your_hsa,
            "your_take_home": your_take, "partner_take_home": partner_take,
            "take_home": take_home,
            "roth": roth, "after_tax_401k": after_tax_401k, "plan_529": plan_529,
            "brokerage": brokerage, "left_over": left_over, "shortfall": shortfall,
            "spending": spending, "spending_total": spend_total,
            "employer": {k: v for k, v in employer.items() if v > 0.5},
            "auto": auto, "coasting": coasting, "has_partner": has_partner,
        }
    finally:
        _restore_overrides(original)


def _approximate_income_sources(withdrawal_rows: List[dict], retirement_age: int) -> List[IncomeSourceYearRow]:
    """Per-year retirement income breakdown from the per-age median
    withdrawal rows (see ``_median_withdrawal_log_from_data``), plus Social
    Security income (deterministic, the same in every run).

    Account draws are mapped directly from the log (no hardcoded split).
    ``cash`` draws are folded into ``taxable`` — both are already-taxed
    dollars with no further income tax due — because the chart's fixed
    5-series layout has no separate cash bucket.
    """
    include_ss = bool(getattr(cfg, "INCLUDE_SOCIAL_SECURITY", False))
    calc_ss = getattr(cfg, "calculate_social_security", None)

    out: List[dict] = []
    for row in withdrawal_rows:
        age = int(row.get("age", 0))
        if age < retirement_age:
            continue
        ss = 0.0
        # No claim-age gate here: the partner may claim at their own age, and
        # the benefit is already 0 before anyone has claimed. The engine's own
        # figure, after the earnings test (a still-working partner's withheld
        # benefit, credits after full retirement age).
        if include_ss and calc_ss is not None:
            try:
                ss = float(sim.social_security_for_year(age, retirement_age)["total"])
            except Exception:
                ss = 0.0
        out.append({
            "age": age,
            "ss": ss,
            "traditional": float(row.get("traditional", 0.0)),
            "roth": float(row.get("roth", 0.0)),
            "taxable": float(row.get("taxable", 0.0)) + float(row.get("cash", 0.0)),
            "hsa": float(row.get("hsa", 0.0)),
            # Transfer, not income — see IncomeSourceYearRow docstring above.
            "roth_conversion": float(row.get("roth_conversion", 0.0)),
        })
    return out


def _compute_allocation_by_year(median_traj, retirement_age: int) -> List[AllocationYearRow]:
    calc_alloc = getattr(cfg, "calculate_asset_allocation", None)
    if calc_alloc is None:
        return []
    start_age = int(getattr(cfg, "YOUR_AGE", 25))
    end_age = int(cfg.plan_end_age())
    # Use configured age range so the chart spans current age → plan end
    # regardless of how far any single simulation path advanced. Fall back to
    # median_traj ages only if config is misconfigured.
    if end_age > start_age:
        ages = list(range(start_age, end_age + 1))
    else:
        ages = [int(age) for age, _ in median_traj] if median_traj else []
    out: List[dict] = []
    for age in ages:
        try:
            stock, bond = calc_alloc(age, retirement_age)
            out.append({
                "age": int(age),
                "stock_pct": float(stock),
                "bond_pct": float(bond),
            })
        except Exception:
            continue
    return out


def _partner_last_work_age(retirement_age: int) -> int:
    """First age (yours) at which nobody in the household earns wages, at least
    ``retirement_age``. A partner with their own later PARTNER_RETIREMENT_AGE keeps
    earning, and paying tax and saving, after you retire."""
    pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    if pra is None or not cfg.has_partner():
        return int(retirement_age)
    gap = int(getattr(cfg, "YOUR_AGE", 25)) - int(getattr(cfg, "PARTNER_AGE", 0))
    return min(max(int(retirement_age), int(pra) + gap), int(cfg.plan_end_age()))


def _approximate_savings_contributions(retirement_age: int) -> List[SavingsContributionYearRow]:
    """Per-year contribution breakdown from current age to retirement.

    Pulls YOUR_COMPENSATION_BY_AGE + partner defaults from cfg so the rows
    reflect overrides applied for this run. Values are static defaults per year
    (no stochastic noise); this drives the savings stacked-bar chart.

    HAND-SYNCED with ``components/income_over_time.py`` (the Income tile), which
    projects the same working-years income from ``user_overrides``. Both read the
    comp table and, past its last age, grow the last row by
    ``(1 + YOUR_SALARY_GROWTH_RATE) ** years``. Change one -> change the other,
    or the two screens disagree about the same run.
    See ``tests/test_income_parity.py``.

    NOTE: the engine's comp-table lookups (``age in table`` /
    ``max(table.keys())`` in account_simulation._your_comp_for_age, used via
    working_year_cashflow) require INT keys. Profiles are stored as JSON (string keys) and restored by
    ``utils.profile_io._restore_int_keys``; if that ever regresses this function
    silently falls into its ``else`` branch and reports ZERO income.

    finding #9 — ``your_brokerage``/``partner_brokerage`` are derived from the
    SAME residual-sweep formula ``simulate_accumulation_year`` uses in Auto
    mode (account_simulation.py): residual = household_after_tax - living -
    after_tax_electives, split pro-rata by each person's own after-tax
    capacity, with the flat *_BROKERAGE_CONTRIBUTION override acting as a
    floor. Previously this used the pre-baked ``comp['saved']`` (a static ~10%-
    of-after-tax formula) which ignores the sweep entirely and understated
    real brokerage contributions by ~50%. Manual mode (no sweep) falls back to
    the flat override / ``comp['saved']`` exactly as the engine's MANUAL branch
    does.
    """
    start_age = int(getattr(cfg, "YOUR_AGE", 25))
    # Exclusive upper bound: your retirement, or later when a partner with their
    # own retirement age keeps working (and saving) after you stop.
    end_age = _partner_last_work_age(retirement_age)
    if end_age <= start_age:
        return []

    calc_529 = getattr(cfg, "calculate_529_contribution", None)
    calc_expenses = getattr(cfg, "calculate_annual_expenses", None)
    partner_spending = float(getattr(cfg, "PARTNER_ANNUAL_SPENDING", 0))
    savings_mode = str(getattr(cfg, "SAVINGS_MODE", "Auto-allocate (recommended)"))
    your_brokerage_override = getattr(cfg, "YOUR_BROKERAGE_CONTRIBUTION", None)
    _has_partner = cfg.has_partner()
    partner_brokerage_override = (getattr(cfg, "PARTNER_BROKERAGE_CONTRIBUTION", None)
                                  if _has_partner else None)

    # Partner's own working boundary (separate-partner-retirement-age feature).
    # This loop only spans the primary's working years, so by default the partner
    # is working throughout (== prior behavior). When PARTNER_RETIREMENT_AGE puts
    # the partner's retirement before the primary's, their contributions drop to
    # zero on time. A single household has no partner working years at all.
    _pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    _partner_age0 = int(getattr(cfg, "PARTNER_AGE", 0))
    _age_gap = start_age - _partner_age0  # primary_age - partner_age

    def _partner_working(a: int) -> bool:
        if not _has_partner:
            return False
        if _pra is None:
            return True
        return (a - _age_gap) < int(_pra)

    out: List[dict] = []
    for age in range(start_age, end_age):
        # The engine's own per-year pay, deferrals, match, Roth limits, taxes
        # and take-home (account_simulation.working_year_cashflow). After your
        # own retirement only the partner's side is filled in.
        you_working = age < retirement_age
        cf = sim.working_year_cashflow(age, partner_working=_partner_working(age),
                                       you_working=you_working)
        base = cf["base_salary"]
        saved = cf["saved"]
        your_after_tax = cf["your_take_home"]
        your_gross = cf["your_wages"] + cf["your_other"]
        employer_match = cf["your_match"]
        your_after_tax_401k = cf["your_after_tax_401k"]
        your_roth_contribution = cf["your_roth"]

        # 529 (treated as spend — not saved into brokerage)
        contribution_529 = 0.0
        if calc_529 is not None:
            try:
                contribution_529 = float(calc_529(age))
            except Exception:
                contribution_529 = 0.0

        partner_salary = cf["partner_wages"] + cf["partner_other"]
        partner_after_tax = cf["partner_take_home"]
        partner_roth = cf["partner_roth"]
        partner_401k_year = cf["partner_401k"]

        if not you_working:
            # You are retired: the partner's pay covers spending first and any
            # surplus is banked by the engine without being tracked per year, so
            # only their 401(k), match and Roth are shown.
            your_brokerage = partner_brokerage = 0.0
        elif savings_mode.startswith("Auto") and calc_expenses is not None:
            # AUTO — same residual sweep as simulate_accumulation_year:
            # household_after_tax - living - after_tax_electives, then attributed
            # by the "split expenses evenly, bank your own remainder" rule (each
            # covers half of living from their own income; the residual lands
            # mostly in the higher earner's brokerage).
            try:
                living = float(calc_expenses(age, 1.0, childcare_factor=1.0))
            except Exception:
                living = 0.0
            your_electives = your_roth_contribution + contribution_529 + your_after_tax_401k
            partner_electives = partner_roth
            household_after_tax = your_after_tax + partner_after_tax
            residual = max(0.0, household_after_tax - living - your_electives - partner_electives)

            your_floor = float(your_brokerage_override) if your_brokerage_override else 0.0
            partner_floor = float(partner_brokerage_override) if partner_brokerage_override else 0.0
            total_brokerage = max(residual, your_floor + partner_floor)

            half_living = 0.5 * living
            your_capacity = max(0.0, your_after_tax - your_electives)
            partner_capacity = max(0.0, partner_after_tax - partner_electives)
            if bool(getattr(cfg, "PRIMARY_PAYS_HOUSING", False)):
                # Same housing term the engine splits off: the mortgage, or the
                # owner's post-payoff carrying cost (cfg.owner_housing_annual).
                _oh = getattr(cfg, "owner_housing_annual", None)
                _hm = getattr(cfg, "has_mortgage", None)
                if _oh is not None:
                    mortgage_year = float(_oh(age))
                else:
                    mortgage_year = (float(getattr(cfg, "MORTGAGE_ANNUAL", 0.0))
                                     if (_hm is None or _hm(age)) else 0.0)
                rest = max(0.0, living - mortgage_year)
                your_expense = mortgage_year + 0.5 * rest
                partner_expense = 0.5 * rest
            else:
                your_expense = partner_expense = half_living
            your_after_half = your_capacity - your_expense
            partner_after_half = partner_capacity - partner_expense
            pos_total = max(0.0, your_after_half) + max(0.0, partner_after_half)
            your_share = (max(0.0, your_after_half) / pos_total) if pos_total > 0 else 1.0
            your_brokerage = max(0.0, total_brokerage * your_share)
            partner_brokerage = max(0.0, total_brokerage - your_brokerage)
        else:
            # MANUAL — flat override or legacy comp['saved']-based formula,
            # matching simulate_accumulation_year's MANUAL branch exactly.
            if your_brokerage_override is not None and float(your_brokerage_override) > 0:
                your_brokerage = float(your_brokerage_override)
            else:
                your_brokerage = max(0.0, saved - your_roth_contribution - contribution_529 - your_after_tax_401k)

            if partner_brokerage_override is not None and float(partner_brokerage_override) > 0:
                partner_brokerage = float(partner_brokerage_override)
            else:
                partner_brokerage = max(0.0, partner_after_tax - partner_roth - partner_spending)

        out.append({
            "age": int(age),
            "your_401k": float(cf["your_401k"]),
            "your_employer_match": float(employer_match),
            "your_hsa": float(cf["your_hsa"] + cf["your_hsa_employer"]),
            "your_roth": float(your_roth_contribution),
            "your_aftertax_roth": float(your_after_tax_401k),
            "your_brokerage": float(your_brokerage),
            "partner_401k": float(partner_401k_year),
            "partner_employer_match": float(cf["partner_match"]),
            "partner_roth": float(partner_roth),
            "partner_brokerage": float(partner_brokerage),
            # Household income for the savings-rate chart. partner_salary /
            # partner_after_tax are already 0 when the partner has retired early.
            "gross_income": float(your_gross + partner_salary),
            "after_tax_income": float(your_after_tax + partner_after_tax),
        })
    return out


def _approximate_taxes(withdrawal_rows: List[dict], retirement_age: int) -> List[TaxYearRow]:
    """Per-year tax breakdown covering current age through plan end.

    Working-years: the engine's own federal / state / FICA split for the year
    (account_simulation.working_year_cashflow -> cfg.working_year_taxes: real
    brackets by filing status, the chosen state's table, FICA per earner), on
    the full pay including bonus + RSU + other income. It used to be the
    comp table's flat after_tax gap split 75/25 into "federal"/"state", which
    showed state tax even with no state income tax.
    Retirement-years: the engine's logged taxes, as the per-age median across
    runs (see ``_median_withdrawal_log_from_data``). The log records the
    combined income-tax total (``total_taxes``: federal + state + LTCG +
    Roth-conversion + RMD + SS tax minus penalties) plus the separable ``niit``
    and ``state_tax``. State is reported as its own band; federal (which here
    also carries the LTCG, conversion and RMD tax) is the rest after NIIT and
    state, so the total counts each dollar once. ``ltcg`` stays 0 (the log has
    no separate LTCG figure). Provides ``gross_income`` so downstream
    effective-rate calcs work.

    The ages are the years the simulation runs: ``cfg.plan_end_age()`` is when
    the plan ENDS, so the last year simulated is the one before it (a row for
    the end age itself would be an empty year).
    """
    start_age = int(getattr(cfg, "YOUR_AGE", 25))
    end_age = int(cfg.plan_end_age())
    # Use configured age range so tax chart spans current age → plan end
    # regardless of how far any single simulation path advanced.
    if end_age > start_age:
        ages = list(range(start_age, end_age))
    else:
        ages = [int(row.get("age", 0)) for row in withdrawal_rows] if withdrawal_rows else []

    taxes_by_age = {int(row.get("age", -1)): row for row in withdrawal_rows}

    # Partner's own working boundary (separate-partner-retirement-age feature),
    # as in _approximate_savings_contributions.
    _pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    _age_gap = start_age - int(getattr(cfg, "PARTNER_AGE", 0))
    _has_partner = int(getattr(cfg, "PARTNER_AGE", 0)) > 0
    last_work_age = _partner_last_work_age(retirement_age)

    out: List[dict] = []
    for age in ages:
        if age < retirement_age:
            partner_working = (not _has_partner or _pra is None
                               or (age - _age_gap) < int(_pra))
            cf = sim.working_year_cashflow(age, partner_working=partner_working)
            out.append({
                "age": int(age),
                "federal": float(cf["federal"]),
                "state": float(cf["state"]),
                "ltcg": 0.0,
                "niit": 0.0,
                "fica": float(cf["fica"]),
                "gross_income": float(cf["gross_income"]),
            })
        else:
            # A partner who keeps working after you retire still earns and pays tax
            # on that pay; the engine's withdrawal log carries only the portfolio side.
            partner_pay = None
            if age < last_work_age:
                partner_pay = sim.working_year_cashflow(age, partner_working=True,
                                                        you_working=False)
            # Retirement year: the median withdrawal row's logged taxes for this
            # age (zeros if no run covers it, e.g. every run ended earlier).
            # gross_income = every dollar the year's tax is charged on: the
            # withdrawals, the whole forced RMD (the part reinvested rather than
            # spent is still taxed), Roth conversions (their tax is in the total),
            # real SS income (netted out of `total` upstream) and a working
            # partner's pay. Using the net RMD (after its tax) pushed the
            # effective rate above the top bracket.
            row = taxes_by_age.get(age)
            if row is not None:
                total_taxes = float(row.get("total_taxes", 0.0))
                niit = float(row.get("niit", 0.0))
                # Medians are taken per field, so keep the parts inside the total.
                state_tax = min(float(row.get("state_tax", 0.0)), max(0.0, total_taxes - niit))
                ss_income = 0.0
                if bool(getattr(cfg, "INCLUDE_SOCIAL_SECURITY", False)):
                    calc_ss = getattr(cfg, "calculate_social_security", None)
                    if calc_ss is not None:
                        try:
                            ss_income = float(sim.social_security_for_year(
                                age, retirement_age)["total"])
                        except Exception:
                            ss_income = 0.0
                reinvested_rmd = max(0.0, float(row.get("rmd_gross", 0.0)) - float(row.get("rmd_spent", 0.0)))
                gross_income = (float(row.get("total", 0.0)) + reinvested_rmd
                                + float(row.get("roth_conversion", 0.0)) + ss_income)
            else:
                total_taxes = 0.0
                niit = 0.0
                state_tax = 0.0
                gross_income = 0.0
            federal = max(0.0, total_taxes - niit - state_tax)
            fica = 0.0
            if partner_pay is not None:
                federal += float(partner_pay["federal"])
                state_tax += float(partner_pay["state"])
                fica = float(partner_pay["fica"])
                gross_income += float(partner_pay["gross_income"])
            out.append({
                "age": int(age),
                # finding #17 — `total_taxes` already INCLUDES niit (see
                # _flush_withdrawal_log: NIIT is folded into total_taxes_paid,
                # and niit is only separated out for display). Subtract it back
                # out of the `federal` bucket so `federal + state + ltcg + niit`
                # (the chart's _total()) recovers the real total exactly once,
                # instead of double-counting NIIT on top of an already-inclusive
                # federal figure.
                "federal": federal,
                "state": state_tax,
                "ltcg": 0.0,
                "niit": niit,
                "fica": fica,
                "gross_income": gross_income,
            })
    return out


def _snapshot_config() -> dict:
    keys = [
        "YOUR_AGE", "PARTNER_AGE", "YOUR_BIRTH_YEAR", "PARTNER_BIRTH_YEAR",
        "TOTAL_INVESTMENTS", "TOTAL_NET_WORTH", "CURRENT_ANNUAL_EXPENSES",
        "PLAN_UNTIL_AGE", "PARTNER_PLAN_UNTIL_AGE", "TARGET_SUCCESS_RATE", "NUM_SIMULATIONS",
        "ACTIVE_RETURN_SCENARIO", "INCLUDE_SOCIAL_SECURITY",
        "DYNAMIC_SPENDING_ENABLED", "RETURN_BASED_SPENDING_ENABLED", "ENABLE_ROTH_CONVERSION",
        "SS_CLAIM_AGE",
    ]
    snap = {k: getattr(cfg, k, None) for k in keys}
    snap["PLAN_END_AGE"] = int(cfg.plan_end_age())
    return snap


def _payoff_projection_for(overrides: dict, extra: float) -> dict:
    """Deterministic payoff projection under ``overrides`` + ``extra`` principal.

    Applies the overrides onto cfg (same monkeypatch discipline as every other
    entry point here) so the projection sees the user's real loan, then restores.
    """
    try:
        from retirement_sim.account_simulation import mortgage_payoff_projection
    except Exception:
        return {}
    original = _apply_overrides(build_config_overrides(overrides))
    try:
        return mortgage_payoff_projection(extra)
    except Exception:
        return {}
    finally:
        _restore_overrides(original)


_MORTGAGE_CACHE: Dict[str, Any] = {}
_SMALL_CACHES.append(_MORTGAGE_CACHE)


def has_mortgage_to_prepay() -> bool:
    """Is there a loan for extra principal to pay down (cfg must be configured)?
    Today's mortgage, or one from any planned purchase in the housing timeline
    (cfg.housing_events: a renter buying with a loan counts); and the engine
    must be tracking the balance (TRACK_HOME_EQUITY_PAYDOWN), or extra payments
    change nothing."""
    if not getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False):
        return False
    if float(getattr(cfg, "MORTGAGE_BALANCE", 0) or 0) > 0:
        return True
    return any(e["action"] != cfg.HOME_SELL_RENT and e["loan"] > 0
               for e in cfg.housing_events())


def plan_mortgage_paydown(
    user_overrides: dict,
    n_simulations: int = 500,
    target_retirement_age: int = 55,
    extra_grid: "List[float] | None" = None,
) -> Plan:
    """The paydown sweep as calls: the target age's simulations at each extra
    payment (a config patch). Only the success rate and final balances are used,
    so no age scan -- it used to run a whole full analysis per grid point and
    throw the scan away, which made this sweep ~90% of the first run's time.
    Same seeds as the full analysis's main run, so point 0 equals the plan's own
    success rate. Without a loan to prepay it doesn't run at all."""
    if extra_grid is None:
        extra_grid = [0.0, 6_000.0, 12_000.0, 24_000.0, 36_000.0, 60_000.0]
    grid = sorted({float(max(0.0, v)) for v in extra_grid} | {0.0})   # baseline on the curve
    key = (_hashable(user_overrides), int(n_simulations), int(target_retirement_age), tuple(grid))
    hit = _small_cache_lookup(_MORTGAGE_CACHE, "mortgage_paydown", key)
    if hit is not None:
        return Plan("mortgage", key, user_overrides, result=hit)
    store = _small_cache_writer(_MORTGAGE_CACHE, "mortgage_paydown", key)
    n = max(1, int(n_simulations))
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        if not has_mortgage_to_prepay():
            result = {"curve": [], "no_mortgage": True, "baseline_success": 0.0,
                      "baseline_payoff_age": None, "best_extra": None, "best_delta": 0.0,
                      "helps": False, "helps_significantly": False, "noise_floor_pp": 0.0,
                      "n_simulations": n}
            store(result)
            return Plan("mortgage", key, user_overrides, result=result)
        target_age = max(int(target_retirement_age), int(getattr(cfg, "YOUR_AGE", 25)))
        base = mc_jobs.snapshot()
    finally:
        _restore_overrides(original)
    patches = []
    for extra in grid:
        o = _apply_overrides(build_config_overrides({**user_overrides,
                                                     "EXTRA_MORTGAGE_PAYMENT_ANNUAL": extra}))
        try:
            patches.append(mc_jobs.diff(base, mc_jobs.snapshot()))
        finally:
            _restore_overrides(o)
    calls = [c for g in range(len(grid)) for c in _batch_calls(target_age, n, 0, g)]
    job = {"base": base, "patches": patches, "calls": calls}
    per = len(calls) // len(grid)

    def finish(results: List[Any]) -> Dict[str, Any]:
        curve: List[Dict[str, Any]] = []
        for g, extra in enumerate(grid):
            chunks = results[g * per:(g + 1) * per]
            runs = sum(int(c["n"]) for c in chunks)
            finals = [f for c in chunks for f in c["finals"]]
            sr_ = (sum(int(c["successes"]) for c in chunks) / runs) if runs else 0.0
            # Payoff age + interest come from the DETERMINISTIC amortisation
            # projection, not from Monte Carlo output: the schedule depends only on
            # (balance, rate, payment, extra), so it is exact and free.
            proj = _payoff_projection_for({**user_overrides, "EXTRA_MORTGAGE_PAYMENT_ANNUAL": extra},
                                          extra)
            curve.append({
                "extra": extra,
                "success_rate": sr_,
                # Binomial standard error, so the UI can say plainly which
                # differences are inside the noise instead of implying precision
                # the sample size doesn't support.
                "success_se": (sr_ * (1.0 - sr_) / n) ** 0.5,
                "median_final": float(np.median(finals)) if finals else 0.0,
                "p10_final": float(np.percentile(finals, 10)) if finals else 0.0,
                "payoff_age": proj.get("payoff_age"),
                "total_interest": proj.get("total_interest"),
                "years_saved": proj.get("years_saved_vs_scheduled"),
            })
        base_pt = next((c for c in curve if c["extra"] == 0.0), curve[0])
        for c in curve:
            c["delta_success"] = c["success_rate"] - base_pt["success_rate"]
        # Noise floor for a DIFFERENCE of two independent rates.
        base_se = base_pt.get("success_se", 0.0)
        for c in curve:
            se_diff = ((base_se ** 2) + (c.get("success_se", 0.0) ** 2)) ** 0.5
            c["delta_se"] = se_diff
            c["significant"] = abs(c["delta_success"]) > 2.0 * se_diff
        best = max(curve, key=lambda c: c["success_rate"])
        return {
            "curve": curve,
            "baseline_success": base_pt["success_rate"],
            "baseline_payoff_age": base_pt.get("payoff_age"),
            "best_extra": best["extra"] if best["extra"] != 0.0 else None,
            "best_delta": best["success_rate"] - base_pt["success_rate"],
            "helps": best["success_rate"] > base_pt["success_rate"],
            # Only claim prepayment helps if the best point clears the noise floor.
            "helps_significantly": bool(best.get("significant"))
            and best["success_rate"] > base_pt["success_rate"],
            "noise_floor_pp": 2.0 * base_se * 100.0,
            "n_simulations": n,
        }

    return Plan("mortgage", key, user_overrides, job, finish, store=store)


def run_mortgage_paydown_analysis(
    user_overrides: dict,
    n_simulations: int = 500,
    target_retirement_age: int = 55,
    extra_grid: "List[float] | None" = None,
    progress_callback=None,
) -> Dict[str, Any]:
    """Sweep EXTRA annual mortgage principal and measure the effect on success.

    Answers "is prepaying the mortgage worth it?" by re-running the plan at
    several extra-principal levels and reporting success rate, the age the loan
    is retired, and lifetime interest avoided.

    Why this is a fair test rather than a rigged one: the extra payment is
    charged as real cash (so it competes with investing the same dollars), the
    loan is amortised faster, and -- critically -- the scheduled payment STOPS
    once the balance hits zero, which is the entire benefit of prepaying. See
    the note on ``cfg.EXTRA_MORTGAGE_PAYMENT_ANNUAL``.

    The comparison is apples-to-apples: every point uses the same simulation
    count and the same retirement age, and point 0 is the untouched baseline.

    Returns
    -------
    {
      "curve": [{extra, success_rate, median_final, p10_final,
                 payoff_age, delta_success}, ...],
      "baseline_success": float,
      "baseline_payoff_age": int | None,
      "best_extra": float | None,     # grid point with the highest success
      "best_delta": float,            # its gain over baseline, in points
      "helps": bool,                  # does ANY prepayment beat baseline?
      "n_simulations": int,
    }
    """
    return execute_plan(plan_mortgage_paydown(user_overrides, n_simulations,
                                              target_retirement_age, extra_grid),
                        progress_callback)

# ---------------------------------------------------------------------------
# Roth conversion optimizer (Deep dives -> Roth conversions)
# ---------------------------------------------------------------------------
_ROTH_CACHE: Dict[str, Any] = {}
_SMALL_CACHES.append(_ROTH_CACHE)

ROTH_SWEEP_CAPS = (50_000, 100_000, 200_000)
# Chunks per setting: the unit handed to a pool or browser worker.
_ROTH_CHUNKS = 4


def _paired_se(a: str, b: str) -> float:
    """Standard error of success(a) - success(b) over the same paths (common
    random numbers): from the per-path differences, skipping paths that raised."""
    d = [int(x) - int(y) for x, y in zip(a, b) if x != "-" and y != "-"]
    if len(d) < 2:
        return 0.0
    return float(np.std(d, ddof=1) / np.sqrt(len(d)))


def plan_roth_sweep(user_overrides: dict, n_simulations: int = 1000,
                    target_retirement_age: int = 55) -> Plan:
    """Roth conversion settings side by side at the target age: no conversions,
    "fill the 12% / 22% / 24% bracket" x a yearly cap of $50K / $100K / $200K,
    and your current setting. Every setting replays the same market paths (the
    main run's seeds), so the current setting's success equals the plan's own
    at the same run count, and settings can be compared path by path."""
    from utils import roth_brackets as rb
    key = (_hashable(user_overrides), int(n_simulations), int(target_retirement_age))
    hit = _small_cache_lookup(_ROTH_CACHE, "roth_sweep", key)
    if hit is not None:
        return Plan("roth", key, user_overrides, result=hit)
    # Same run count rule as the safe-withdrawal sweep.
    n = max(300, min(int(n_simulations), 3000))
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        ra = max(int(target_retirement_age), int(cfg.YOUR_AGE))
        status = cfg.return_status("you")
        two_returns = cfg.files_two_returns()
        rows = [{"rate": r, "target": t, "label": f"Fill the {r:.0%} bracket"}
                for r, t in rb.sweep_targets(status)]
        enabled = bool(cfg.ENABLE_ROTH_CONVERSION)
        cur_target = int(round(cfg.roth_conversion_target(status)))
        cur_cap = int(round(float(cfg.ROTH_CONVERSION_MAX_ANNUAL)))
        std_ded = int(cfg.STANDARD_DEDUCTION_BY_STATUS[status])
        base = mc_jobs.snapshot()
    finally:
        _restore_overrides(original)

    # Settings: (key, config patch). The current setting runs on the base config.
    settings = [("off", {"ENABLE_ROTH_CONVERSION": False})]
    for row in rows:
        for cap in ROTH_SWEEP_CAPS:
            settings.append((f"{row['rate']:.2f}|{cap}", {
                "ENABLE_ROTH_CONVERSION": True,
                "ROTH_CONVERSION_TARGET_BRACKET": int(row["target"]),
                "ROTH_CONVERSION_MAX_ANNUAL": int(cap)}))
    if not enabled:
        same_as = "off"
    else:
        same_as = next((k for k, p in settings[1:]
                        if p["ROTH_CONVERSION_TARGET_BRACKET"] == cur_target
                        and p["ROTH_CONVERSION_MAX_ANNUAL"] == cur_cap), None)
    if same_as is None:
        settings.append(("current", None))
    patches = [p for _k, p in settings if p is not None]
    calls, spans = [], []
    for k, p in settings:
        pi = -1 if p is None else patches.index(p)
        first = len(calls)
        start = 0
        for size in _split_count(n, _ROTH_CHUNKS):
            calls.append(["outcomes", pi, [ra, size, mc_jobs.PATH_SEED + start]])
            start += size
        spans.append((k, first, len(calls)))
    job = {"base": base, "patches": patches, "calls": calls}
    store = _small_cache_writer(_ROTH_CACHE, "roth_sweep", key)

    def finish(results: List[Any]) -> Dict[str, Any]:
        cells: Dict[str, Dict[str, Any]] = {}
        for k, a, b in spans:
            bits = "".join(r["bits"] for r in results[a:b])
            finals = [f for r in results[a:b] for f in r["finals"]]
            taxes = [t for r in results[a:b] for t in r["taxes"]]
            ran = len(bits) - bits.count("-")
            p = (bits.count("1") / ran) if ran else 0.0
            patch = dict(settings)[k] or {}
            cells[k] = {
                "key": k, "bits": bits, "n": ran, "errors": bits.count("-"),
                "success": p, "se": float(np.sqrt(p * (1 - p) / ran)) if ran else 0.0,
                "median_final": float(np.median(finals)) if finals else 0.0,
                "p10_final": float(np.percentile(finals, 10)) if finals else 0.0,
                "median_taxes": float(np.median(taxes)) if taxes else 0.0,
                "enabled": bool(patch.get("ENABLE_ROTH_CONVERSION", enabled)),
                "target": patch.get("ROTH_CONVERSION_TARGET_BRACKET",
                                    None if k == "off" else cur_target),
                "cap": patch.get("ROTH_CONVERSION_MAX_ANNUAL", None if k == "off" else cur_cap),
            }
        # Best of the offered settings (not "current"): highest success, then
        # the larger median ending balance.
        offered = [c for k, c in cells.items() if k != "current"]
        best = max(offered, key=lambda c: (c["success"], c["median_final"]))
        for c in cells.values():
            c["diff_se"] = _paired_se(best["bits"], c["bits"])
            gap = best["success"] - c["success"]
            # Within noise: inside 2 paired standard errors of the best (or no
            # path differs at all).
            c["within_noise"] = c is not best and gap <= 2.0 * c["diff_se"] + 1e-12
        for c in cells.values():
            c.pop("bits")
        return {
            "cells": cells, "rows": rows, "caps": list(ROTH_SWEEP_CAPS),
            "best_key": best["key"], "current_key": same_as or "current",
            "current_enabled": enabled, "current_target": cur_target, "current_cap": cur_cap,
            "n_simulations": n, "retirement_age": ra, "status": status,
            "standard_deduction": std_ded, "two_returns": bool(two_returns),
        }

    return Plan("roth", key, user_overrides, job, finish, store=store)


def run_roth_sweep(user_overrides: dict, n_simulations: int = 1000,
                   target_retirement_age: int = 55, progress_callback=None) -> Dict[str, Any]:
    """Run ``plan_roth_sweep`` on the server."""
    return execute_plan(plan_roth_sweep(user_overrides, n_simulations, target_retirement_age),
                        progress_callback)


# ---------------------------------------------------------------------------
# Historical replay (Deep dives -> Stress tests)
# ---------------------------------------------------------------------------
_BACKTEST_CACHE: Dict[str, Any] = {}
_SMALL_CACHES.append(_BACKTEST_CACHE)
# Fewest start years worth showing; below it the range widens past the data.
BACKTEST_MIN_YEARS = 10
_BACKTEST_CHUNKS = 4


def backtest_start_years(retirement_age: int) -> Tuple[List[int], bool]:
    """Start years for the replay (cfg already configured) and whether every
    year of every replay is inside the data.

    Preferred: the start years whose whole plan -- working years before and
    retirement years after -- falls in 1926-2025. A very long plan leaves fewer
    than BACKTEST_MIN_YEARS of those; then the range runs from 1926 instead,
    and the years outside the data use the expected return
    (account_simulation.historical_replay_return)."""
    first, last = sim.HISTORICAL_FIRST_YEAR, sim.HISTORICAL_LAST_YEAR
    ra = max(int(retirement_age), int(cfg.YOUR_AGE))
    working = ra - int(cfg.YOUR_AGE)
    retired = int(cfg.plan_end_age()) - ra
    lo, hi = first + working, last - retired + 1
    if hi - lo + 1 >= BACKTEST_MIN_YEARS:
        return list(range(lo, hi + 1)), True
    hi = min(last, max(hi, first + BACKTEST_MIN_YEARS - 1))
    return list(range(first, hi + 1)), False


def plan_historical_backtest(user_overrides: dict, target_retirement_age: int = 55) -> Plan:
    """The plan replayed through real market history, retiring at the target
    age in each start year (``backtest_start_years``). Deterministic, so it
    doesn't depend on the simulation count."""
    key = (_hashable(user_overrides), int(target_retirement_age))
    hit = _small_cache_lookup(_BACKTEST_CACHE, "backtest", key)
    if hit is not None:
        return Plan("backtest", key, user_overrides, result=hit)
    original = _apply_overrides(build_config_overrides(user_overrides))
    try:
        ra = max(int(target_retirement_age), int(cfg.YOUR_AGE))
        years, full = backtest_start_years(ra)
        working = ra - int(cfg.YOUR_AGE)
        plan_end = int(cfg.plan_end_age())
        base = mc_jobs.snapshot()
    finally:
        _restore_overrides(original)
    chunks, start = [], 0
    for size in _split_count(len(years), _BACKTEST_CHUNKS):
        chunks.append(years[start:start + size])
        start += size
    calls = [["replay", -1, [ra, c, mc_jobs.PATH_SEED]] for c in chunks]
    job = {"base": base, "patches": [], "calls": calls}

    def finish(results: List[Any]) -> Dict[str, Any]:
        runs = sorted((r for chunk in results for r in chunk if "error" not in r),
                      key=lambda r: r["year"])
        return {
            "runs": runs, "retirement_age": ra, "working_years": working,
            "plan_end_age": plan_end, "full_data": bool(full),
            "data_first": sim.HISTORICAL_FIRST_YEAR, "data_last": sim.HISTORICAL_LAST_YEAR,
            "errors": sum(1 for chunk in results for r in chunk if "error" in r),
        }

    return Plan("backtest", key, user_overrides, job, finish,
                store=_small_cache_writer(_BACKTEST_CACHE, "backtest", key))


def run_historical_backtest(user_overrides: dict, target_retirement_age: int = 55,
                            progress_callback=None) -> Dict[str, Any]:
    """Run ``plan_historical_backtest`` on the server."""
    return execute_plan(plan_historical_backtest(user_overrides, target_retirement_age),
                        progress_callback)
