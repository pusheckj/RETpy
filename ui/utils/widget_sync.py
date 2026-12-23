"""Mapping between UI widget keys and config override keys.

When inputs are restored from a saved JSON (or a profile preset is chosen), we
need to push the restored values into the individual widget keys that Streamlit
uses for each `st.number_input` / `st.slider` / etc. Without this step, the
widgets keep displaying whatever they showed before because their own
session_state entries take precedence over the `value=` default.

``sync_widgets_from_overrides(st)`` reads ``st.session_state.user_overrides``
and writes every widget key to the corresponding value (performing unit
conversion where needed).
"""
from __future__ import annotations

import threading
from typing import Any, Dict

try:
    from utils.expense_categories import CATEGORIES
    from utils.household import household_of
    from utils.slider_input import SUFFIXES as _BOX_SUFFIXES, forget_box
    from utils.age_limits import (AGE_MIN, AGE_MAX, TARGET_MIN, TARGET_MAX,
                                  PLAN_UNTIL_MIN, PLAN_UNTIL_MAX)
    from utils.derived import LIFECYCLE_PRESETS, RETIREMENT_SPENDING_MODES, SAVINGS_MODES
except ImportError:  # pragma: no cover
    from ui.utils.expense_categories import CATEGORIES  # type: ignore
    from ui.utils.household import household_of  # type: ignore
    from ui.utils.slider_input import SUFFIXES as _BOX_SUFFIXES, forget_box  # type: ignore
    from ui.utils.age_limits import (AGE_MIN, AGE_MAX, TARGET_MIN, TARGET_MAX,  # type: ignore
                                     PLAN_UNTIL_MIN, PLAN_UNTIL_MAX)
    from ui.utils.derived import (LIFECYCLE_PRESETS, RETIREMENT_SPENDING_MODES,  # type: ignore
                                  SAVINGS_MODES)

from retirement_sim import config as cfg


# Each entry maps a widget-key (as used by the component's render()) to a
# rule for deriving the widget's value from ``user_overrides``:
#   - override_key: the key in user_overrides (or None if derived specially)
#   - cast: callable applied to the override value before storing
#   - default: value to use if the override key is absent
#
# Unit conversions are explicit. For example, YOUR_401K_MATCH_PCT is stored
# as a fraction (0.04) but the slider displays whole percent (4.0), so the
# cast multiplies by 100.


# While sync_widgets_from_overrides runs, ``_clamp`` records each value it had to move,
# so the slider can say so ("your saved 68 is below 75, so 75 is used") instead of
# changing the number without a word. Thread-local: Streamlit runs sessions on threads.
_clamped = threading.local()


def _clamp(v, lo, hi):
    """Clamp v into [lo, hi], tolerating either bound being None (unbounded)."""
    out = v
    if lo is not None and out < lo:
        out = lo
    if hi is not None and out > hi:
        out = hi
    log = getattr(_clamped, "log", None)
    if log is not None and out != v:
        log.append((v, out))
    return out


def _one_of(options):
    """Cast for a choice widget: the stored string when it is one of ``options``.
    Anything else raises, so sync leaves the widget on its own default (a profile
    from an older version, or a hand-edited file, can hold a string that no longer exists)."""
    def cast(v):
        if v not in options:
            raise ValueError(f"{v!r} is not one of the options")
        return v
    return cast


def _as_int(default: int, lo: int = None, hi: int = None):
    def cast(v):
        try:
            result = int(float(v))
        except (TypeError, ValueError):
            result = int(default)
        return _clamp(result, lo, hi)
    return cast


def _as_float(default: float, lo: float = None, hi: float = None):
    def cast(v):
        try:
            result = float(v)
        except (TypeError, ValueError):
            result = float(default)
        return _clamp(result, lo, hi)
    return cast


def _as_pct(default_pct: float, lo: float = None, hi: float = None):
    """Cast fraction 0.04 → whole percent 4.0 (clamped)."""
    def cast(v):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return _clamp(default_pct, lo, hi)
        result = float(f * 100) if f <= 1.5 else float(f)  # tolerate either form
        return _clamp(result, lo, hi)
    return cast


def _as_bps(default_bps: int, lo: int = None, hi: int = None):
    """Cast fee rate 0.0015 → 15 bps (clamped)."""
    def cast(v):
        try:
            result = int(round(float(v) * 10_000))
        except (TypeError, ValueError):
            result = default_bps
        return _clamp(result, lo, hi)
    return cast


