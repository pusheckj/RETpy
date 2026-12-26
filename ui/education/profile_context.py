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
    # YOUR/PARTNER_OTHER_INCOME stops at retirement in the engine, so it
    # is deliberately not seeded as recurring retirement income.
    discretionary = _num(overrides, "SPEND_DISCRETIONARY_MONTHLY")
    if discretionary:
        out["discretionary_annual"] = discretionary * 12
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
    accounts = account_rows(snap["overrides"])
    if accounts:
        seed["accounts"] = accounts
    return seed or None


# Override key -> (display name, exercise account kind).
_ACCOUNT_ROWS = (
    ("YOUR_CASH", "Your cash", "savings"),
    ("PARTNER_CASH", "Partner cash", "savings"),
    ("YOUR_401K", "Your 401(k)", "401k"),
    ("PARTNER_401K", "Partner 401(k)", "401k"),
    ("YOUR_TRADITIONAL_IRA", "Your traditional IRA", "traditional_ira"),
    ("PARTNER_TRADITIONAL_IRA", "Partner traditional IRA", "traditional_ira"),
    ("YOUR_ROTH_IRA", "Your Roth IRA", "roth_ira"),
    ("PARTNER_ROTH_IRA", "Partner Roth IRA", "roth_ira"),
    ("YOUR_ROTH_401K", "Your Roth 401(k)", "roth_401k"),
    ("PARTNER_ROTH_401K", "Partner Roth 401(k)", "roth_401k"),
    ("YOUR_BROKERAGE", "Your brokerage", "brokerage"),
    ("PARTNER_BROKERAGE", "Partner brokerage", "brokerage"),
    ("YOUR_HSA", "Your HSA", "hsa"),
    ("PARTNER_HSA", "Partner HSA", "hsa"),
    ("HOME_VALUE", "Home", "home"),
)


def account_rows(overrides: Mapping) -> list[dict]:
    """Entered account balances as exercise rows (nonzero only, copied)."""
    rows = []
    for key, name, kind in _ACCOUNT_ROWS:
        value = _num(overrides, key)
        if value:
            rows.append({"name": name, "kind": kind, "balance": float(value)})
    return rows


def exercise_defaults(session_state) -> dict | None:
    """Starting values for lesson exercises/diagrams from entered data.

    Planner overrides first; Money check-up answers fill gaps (cash and
    spending) when the planner has none. Returns None when hide-amounts
    is on (editable widgets would expose raw values) or nothing was
    entered, so callers keep the generic example. Never mutates state.
    """
    snap = snapshot(session_state)
    if snap["hide_amounts"]:
        return None
    seed = sandbox_seed(session_state) or {}
    f = facts(snap["overrides"])
    # Check-up fallback: only when it differs from the fictional example.
    try:
        simple = session_state.get("simple_inputs") or {}
    except Exception:
        simple = {}
    if isinstance(simple, Mapping) and simple:
        cash = _num(simple, "cash_savings")
        monthly = (_num(simple, "needs_monthly") or 0) + (_num(simple, "wants_monthly") or 0)
        entered = (cash not in (None, 3500.0) or monthly not in (0, 3300.0))
        if entered:
            if cash and "cash" not in f:
                f["cash"] = cash
                seed.setdefault("accounts", [{"name": "Cash savings",
                                              "kind": "savings",
                                              "balance": float(cash)}])
                seed.setdefault("starting_balance", float(cash))
            if monthly and "annual_spending" not in f:
                f["annual_spending"] = monthly * 12
                seed.setdefault("annual_spending", monthly * 12)
                seed.setdefault("annual_expenses", monthly * 12)
                wants = _num(simple, "wants_monthly")
                if wants and "discretionary_annual" not in f:
                    f["discretionary_annual"] = wants * 12
    if not seed and not f:
        return None
    # Aliases matching content experiment field names (percent = 0-100).
    aliases = {
        "traditional_balance": f.get("traditional"),
        "roth_balance": f.get("roth"),
        "brokerage_balance": f.get("brokerage"),
        "cash_savings": f.get("cash"),
        "savings_balance": f.get("cash"),
        "home_value": f.get("home_value"),
        "total_debts": f.get("mortgage"),
        "investable_assets": f.get("investable"),
        "portfolio_value": f.get("investable"),
        "essential_spending": f.get("annual_spending"),
        "guaranteed_income": (f.get("social_security_annual", 0)
                              + f.get("pension_annual", 0)) or None,
        "monthly_gap": (f["income_gap"] / 12) if f.get("income_gap") else None,
        "initial_withdrawal": f.get("income_gap"),
        "first_year_withdrawal": f.get("income_gap"),
        "horizon_years": f.get("planning_horizon_years"),
        "years": f.get("planning_horizon_years"),
    }
    for key, value in aliases.items():
        if value:
            seed.setdefault(key, float(value))
    if f.get("stock_allocation") is not None:
        seed["stock_share"] = seed["stock_target"] = round(
            min(1.0, max(0.0, f["stock_allocation"])) * 100)
    if f.get("inflation") is not None:
        seed["inflation_rate"] = round(f["inflation"] * 100, 2)
    if f.get("investable") and not seed.get("annual_withdrawal"):
        seed["annual_withdrawal"] = round(f["investable"] * 0.04)
    seed["_facts"] = f
    return seed


_SEEDED_WIDGETS_KEY = "_education_seeded_widgets"


def sync_seeded_widget(session_state, key, default):
    """Reseed a lesson widget when the entered profile arrives/changes.

    Streamlit keeps a keyed widget's first value for the whole session and
    ignores later ``value=`` defaults, so a lesson opened before a profile
    was loaded (or before planner values were entered) stayed on the
    generic example forever. Track the last value we seeded per key: if
    the widget still holds it, the visitor never edited it, so follow the
    new seed; if it differs, they edited it and their value wins.
    Call before creating the widget. Returns the value to pass as default.
    """
    try:
        seeded = session_state.get(_SEEDED_WIDGETS_KEY)
        if not isinstance(seeded, dict):
            seeded = {}
            session_state[_SEEDED_WIDGETS_KEY] = seeded
        if key in session_state and key in seeded \
                and session_state[key] != seeded[key]:
            return session_state[key]  # visitor's own edit; keep it
        session_state[key] = default
        seeded[key] = default
    except Exception:
        pass
    return default
