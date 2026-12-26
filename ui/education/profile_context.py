"""Read-only profile context for Education Mode "connect" steps.

Lessons may show the user's own numbers, never change them: this module
deep-copies ``user_overrides`` out of session state, derives display facts,
and formats them. When hide-amounts is on, money is emitted only as
"$•••" (the page-wide privacy hook would mask "$…" anyway; not emitting
the raw value at all is the stronger guarantee). With no profile values
present, callers fall back to the lesson's generic prompt.
"""
from __future__ import annotations

from education.md import esc

import copy
from collections.abc import Mapping

MASK = "$•••"

# Override keys summed per account type (both partners).
_BALANCE_KEYS = {
    "traditional": ("YOUR_401K", "YOUR_TRADITIONAL_IRA",
                    "PARTNER_401K", "PARTNER_TRADITIONAL_IRA"),
    "roth": ("YOUR_ROTH_IRA", "YOUR_ROTH_401K",
             "PARTNER_ROTH_IRA", "PARTNER_ROTH_401K"),
    "brokerage": ("YOUR_BROKERAGE", "PARTNER_BROKERAGE"),
    "cash": ("YOUR_CASH", "PARTNER_CASH"),
    "hsa": ("YOUR_HSA", "PARTNER_HSA"),
}


def snapshot(session_state) -> dict:
    """{'overrides': deep copy, 'hide_amounts': bool}; never mutates state."""
    try:
        overrides = session_state.get("user_overrides") or {}
        hide = session_state.get("hide_amounts") is True
    except Exception:
        return {"overrides": {}, "hide_amounts": False}
    if not isinstance(overrides, Mapping):
        overrides = {}
    return {"overrides": copy.deepcopy(dict(overrides)), "hide_amounts": hide}


def _num(overrides, *keys):
    """Sum numeric override values; None when none of the keys is present."""
    total, seen = 0.0, False
    for key in keys:
        value = overrides.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            total += float(value)
            seen = True
    return total if seen else None


def facts(overrides: Mapping) -> dict:
    """Display facts derived from overrides; missing inputs stay absent."""
    out = {}
    for name, keys in _BALANCE_KEYS.items():
        value = _num(overrides, *keys)
        if value is not None:
            out[name] = value
    balances = [out[k] for k in _BALANCE_KEYS if k in out]
    if balances:
        out["investable"] = sum(balances)
    for name, key in (("home_value", "HOME_VALUE"),
                      ("mortgage", "MORTGAGE_BALANCE"),
                      ("healthcare", "HEALTHCARE_INCREASE_ANNUAL")):
        value = _num(overrides, key)
        if value is not None:
            out[name] = value
    ss = _num(overrides, "YOUR_SS_MONTHLY_FRA", "PARTNER_SS_MONTHLY_FRA")
    if ss is not None and overrides.get("INCLUDE_SOCIAL_SECURITY", True):
        out["social_security_annual"] = ss * 12
    pension = _num(overrides, "YOUR_PENSION_MONTHLY", "PARTNER_PENSION_MONTHLY")
    if pension:
        out["pension_annual"] = pension * 12
        cola = _num(overrides, "YOUR_PENSION_COLA_PCT", "PARTNER_PENSION_COLA_PCT")
        if cola is not None:
            out["pension_cola_pct"] = cola
    spending = _num(overrides, "CURRENT_ANNUAL_EXPENSES",
                    "RETIREMENT_ANNUAL_EXPENSES")
    if spending is None:
        monthly = _num(overrides, "YOUR_OTHER_MONTHLY", "PARTNER_OTHER_MONTHLY",
                       "MORTGAGE_MONTHLY", "UTILITIES_MONTHLY", "SPEND_RENT_MONTHLY")
        spending = monthly * 12 if monthly else None
    if spending:
        out["annual_spending"] = spending
    if "annual_spending" in out:
        guaranteed = out.get("social_security_annual", 0) + out.get("pension_annual", 0)
        out["income_gap"] = max(0.0, out["annual_spending"] - guaranteed)
        if out.get("investable"):
            out["withdrawal_rate"] = out["income_gap"] / out["investable"]
    for name, key in (("stock_allocation", "STOCK_ALLOCATION"),
                      ("bond_allocation", "BOND_ALLOCATION"),
                      ("inflation", "EXPECTED_INFLATION"),
                      ("stock_return", "EXPECTED_STOCK_RETURN"),
                      ("bond_return", "EXPECTED_BOND_RETURN")):
        value = _num(overrides, key)
        if value is not None:
            out[name] = value
    age, until = _num(overrides, "YOUR_AGE"), _num(overrides, "PLAN_UNTIL_AGE")
    if age is not None:
        year = _num(overrides, "CURRENT_YEAR")
        if year:
            out["birth_year"] = int(year - age)
    if age is not None and until is not None and until > age:
        out["planning_horizon_years"] = int(until - age)
    return out


def _money(value, hide):
    return MASK if hide else f"${value:,.0f}"