def _as_pct_int(default_int: int, lo: int = None, hi: int = None):
    """Cast a fraction (0.80) or whole-percent (80) value to a whole-percent int."""
    def cast(v):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return _clamp(int(default_int), lo, hi)
        result = int(round(f * 100)) if f <= 1.5 else int(round(f))
        return _clamp(result, lo, hi)
    return cast


def _state_code_to_label(v):
    """Stored STATE_CHOICE (code, legacy value or state name) -> selectbox label."""
    if str(v) == "Other (use marginal rate)":     # earlier label
        v = "Other"
    try:
        from utils.state_choice import label_for
    except ImportError:  # pragma: no cover
        from ui.utils.state_choice import label_for  # type: ignore
    return label_for(v)


def _scenario_cast(v):
    s = str(v).strip().lower()
    return {
        "conservative": "Conservative",
        "historical": "Historical",
        "pessimistic": "Pessimistic",
        "forward": "Forward-looking",
    }.get(s, "Historical")


# Simple direct mappings: widget_key -> (override_key, cast)
# Values pulled from ui/components/*.py "key=..." declarations.
DIRECT_MAPPINGS: Dict[str, tuple] = {
    # account_inputs
    "ai_your_401k":       ("YOUR_401K", _as_int(10_000, 0, 100_000_000)),
    "ai_your_roth":       ("YOUR_ROTH_IRA", _as_int(3_500, 0, 100_000_000)),
    "ai_your_roth401k":   ("YOUR_ROTH_401K", _as_int(0, 0, 100_000_000)),
    "ai_your_trad":       ("YOUR_TRADITIONAL_IRA", _as_int(0, 0, 100_000_000)),
    "ai_your_hsa":        ("YOUR_HSA", _as_int(500, 0, 100_000_000)),
    "ai_your_brk":        ("YOUR_BROKERAGE", _as_int(2_500, 0, 100_000_000)),
    "ai_your_cash":       ("YOUR_CASH", _as_int(4_000, 0, 100_000_000)),
    "ai_partner_401k":    ("PARTNER_401K", _as_int(7_000, 0, 100_000_000)),
    "ai_partner_roth":    ("PARTNER_ROTH_IRA", _as_int(2_500, 0, 100_000_000)),
    "ai_partner_roth401k": ("PARTNER_ROTH_401K", _as_int(0, 0, 100_000_000)),
    "ai_partner_brk":     ("PARTNER_BROKERAGE", _as_int(1_000, 0, 100_000_000)),
    "ai_partner_cash":    ("PARTNER_CASH", _as_int(3_000, 0, 100_000_000)),
    # Cost basis amount boxes (only drawn when the basis is known; the
    # known/unknown toggles are derived below, since a None override -- the
    # unknown state -- is skipped by the direct sync).
    "ai_your_brk_basis":    ("YOUR_BROKERAGE_COST_BASIS", _as_int(0, 0, 100_000_000)),
    "ai_partner_brk_basis": ("PARTNER_BROKERAGE_COST_BASIS", _as_int(0, 0, 100_000_000)),

    # spending_inputs — category breakdown + lifecycle preset
    # (Housing is now auto-derived from mortgage/rent — no sp_housing here.)
    "sp_utilities":       ("SPEND_UTILITIES_MONTHLY", _as_int(200, 0, 50_000)),
    "sp_food":            ("SPEND_FOOD_MONTHLY", _as_int(900, 0, 50_000)),
    "sp_transport":       ("SPEND_TRANSPORT_MONTHLY", _as_int(500, 0, 50_000)),
    "sp_health":          ("SPEND_HEALTH_MONTHLY", _as_int(400, 0, 50_000)),
    "sp_discretionary":   ("SPEND_DISCRETIONARY_MONTHLY", _as_int(600, 0, 50_000)),
    "sp_other":           ("SPEND_OTHER_MONTHLY", _as_int(300, 0, 50_000)),
    "sp_lifecycle":       ("SPEND_LIFECYCLE_PRESET", _one_of(LIFECYCLE_PRESETS)),

    # savings — direct annual contribution amounts per account (both partners)
    "sr_inflation_adjust":("SAVINGS_INFLATION_ADJUST", lambda v: bool(v)),
    "sr_your_401k":       ("YOUR_401K_CONTRIBUTION", _as_int(2_700, 0, 30_000)),
    "sr_your_hsa":        ("YOUR_HSA_CONTRIBUTION", _as_int(0, 0, 10_000)),
    "sr_your_roth":       ("YOUR_BACKDOOR_ROTH", _as_int(0, 0, 10_000)),
    "sr_your_brk":        ("YOUR_BROKERAGE_CONTRIBUTION", _as_int(0, 0, 500_000)),
    "sr_partner_401k":    ("PARTNER_401K_CONTRIBUTION", _as_int(2_500, 0, 30_000)),
    "sr_partner_roth":    ("PARTNER_ROTH_CONTRIBUTION", _as_int(0, 0, 10_000)),
    "sr_partner_brk":     ("PARTNER_BROKERAGE_CONTRIBUTION", _as_int(0, 0, 500_000)),

    # ===== New sidebar sections (sec_*.py) =====

    # sec_about_you.py
    "ay_your_age":        ("YOUR_AGE", _as_int(25, AGE_MIN, AGE_MAX)),
    "ay_partner_age":     ("PARTNER_AGE", _as_int(25, 0, AGE_MAX)),
    "ay_filing":          ("FILING_STATUS", lambda v: str(v)),
    "ay_target_age":      ("TARGET_RETIREMENT_AGE", _as_int(60, TARGET_MIN, TARGET_MAX)),
    "ay_partner_target_age": ("PARTNER_RETIREMENT_AGE", _as_int(60, TARGET_MIN, TARGET_MAX)),
    "ay_plan_until":      ("PLAN_UNTIL_AGE", _as_int(90, PLAN_UNTIL_MIN, PLAN_UNTIL_MAX)),
    "ay_partner_plan_until": ("PARTNER_PLAN_UNTIL_AGE", _as_int(95, PLAN_UNTIL_MIN, PLAN_UNTIL_MAX)),

    # sec_income.py
    "si_your_base":       ("YOUR_BASE_SALARY", _as_int(70_000, 0, 10_000_000)),
    "si_your_bonus":      ("YOUR_BONUS_AMOUNT", _as_int(0, 0, 5_000_000)),
    "si_your_rsu":        ("YOUR_RSU_AMOUNT", _as_int(0, 0, 20_000_000)),
    "si_your_other":      ("YOUR_OTHER_INCOME", _as_int(0, 0, 5_000_000)),
    "si_your_growth":     ("YOUR_SALARY_GROWTH_RATE", _as_pct(2.0, 0.0, 10.0)),
    "si_partner_base":    ("PARTNER_BASE_SALARY", _as_int(42_000, 0, 10_000_000)),
    "si_partner_bonus":   ("PARTNER_BONUS_AMOUNT", _as_int(0, 0, 5_000_000)),
    "si_partner_rsu":     ("PARTNER_RSU_AMOUNT", _as_int(0, 0, 20_000_000)),
    "si_partner_other":   ("PARTNER_OTHER_INCOME", _as_int(0, 0, 5_000_000)),
    "si_partner_growth":  ("PARTNER_SALARY_GROWTH_RATE", _as_pct(2.0, 0.0, 10.0)),

    # sec_taxes.py
    "st_state":           ("STATE_CHOICE", _state_code_to_label),
    "st_marginal":        ("YOUR_MARGINAL_TAX_RATE", _as_pct(5.0, 0.0, 15.0)),

    # sec_house.py (rent or own, today's home) -- keys keep their old "se_" names
    "se_home_value":      ("HOME_VALUE", _as_int(0, 0, 100_000_000)),
    "se_mortgage_balance":("MORTGAGE_BALANCE", _as_int(0, 0, 5_000_000)),
    "se_mortgage_monthly":("MORTGAGE_MONTHLY", _as_int(0, 0, 20_000)),
    "se_mortgage_years":  ("MORTGAGE_YEARS_REMAINING", _as_int(0, 0, 40)),
    "se_mortgage_rate":   ("MORTGAGE_RATE_FOR_PAYOFF", _as_pct(6.5, 0.0, 20.0)),
    "se_rent_monthly":    ("SPEND_RENT_MONTHLY", _as_int(1_500, 0, 20_000)),
    # sec_expenses.py: the monthly spending inputs, one per expense category (incl. se_partner)
    **{c.widget: (c.key, _as_int(c.default, 0, c.max_value)) for c in CATEGORIES},
    # (the children rows, in sec_family.py, are synced by _sync_children below)
    "se_lifecycle":       ("SPEND_LIFECYCLE_PRESET", _one_of(LIFECYCLE_PRESETS)),

    # sec_debts.py: the extra payment and the payoff order (the rows: _sync_debts below)
    "debt_extra":            ("DEBT_EXTRA_MONTHLY", _as_int(0, 0, 100_000)),
    "debt_strategy":         ("DEBT_STRATEGY", lambda v: "snowball" if str(v).lower() == "snowball"
                                               else "avalanche"),

    # sec_savings.py
    "sv_mode":               ("SAVINGS_MODE", _one_of(SAVINGS_MODES)),
    "sv_inflation_adjust":   ("SAVINGS_INFLATION_ADJUST", lambda v: bool(v)),
    "sv_primary_housing":    ("PRIMARY_PAYS_HOUSING", lambda v: bool(v)),
    "sv_after_tax_401k":     ("YOUR_AFTER_TAX_401K_PCT", _as_pct(0.0, 0.0, 20.0)),
    "sv_match_pct":          ("YOUR_401K_MATCH_PCT", _as_pct(0.0, 0.0, 50.0)),
    "sv_partner_match_pct":  ("PARTNER_401K_MATCH_PCT", _as_pct(0.0, 0.0, 50.0)),
    "sv_hsa_match":          ("YOUR_HSA_MATCH", _as_int(0, 0, 10_000)),
    "sv_manual_your_401k":   ("YOUR_401K_CONTRIBUTION", _as_int(2_700, 0, 30_000)),
    "sv_manual_your_hsa":    ("YOUR_HSA_CONTRIBUTION", _as_int(0, 0, 10_000)),
    "sv_manual_your_roth":   ("YOUR_BACKDOOR_ROTH", _as_int(0, 0, 10_000)),
    "sv_manual_your_brk":    ("YOUR_BROKERAGE_CONTRIBUTION", _as_int(0, 0, 500_000)),
    "sv_manual_partner_401k":("PARTNER_401K_CONTRIBUTION", _as_int(2_500, 0, 30_000)),
    "sv_manual_partner_roth":("PARTNER_ROTH_CONTRIBUTION", _as_int(0, 0, 10_000)),
    "sv_manual_partner_brk": ("PARTNER_BROKERAGE_CONTRIBUTION", _as_int(0, 0, 500_000)),

    # sec_big_purchases.py (car, retirement vacation; drawn inside Expenses) and sec_house.py (home moves,
    # extra mortgage principal): all keep their "bp_" names. These MUST
    # be listed so a profile switch or JSON load clears them (else a big-purchase
    # plan opted into on one profile bleeds into the next).
    "bp_car_onetime_enable":   ("CAR_ONETIME_ENABLED", lambda v: bool(v)),
    "bp_car_onetime_age":      ("CAR_ONETIME_AGE", _as_int(40, 18, 100)),
    "bp_car_onetime_amount":   ("CAR_ONETIME_AMOUNT", _as_int(40_000, 0, 500_000)),
    "bp_car_recurring_enable": ("CAR_RECURRING_ENABLED", lambda v: bool(v)),
    "bp_car_recurring_start":  ("CAR_RECURRING_START_AGE", _as_int(40, 18, 100)),
    "bp_car_recurring_every":  ("CAR_RECURRING_EVERY_YEARS", _as_int(8, 1, 30)),
    "bp_car_recurring_amount": ("CAR_RECURRING_AMOUNT", _as_int(40_000, 0, 500_000)),
    # Home moves (HOME_EVENTS) are a dynamic list: their bp_ev* widgets reseed
    # from the overrides after the bp_ prefix reset below.
    # Extra mortgage principal (early payoff). Mapped so a profile switch or
    # JSON load resets the widget instead of leaving the previous plan's
    # prepayment amount stuck on the new profile.
    "bp_extra_mortgage":       ("EXTRA_MORTGAGE_PAYMENT_ANNUAL", _as_int(0, 0, 300_000)),
    "bp_vacation_enable":      ("RETIREMENT_VACATION_ENABLED", lambda v: bool(v)),
    "bp_vacation_annual":      ("RETIREMENT_VACATION_ANNUAL", _as_int(20_000, 0, 200_000)),
    "bp_vacation_until":       ("RETIREMENT_VACATION_UNTIL_AGE", _as_int(75, 50, 100)),

    # sec_retirement_goals.py
    "rg_spend_mode":      ("RETIREMENT_SPENDING_MODE", _one_of(RETIREMENT_SPENDING_MODES)),
    "rg_spend_pct":       ("RETIREMENT_SPENDING_PCT", _as_pct(80.0, 50.0, 150.0)),
    "rg_spend_abs":       ("RETIREMENT_SPENDING_ABSOLUTE", _as_int(0, 0, 1_000_000)),
    "rg_ss_include":      ("INCLUDE_SOCIAL_SECURITY", lambda v: bool(v)),
    "rg_ss_claim":        ("SS_CLAIM_AGE", _as_int(67, 62, 70)),
    "rg_partner_ss_claim": ("PARTNER_SS_CLAIM_AGE", _as_int(67, 62, 70)),
    "rg_your_fra":        ("YOUR_SS_MONTHLY_FRA", _as_int(2_000, 0, 10_000)),
    "rg_partner_fra":     ("PARTNER_SS_MONTHLY_FRA", _as_int(1_800, 0, 10_000)),
    "rg_ss_payable":      ("SS_PAYABLE_FRACTION", _as_pct(100.0, 50.0, 100.0)),
    "rg_your_pension_monthly":    ("YOUR_PENSION_MONTHLY", _as_int(0, 0, 100_000)),
    "rg_your_pension_start":      ("YOUR_PENSION_START_AGE", _as_int(65, 40, 80)),
    "rg_your_pension_cola":       ("YOUR_PENSION_COLA_PCT", _as_pct(0.0, 0.0, 6.0)),
    "rg_your_pension_taxable":    ("YOUR_PENSION_TAXABLE_PCT", _as_pct(100.0, 0.0, 100.0)),
    "rg_your_pension_survivor":   ("YOUR_PENSION_SURVIVOR_PCT", _as_pct(50.0, 0.0, 100.0)),
    "rg_partner_pension_monthly": ("PARTNER_PENSION_MONTHLY", _as_int(0, 0, 100_000)),
    "rg_partner_pension_start":   ("PARTNER_PENSION_START_AGE", _as_int(65, 40, 80)),
    "rg_partner_pension_cola":    ("PARTNER_PENSION_COLA_PCT", _as_pct(0.0, 0.0, 6.0)),
    "rg_partner_pension_taxable": ("PARTNER_PENSION_TAXABLE_PCT", _as_pct(100.0, 0.0, 100.0)),
    "rg_partner_pension_survivor": ("PARTNER_PENSION_SURVIVOR_PCT", _as_pct(50.0, 0.0, 100.0)),
    "rg_target_success":  ("TARGET_SUCCESS_RATE", _as_pct_int(80, 70, 95)),
    # Retirement lifestyle (go-go extra and later-years drop). An unset extra
    # (None) is skipped here and the widget follows household size.
    "rg_leisure_amount":  ("EARLY_RETIREMENT_LEISURE_INCREASE", _as_int(10_000, 0, 200_000)),
    "rg_leisure_until":   ("EARLY_RETIREMENT_LEISURE_UNTIL_AGE", _as_int(70, 40, 100)),
    "rg_late_pct":        ("LATE_RETIREMENT_LEISURE_DECREASE", _as_pct_int(15, 0, 50)),
    "rg_late_from":       ("LATE_RETIREMENT_START_AGE", _as_int(75, 50, 100)),

    # sec_assumptions.py
    "sa_scenario":        ("ACTIVE_RETURN_SCENARIO", _scenario_cast),
    "sa_stock_alloc":     ("STOCK_ALLOCATION", _as_pct(80.0, 0.0, 100.0)),
    "sa_inflation":       ("EXPECTED_INFLATION", _as_pct(2.75, 0.0, 10.0)),
    "sa_fee_bps":         ("INVESTMENT_FEE_RATE", _as_bps(15, 0, 200)),
    "sa_glide_enable":    ("GLIDE_PATH_ENABLED", lambda v: bool(v)),
    "sa_glide_shape":     ("GLIDE_PATH_SHAPE", lambda v: "Bond tent" if str(v) == "tent" else "Ease into bonds"),
    "sa_glide_start":     ("GLIDE_PATH_START_STOCK_PCT", _as_pct(cfg.GLIDE_PATH_START_STOCK_PCT * 100, 30.0, 100.0)),
    "sa_glide_end":       ("GLIDE_PATH_END_STOCK_PCT", _as_pct(cfg.GLIDE_PATH_END_STOCK_PCT * 100, 20.0, 100.0)),
    "sa_tent_years":      ("GLIDE_PATH_TENT_RISE_YEARS", _as_int(10, 3, 25)),
    "sa_roth_enable":     ("ENABLE_ROTH_CONVERSION", lambda v: bool(v)),
    "sa_roth_target":     ("ROTH_CONVERSION_TARGET_BRACKET", _as_int(100_800, 0, 750_000)),
    "sa_roth_max":        ("ROTH_CONVERSION_MAX_ANNUAL", _as_int(100_000, 0, 500_000)),
    "sa_roth_stop":       ("ROTH_CONVERSION_STOP_AGE", _as_int(67, 50, 80)),
    "sa_dyn_enable":      ("DYNAMIC_SPENDING_ENABLED", lambda v: bool(v)),
    "sa_ret_spend":       ("RETURN_BASED_SPENDING_ENABLED", lambda v: bool(v)),
    "sa_aca":             ("ACA_ENABLED", lambda v: bool(v)),
    "sa_aca_benchmark":   ("ACA_BENCHMARK_MONTHLY_AT_40", _as_int(625, 0, 5_000)),
    "sa_aca_child":       ("ACA_CHILD_MONTHLY", _as_int(390, 0, 3_000)),
    # Healthcare by area (utils/health_area.py): the plan type bought. The area itself has no box
    # (a ZIP is never kept); it shows as a caption, and sa_health_zip / sa_health_msg are cleared above.
    "sa_health_plan":     ("HEALTH_PLAN", lambda v: "Lowest-cost Bronze" if str(v).lower() == "bronze"
                           else "Benchmark Silver"),
    # Long-term care widgets live in sec_retirement_goals (rg_ltc_*). The
    # probability is stored as a fraction (0-1) but the slider shows a percent.
    "rg_ltc_enabled":     ("LTC_ENABLED", lambda v: bool(v)),
    "rg_ltc_start":       ("LTC_START_AGE", _as_int(83, 70, 95)),
    "rg_ltc_cost":        ("LTC_ANNUAL_COST", _as_int(120_000, 0, 1_000_000)),
    "rg_ltc_prob":        ("LTC_PROBABILITY", lambda v: max(0, min(100, int(round(float(v) * 100))))),
}


