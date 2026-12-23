"""Early-retirement access strategies (drawn at the end of Retirement).

Ways to reach retirement money before the normal 59.5 penalty age. Each is OFF
by default so the baseline plan is unchanged and each can be A/B tested on its
own, then layered.

Strategy 1 of the five — using a taxable brokerage as the bridge — needs no
toggle: the engine already draws taxable first (after cash) before 59.5, taxed at
long-term capital-gains rates with no penalty. It is surfaced here as a read-only
status line so the set of five reads as a complete menu rather than four.

``sec_retirement_goals.render_body`` calls ``render_body`` at the end of
Retirement; this module no longer has a section of its own. Widget and override
keys are unchanged.
"""
from __future__ import annotations

try:
    from utils.coerce import safe_int, safe_float, ensure_default
except ImportError:  # pragma: no cover
    from ui.utils.coerce import safe_int, safe_float, ensure_default  # type: ignore

try:
    from utils.overrides import get_override, set_override
except ImportError:  # pragma: no cover
    from ui.utils.overrides import get_override, set_override  # type: ignore

try:
    from utils.age_limits import AGE_MIN, AGE_MAX
except ImportError:  # pragma: no cover
    from ui.utils.age_limits import AGE_MIN, AGE_MAX  # type: ignore

try:
    from utils.formatting import money
except ImportError:  # pragma: no cover
    from ui.utils.formatting import money  # type: ignore


def _md(text) -> str:
    """Escape "$" for Streamlit markdown.

    Streamlit renders $...$ as LaTeX, so two dollar amounts in one caption get
    swallowed into a math span (e.g. "$535K carve-out pays $30K/yr" rendered as
    "535.0K**carve-outpaysabout**30.0K"). Every interpolated money() value must go
    through this.
    """
    return str(text).replace("$", "\\$")


def _section_label(st, txt):
    st.markdown(f'<div style="font-size: 13px; color: #64748b; '
                f'text-transform: uppercase; letter-spacing: 0.05em; margin: 12px 0 6px 0;">{txt}</div>',
                unsafe_allow_html=True)