# profile_concept keyword -> (fact key, label, kind)
_CONCEPTS = [
    ("traditional", "traditional", "Traditional (pre-tax) accounts", "money"),
    ("roth", "roth", "Roth accounts", "money"),
    ("brokerage", "brokerage", "Taxable brokerage", "money"),
    ("taxable", "brokerage", "Taxable brokerage", "money"),
    ("cash", "cash", "Cash savings", "money"),
    ("home value", "home_value", "Home value", "money"),
    ("mortgage", "mortgage", "Mortgage balance", "money"),
    ("social security", "social_security_annual", "Social Security (per year, at full retirement age)", "money"),
    ("pension cola", "pension_cola_pct", "Pension COLA", "pct"),
    ("pension", "pension_annual", "Pension income (per year)", "money"),
    ("guaranteed income", None, "Guaranteed income (Social Security + pension, per year)", "guaranteed"),
    ("essential spending", "annual_spending", "Annual spending in your plan", "money"),
    ("discretionary", "annual_spending", "Annual spending in your plan", "money"),
    ("annual spending", "annual_spending", "Annual spending in your plan", "money"),
    ("monthly spending", "annual_spending", "Annual spending in your plan", "money"),
    ("healthcare", "healthcare", "Extra healthcare cost in your plan (per year)", "money"),
    ("housing", "mortgage", "Mortgage balance", "money"),
    ("stock allocation", "stock_allocation", "Stock allocation", "pct"),
    ("bond allocation", "bond_allocation", "Bond allocation", "pct"),
    ("allocation", "stock_allocation", "Stock allocation", "pct"),
    ("inflation assumption", "inflation", "Inflation assumption", "pct"),
    ("expected returns", "stock_return", "Expected stock return", "pct"),
    ("planning horizon", "planning_horizon_years", "Planning horizon", "years"),
    ("birth year", "birth_year", "Birth year (from your age in the plan)", "plain"),
    ("withdrawal rate", "withdrawal_rate", "Withdrawal rate implied by your income gap", "pct"),
    ("required annual withdrawal", "income_gap", "Annual amount your portfolio must cover", "money"),
    ("annual withdrawal", "income_gap", "Annual amount your portfolio must cover", "money"),
    ("investable", "investable", "Investable assets", "money"),
    ("portfolio balance", "investable", "Investable assets", "money"),
    ("account balances", "investable", "Investable assets", "money"),
    ("balances by account", "investable", "Investable assets", "money"),
]


def connect_lines(lesson: dict, snap: dict) -> list[str]:
    """Personalized lines for a lesson's connect step; [] -> use fallback."""
    connect = lesson.get("connect") or {}
    concepts = connect.get("profile_concepts") or []
    derived = facts(snap.get("overrides") or {})
    if not derived:
        return []
    hide = bool(snap.get("hide_amounts"))
    lines, used = [], set()
    for concept in concepts:
        text = str(concept).lower()
        for keyword, key, label, kind in _CONCEPTS:
            if keyword not in text or label in used:
                continue
            if kind == "guaranteed":
                value = derived.get("social_security_annual", 0) + derived.get("pension_annual", 0)
                if not value:
                    continue
                shown = _money(value, hide)
            elif key not in derived:
                continue
            elif kind == "money":
                shown = _money(derived[key], hide)
            elif kind == "pct":
                shown = f"{derived[key]:.1%}"
            elif kind == "years":
                shown = f"{derived[key]} years"
            else:
                shown = str(derived[key])
            lines.append(f"- **{label}:** {shown}")
            used.add(label)
            break
    return lines


def render_connect(st, lesson: dict) -> None:
    """Connect step: prompt, your numbers when available, else fallback."""
    connect = lesson.get("connect") or {}
    if connect.get("prompt"):
        st.markdown(esc(connect["prompt"]))
    lines = connect_lines(lesson, snapshot(st.session_state))
    if lines:
        st.markdown("**From your saved plan** (read-only; lessons never change it):")
        st.markdown(esc("\n".join(lines)))
    elif connect.get("fallback"):
        st.markdown(esc(connect["fallback"]))


def sandbox_seed(session_state) -> dict | None:
    """Seed dict for the practice sandbox from the profile, or None.

    Read-only (deep-copied snapshot); returns None when hide-amounts is on
    (the sandbox shows editable numbers, so real values must not seed it)
    or when no profile values are present.
    """
    snap = snapshot(session_state)
    if snap["hide_amounts"] or not snap["overrides"]:
        return None
    f = facts(snap["overrides"])
    seed = {}
    if f.get("annual_spending"):
        seed["annual_spending"] = seed["annual_expenses"] = f["annual_spending"]
    if f.get("social_security_annual"):
        seed["social_security"] = f["social_security_annual"]
    if f.get("pension_annual"):
        seed["pension"] = f["pension_annual"]
    if f.get("investable"):
        seed["starting_balance"] = f["investable"]
    if f.get("income_gap"):
        seed["annual_withdrawal"] = f["income_gap"]
    if f.get("stock_allocation") is not None:
        seed["stock_alloc"] = min(1.0, max(0.0, float(f["stock_allocation"])))
    return seed or None