def _sync_children(st, overrides: dict) -> None:
    """The Family section's children rows (components/sec_family.py): the
    count, then each child's inputs, clamped to the widgets' ranges."""
    kids = cfg.children_in(overrides)[:6]
    ss = st.session_state
    ss["se_kids_n"] = len(kids)
    for key in ("se_kid_area", "se_kid_area_spend", "sb_income"):   # redrawn from BENCH_AREA / BENCH_INCOME_GROUP
        ss.pop(key, None)
    for i, kid in enumerate(kids):
        p, yub = f"se_kid{i}_", int(kid["years_until_birth"])
        ss[p + "born"] = yub <= 0
        ss[p + "age" if yub <= 0 else p + "in"] = _clamp(abs(yub), 0 if yub <= 0 else 1, 30)
        ss[p + "leaves"] = _as_int(18, 16, 30)(kid["leaves_home_age"])
        ss[p + "cost"] = _as_int(0, 0, 10_000)(kid["monthly_cost"])
        ss[p + "care"] = _as_int(0, 0, 10_000)(kid["childcare_monthly"])
        ss[p + "college"] = _clamp(int(round(100 * float(kid["college_funding_pct"]))), 0, 100)
    funded = [k for k in kids if k["college_funding_pct"] > 0]
    if funded:
        ss["se_kid_college_cost"] = _as_int(40_000, 0, 200_000)(funded[0]["college_annual_cost"])
        ss["se_kid_college_years"] = _as_int(4, 1, 8)(funded[0]["college_years"])