def render_body(st) -> None:
    overrides = st.session_state.get("user_overrides", {}) or {}
    retire_age = safe_int(get_override(st, "TARGET_RETIREMENT_AGE", 60), 60)

    st.caption(
        "Retirement accounts charge a 10% penalty on withdrawals before 59½. "
        "These are the usual ways around it. Try them one at a time to see "
        "what each is worth."
    )

    # --- 1. Taxable brokerage (always on) -----------------------------------
    _section_label(st, "1 · Taxable brokerage bridge")
    taxable = (safe_float(get_override(st, "YOUR_BROKERAGE", 0), 0.0)
               + safe_float(get_override(st, "PARTNER_BROKERAGE", 0), 0.0)
               + safe_float(get_override(st, "YOUR_CASH", 0), 0.0)
               + safe_float(get_override(st, "PARTNER_CASH", 0), 0.0))
    st.caption(
        f"Always on. No age limit and no penalty, only long-term "
        f"capital-gains tax. You hold **{_md(money(taxable, shorten=True))}** "
        f"in taxable brokerage and cash, which pays for the early years "
        f"before you need the options below."
    )

    # --- 2. Rule of 55 -------------------------------------------------------
    _section_label(st, "2 · Rule of 55")
    ensure_default(st, "ea_rule55", bool(get_override(st, "RULE_OF_55_ENABLED", False)))
    v = st.toggle(
        "Use the Rule of 55", key="ea_rule55",
        help="If you leave your employer in or after the year you turn 55, that "
             "employer's 401(k) is penalty-free. IRAs don't qualify, and rolling "
             "the 401(k) into an IRA loses it.",
    )
    set_override(st, "RULE_OF_55_ENABLED", bool(v))
    if v:
        if retire_age >= 55:
            st.caption(f"Retiring at {retire_age} qualifies. Your 401(k) is "
                       f"penalty-free from {retire_age} instead of 59½.")
        else:
            st.warning(
                f"You plan to retire at **{retire_age}**, before 55, so this has no "
                f"effect. You have to leave your employer at 55 or later."
            )

    # --- 3. 72(t) SEPP -------------------------------------------------------
    _section_label(st, "3 · 72(t) payments")
    ensure_default(st, "ea_sepp", bool(get_override(st, "SEPP_72T_ENABLED", False)))
    v = st.toggle(
        "Take 72(t) equal periodic payments", key="ea_sepp",
        help="Fixed yearly withdrawals, penalty-free at any age. You must keep "
             "them going for 5 years or until 59½, whichever is longer. Stopping "
             "early means the penalty applies to every payment you took.",
    )
    set_override(st, "SEPP_72T_ENABLED", bool(v))
    if v:
        c1, c2 = st.columns(2)
        with c1:
            ensure_default(st, "ea_sepp_age",
                           safe_int(get_override(st, "SEPP_72T_START_AGE", retire_age), retire_age))
            a = st.number_input("Start age", min_value=AGE_MIN, max_value=AGE_MAX, step=1,
                                key="ea_sepp_age")
            set_override(st, "SEPP_72T_START_AGE", safe_int(a))
        with c2:
            ensure_default(st, "ea_sepp_rate",
                           safe_float(get_override(st, "SEPP_72T_RATE", 0.05), 0.05) * 100)
            r = st.number_input("Rate (%)", min_value=0.0, max_value=10.0, step=0.25,
                                key="ea_sepp_rate",
                                help="The most the IRS allows is the greater of 5% or 120% "
                                     "of the mid-term federal rate (AFR).")
            set_override(st, "SEPP_72T_RATE", r / 100)
        start = safe_int(get_override(st, "SEPP_72T_START_AGE", retire_age), retire_age)
        rate = safe_float(get_override(st, "SEPP_72T_RATE", 0.05), 0.05)

        # Carve-out: the balance DESIGNATED for the schedule. Splitting a
        # sub-account off is the standard way to right-size a 72(t) — applying it
        # to the whole traditional balance forces a much larger mandatory draw and
        # crowds out voluntary Roth conversions using the same low brackets.
        ensure_default(st, "ea_sepp_carveout",
                       safe_int(get_override(st, "SEPP_72T_CARVEOUT", 0), 0))
        co = st.number_input(
            "Designated balance ($, 0 = all traditional)",
            min_value=0, max_value=20_000_000, step=25_000, key="ea_sepp_carveout",
            help="Move this much of your traditional savings into a separate IRA "
                 "for the 72(t). Payments are based only on this amount. The rest "
                 "has no lock-in and stays available for Roth conversions.",
        )
        set_override(st, "SEPP_72T_CARVEOUT", safe_int(co))

        try:
            from retirement_sim import config as _cfg
            if co > 0:
                pay = _cfg.sepp_72t_annual_amount(co, start, rate)
                st.caption(
                    f"Designating **{_md(money(co, shorten=True))}** pays about "
                    f"**{_md(money(pay, shorten=True))}/yr** from age {start}. "
                    f"Rule of thumb: designate about "
                    f"**{_md(money(_cfg.sepp_72t_balance_for_payment(50_000, start, rate), shorten=True))}** "
                    f"for each \\$50k/yr you need."
                )
            else:
                st.warning(
                    "**0 means your whole traditional balance** goes into the 72(t). "
                    "That forces the biggest possible required withdrawal and "
                    "competes with your Roth conversions for the same low tax "
                    "brackets. Enter only what you need to bridge the gap."
                )
        except Exception:
            pass

        locked_until = max(start + 5, 60)
        st.caption(f"Locked in until about age {locked_until} "
                   f"(5 years or 59½, whichever is longer). The yearly amount is set "
                   f"at the start age from the designated balance and doesn't "
                   f"change with the market.")

    # --- 4. Roth conversion ladder ------------------------------------------
    _section_label(st, "4 · Roth conversion ladder")
    ensure_default(st, "ea_ladder", bool(get_override(st, "ROTH_LADDER_ENABLED", False)))
    v = st.toggle(
        "Enforce the 5-year conversion ladder", key="ea_ladder",
        help="When on, Roth withdrawals follow the IRS rules for each owner: "
             "Roth IRA contributions first, then conversions oldest-first "
             "(10% recapture on the taxable part inside 5 years and before "
             "59½), then earnings, which are taxable until the account is "
             "qualified (5 tax years from your first Roth year and 59½). "
             "Roth 401(k) withdrawals are pro-rata earnings instead. When "
             "off, the plan keeps the optimistic simplification that Roth "
             "money is always tax- and penalty-free.",
    )
    set_override(st, "ROTH_LADDER_ENABLED", bool(v))
    if v:
        st.caption(
            "Opening Roth history is unknown unless you enter it: by default "
            "the whole starting balance counts as contribution basis and its "
            "5-year clock as already seasoned. Enter -1 to keep that "
            "assumption, or a basis / first Roth tax year for each person, "
            "for the Roth IRA and the Roth 401(k) separately -- they have "
            "separate clocks, and Roth 401(k) withdrawals are part earnings."
        )
        for label, kind, basis_key, year_key, widget in (
                ("Your", "Roth IRA", "YOUR_ROTH_IRA_CONTRIBUTION_BASIS",
                 "YOUR_FIRST_ROTH_IRA_TAX_YEAR", "ea_your_roth"),
                ("Partner", "Roth IRA", "PARTNER_ROTH_IRA_CONTRIBUTION_BASIS",
                 "PARTNER_FIRST_ROTH_IRA_TAX_YEAR", "ea_partner_roth"),
                ("Your", "Roth 401(k)", "YOUR_ROTH_401K_BASIS",
                 "YOUR_FIRST_ROTH_401K_TAX_YEAR", "ea_your_roth401k"),
                ("Partner", "Roth 401(k)", "PARTNER_ROTH_401K_BASIS",
                 "PARTNER_FIRST_ROTH_401K_TAX_YEAR", "ea_partner_roth401k")):
            c1, c2 = st.columns(2)
            with c1:
                cur = get_override(st, basis_key, None)
                ensure_default(st, widget + "_basis",
                               -1 if cur is None else safe_int(cur, -1))
                b = st.number_input(
                    f"{label} {kind} contribution basis ($, -1 = unknown)",
                    min_value=-1, max_value=100_000_000, step=1_000,
                    key=widget + "_basis")
                set_override(st, basis_key, None if b < 0 else safe_int(b))
            with c2:
                cur = get_override(st, year_key, None)
                ensure_default(st, widget + "_year",
                               -1 if cur is None else safe_int(cur, -1))
                y = st.number_input(
                    f"{label} first {kind} tax year (-1 = unknown)",
                    min_value=-1, max_value=2100, step=1, key=widget + "_year")
                set_override(st, year_key, None if y < 0 else safe_int(y))
        st.caption(
            "Converted money in the starting Roth IRA balance? Record a "
            "past conversion so its own 5-year clock runs: the part that "
            "was taxed in the conversion year, any nontaxable part, and "
            "that year. Contribution basis above excludes conversions. "
            "Leave the amounts at 0 if there was none. (One per person "
            "here; a profile can carry more.)"
        )
        for label, past_key, widget in (
                ("Your", "YOUR_PAST_ROTH_CONVERSIONS", "ea_your_past_conv"),
                ("Partner", "PARTNER_PAST_ROTH_CONVERSIONS",
                 "ea_partner_past_conv")):
            existing = get_override(st, past_key, None) or []
            first = existing[0] if existing and isinstance(existing[0], dict) else {}
            c1, c2, c3 = st.columns(3)
            with c1:
                ensure_default(st, widget + "_taxable",
                               safe_int(first.get("taxable", 0), 0))
                taxable = st.number_input(
                    f"{label} past conversion, taxable part ($)",
                    min_value=0, max_value=100_000_000, step=1_000,
                    key=widget + "_taxable")
            with c2:
                ensure_default(st, widget + "_nontaxable",
                               safe_int(first.get("nontaxable", 0), 0))
                nontaxable = st.number_input(
                    f"{label} past conversion, nontaxable part ($)",
                    min_value=0, max_value=100_000_000, step=1_000,
                    key=widget + "_nontaxable")
            with c3:
                ensure_default(st, widget + "_year",
                               safe_int(first.get("tax_year", 0), 0))
                year = st.number_input(
                    f"{label} past conversion tax year (0 = none)",
                    min_value=0, max_value=2100, step=1,
                    key=widget + "_year")
            entry = []
            if safe_int(taxable) + safe_int(nontaxable) > 0 and safe_int(year) > 0:
                entry = [{"tax_year": safe_int(year),
                          "taxable": safe_int(taxable),
                          "nontaxable": safe_int(nontaxable)}]
            # Keep any further recorded conversions from the profile:
            # this row edits only the first.
            set_override(st, past_key, entry + list(existing[1:]))
    conversions_on = bool(get_override(st, "ENABLE_ROTH_CONVERSION", True))
    if v and not conversions_on:
        st.warning(
            "The ladder needs conversions, and **Roth conversion** is off under "
            "Investments → Roth conversion. Turn it on to build the ladder."
        )
    elif v:
        st.caption("Each year's conversion is available 5 years later, so "
                   "start converting 5 years before you retire.")

    # --- 5. Coast FIRE -------------------------------------------------------
    _section_label(st, "5 · Stop saving early (Coast FIRE)")
    ensure_default(st, "ea_coast", bool(get_override(st, "COAST_FIRE_ENABLED", False)))
    v = st.toggle(
        "Stop saving early", key="ea_coast",
        help="Stop saving but keep working enough to cover expenses. Your portfolio "
             "grows with no contributions or withdrawals until your retirement age.",
    )
    set_override(st, "COAST_FIRE_ENABLED", bool(v))
    if v:
        # Default to a coast age that actually DOES something for this household:
        # midway between today and retirement. A fixed default (45) silently
        # landed past an early retirement target, so the control opened on a
        # guaranteed no-op.
        your_age = safe_int(get_override(st, "YOUR_AGE", 30), 30)
        suggested = max(your_age + 1, retire_age - max(2, (retire_age - your_age) // 2))
        ensure_default(st, "ea_coast_age",
                       safe_int(get_override(st, "COAST_FIRE_AGE", suggested), suggested))
        a = st.number_input("Stop saving at", min_value=AGE_MIN, max_value=AGE_MAX, step=1,
                            key="ea_coast_age")
        set_override(st, "COAST_FIRE_AGE", safe_int(a))
        coast_age = safe_int(a)
        if coast_age >= retire_age:
            st.caption(f"Stopping at {coast_age} has no effect, since you already "
                       f"retire at {retire_age}.")
        else:
            st.caption(f"Saving stops at {coast_age}. You cover your own expenses until "
                       f"{retire_age}, so your portfolio grows by compounding alone "
                       f"for {retire_age - coast_age} {'year' if retire_age - coast_age == 1 else 'years'}.")