def _sync_debts(st, overrides: dict) -> None:
    """The Debts section's rows (components/sec_debts.py): rewritten from
    DEBTS, and the keys of rows past the end dropped. No DEBTS: no rows."""
    try:
        from utils.debt_view import seed_rows
    except ImportError:  # pragma: no cover
        from ui.utils.debt_view import seed_rows  # type: ignore
    seed_rows(st.session_state, overrides.get("DEBTS") or [], force=True)


def _derive_rent_own(overrides: dict) -> str:
    # Owning = a home value OR a mortgage payment, as cfg.is_renter() decides: a
    # payment with no home value is still a housing cost and must not be dropped.
    try:
        owns = (int(overrides.get("HOME_VALUE", 0) or 0) > 0
                or int(overrides.get("MORTGAGE_MONTHLY", 0) or 0) > 0)
    except (TypeError, ValueError):
        return "Renting"
    return "Own home" if owns else "Renting"


def _derive_scenario(overrides: dict) -> str:
    scen = overrides.get("ACTIVE_RETURN_SCENARIO", "historical")
    scen = str(scen).strip().lower()
    mapping = {
        "conservative": "Conservative",
        "historical": "Historical",
        "pessimistic": "Pessimistic",
        "forward": "Forward-looking",
    }
    return mapping.get(scen, "Historical")


def _derive_spending_guardrail_trigger(overrides: dict) -> float:
    """SPENDING_GUARDRAILS['floor_trigger'] is a fraction (0.70) → slider shows 70.0."""
    g = overrides.get("SPENDING_GUARDRAILS")
    if isinstance(g, dict):
        ft = g.get("floor_trigger", 0.70)
    else:
        ft = 0.70
    try:
        ft = float(ft)
    except (TypeError, ValueError):
        ft = 0.70
    return float(ft * 100) if ft <= 1.5 else float(ft)


def _derive_spending_guardrail_reduction(overrides: dict) -> float:
    g = overrides.get("SPENDING_GUARDRAILS")
    if isinstance(g, dict):
        fr = g.get("floor_reduction", 0.15)
    else:
        fr = 0.15
    try:
        fr = float(fr)
    except (TypeError, ValueError):
        fr = 0.15
    return float(fr * 100) if fr <= 1.5 else float(fr)


def _derive_hc_early(overrides: dict) -> int:
    hc = overrides.get("HEALTHCARE_COSTS_BY_AGE")
    if isinstance(hc, dict):
        v = hc.get("early_retirement", 24_000)
    else:
        v = 24_000
    try:
        return int(v)
    except (TypeError, ValueError):
        return 24_000


# Widget keys whose values depend on one or more overrides and require
# custom derivation logic (marital status, kids, rent/own, etc.)
DERIVED_MAPPINGS: Dict[str, Any] = {
    "ay_household": household_of,
    "ai_your_brk_basis_known": lambda ov: ov.get("YOUR_BROKERAGE_COST_BASIS") is not None,
    "ai_partner_brk_basis_known": lambda ov: ov.get("PARTNER_BROKERAGE_COST_BASIS") is not None,
    "hi_rent_own": _derive_rent_own,
    "ri_scenario": _derive_scenario,
    "si_floor_trigger":   _derive_spending_guardrail_trigger,
    "si_floor_reduction": _derive_spending_guardrail_reduction,
    "si_hc_early":        _derive_hc_early,
    # New sec_*.py derived widgets
    "se_rent_own": _derive_rent_own,
}


# Radio/selectbox widgets use the option's full label as their session-state
# value (not its index). This map keeps the profile-picker consistent:
# widget_key "profile_selectbox" -> st.session_state["profile"] passthrough.


# Widget keys that hold user input but are NOT in DIRECT_MAPPINGS /
# DERIVED_MAPPINGS, so `sync_widgets_from_overrides` can't repopulate them.
# They must still be cleared when the user switches to a different set of
# inputs, or they stay "sticky" to the previous profile's values.
#
#   si_comp_editor      the compensation st.data_editor. Once touched it owns
#                       its own session_state and is written straight back into
#                       YOUR_COMPENSATION_BY_AGE on every rerun -- i.e. a stale
#                       one silently feeds the OLD profile's income to the sim.
#   si_comp_customized  the "user edited the comp table" flag. Must be cleared
#                       WITH the editor, otherwise the new profile's table is
#                       treated as hand-customized and never re-derives from
#                       that profile's own base/bonus/RSU inputs.
#   le_age              life-expectancy card's age (seeded from YOUR_AGE).
_EXTRA_INPUT_KEYS = ("si_comp_editor", "si_comp_customized", "le_age", "ay_partner_later", "_sync_notes",
                     "_guard_notes")

# Prefixes for widget families that are NOT (fully) enumerated above: either
# dynamically keyed (count varies at runtime) or whole sections whose widgets
# write straight back into ``user_overrides`` on every rerun. Clearing by prefix
# means a newly added widget inside one of these sections is covered by default
# instead of silently becoming sticky across a profile / JSON switch.
#
#   sv_pct_   sec_savings' per-account percentage sliders (dynamic count).
#   ea_       sec_early_access (drawn at the end of Retirement: Rule of 55 / 72(t) / Roth ladder / Coast FIRE).
#             Every one of these is pushed to cfg via set_override each rerun,
#             so a stale toggle re-enables a strategy the loaded plan disabled.
#   bp_       sec_big_purchases (inside Expenses) and sec_house. The home-moves list (bp_ev<i>_*, one set per
#             move) and the escrow % are not in DIRECT_MAPPINGS and are written
#             back into HOME_EVENTS / NEW_HOME_ESCROW_PCT every rerun, so stale
#             ones would silently rewrite the loaded profile's moves.
#   wifc_     the what-if levers (plus the cached ``wifc_result`` plot data,
#             which is stale the moment the inputs change).
#   le_       life-expectancy card inputs (age / sex / conditions).
#   se_kid    the Family section's children rows (one set per child).
#   ms_       Freedom milestones: the rate / part-time inputs, the place editor and the
#             stored "Confirm with simulation" checks (ms_res_*), all of which belong to
#             the profile that was just replaced. The places themselves live in
#             user_overrides["MS_PLACES"] and load with the profile.
#   debt_     the Debts section (one set of row widgets per debt, plus the extra payment
#             and payoff order) and the Debt payoff tile's "pay more" amount.
#   sb_       the Spending tab's benchmark income group (saved as BENCH_INCOME_GROUP).
#   sa_health_  healthcare by area: the ZIP box (never kept past a profile switch), its message,
#             the plan type and the buttons.
#   assume_   the Assumptions presets: the Undo snapshot (assume_last) belongs to the plan
#             it was taken on, so a profile switch or JSON load must drop it.
_EXTRA_INPUT_PREFIXES = ("sv_pct_", "ea_", "bp_", "wifc_", "le_", "se_kid", "ms_", "debt_", "assume_", "sb_",
                         "sa_health_")


def _is_input_widget_key(key) -> bool:
    """True for a key that ``reset_input_widget_state`` clears."""
    return isinstance(key, str) and (key in DIRECT_MAPPINGS or key in DERIVED_MAPPINGS
                                     or key in _EXTRA_INPUT_KEYS
                                     or key.startswith(_EXTRA_INPUT_PREFIXES) or key.endswith(_BOX_SUFFIXES))


def reset_input_widget_state(st) -> None:
    """Clear every input-widget key so a new set of overrides can repopulate.

    Used by BOTH ways of switching inputs -- the profile dropdown and the
    Save/Load JSON upload. They previously cleared *different* key sets, so a
    JSON load left widgets (notably the compensation editor) holding the
    previous profile's values.
    """
    for key in set(DIRECT_MAPPINGS) | set(DERIVED_MAPPINGS) | set(_EXTRA_INPUT_KEYS):
        try:
            if key in st.session_state:
                del st.session_state[key]
        except (KeyError, AttributeError):
            pass
    try:
        # Also the typed boxes beside the sliders (utils/slider_input.py), whatever the slider's key.
        for key in [k for k in list(st.session_state.keys())
                    if isinstance(k, str) and (k.startswith(_EXTRA_INPUT_PREFIXES)
                                               or k.endswith(_BOX_SUFFIXES))]:
            del st.session_state[key]
    except (KeyError, AttributeError):
        pass
    try:
        # Values put back after a browser refresh (utils/persist.py) are assigned again on every run.
        # Forget the ones for inputs just cleared, or they undo this reset on the next run.
        pending = st.session_state.get("_widget_pending")
        if isinstance(pending, dict):
            for key in [k for k in pending if _is_input_widget_key(k)]:
                del pending[key]
    except (KeyError, AttributeError):
        pass


def sync_widgets_from_overrides(st) -> None:
    """Write every known widget key from the current user_overrides.

    Call this after setting ``st.session_state.user_overrides`` (e.g., on
    profile load or JSON upload) and before the next ``st.rerun()``. Widgets
    that don't have an entry here are silently left alone — their existing
    session_state value persists.
    """
    overrides = st.session_state.get("user_overrides", {}) or {}
    notes: Dict[str, tuple] = {}       # widget key -> (loaded value, value used) when clamped

    for widget_key, (override_key, cast) in DIRECT_MAPPINGS.items():
        if override_key in overrides and overrides[override_key] is not None:
            _clamped.log = []
            try:
                st.session_state[widget_key] = cast(overrides[override_key])
                forget_box(st, widget_key)     # the typed box beside a slider re-seeds from it
                if _clamped.log:
                    notes[widget_key] = _clamped.log[0]
            except Exception:
                # A value the widget cannot hold: drop what the widget held, so the
                # component seeds it afresh instead of showing the previous plan's.
                st.session_state.pop(widget_key, None)
            finally:
                _clamped.log = None
    st.session_state["_sync_notes"] = notes

    for widget_key, derive_fn in DERIVED_MAPPINGS.items():
        try:
            st.session_state[widget_key] = derive_fn(overrides)
            forget_box(st, widget_key)
        except Exception:
            pass

    try:
        _sync_children(st, overrides)
    except Exception:
        pass

    try:
        _sync_debts(st, overrides)
    except Exception:
        pass
