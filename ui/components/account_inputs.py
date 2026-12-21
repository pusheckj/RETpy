"""Account balances expander."""
from __future__ import annotations

try:
    from utils.section_icon import section_expander
except ImportError:  # pragma: no cover
    from ui.utils.section_icon import section_expander  # type: ignore

try:
    from utils.coerce import safe_int, safe_float, ensure_default  # noqa: F401
except ImportError:  # pragma: no cover
    from ui.utils.coerce import safe_int, safe_float, ensure_default  # noqa: F401

try:
    from utils.overrides import get_override, set_override
except ImportError:  # pragma: no cover
    from ui.utils.overrides import get_override, set_override  # type: ignore


# (widget key, label, override key, default, step); rows of two, same order for both owners.
_YOU = [
    [("ai_your_401k", "401(k) ($)", "YOUR_401K", 10_000, 1_000),
     ("ai_your_roth", "Roth IRA ($)", "YOUR_ROTH_IRA", 3_500, 1_000)],
    [("ai_your_trad", "Traditional IRA ($)", "YOUR_TRADITIONAL_IRA", 0, 1_000),
     ("ai_your_hsa", "HSA ($)", "YOUR_HSA", 500, 500)],
    [("ai_your_roth401k", "Roth 401(k) ($)", "YOUR_ROTH_401K", 0, 1_000)],
    [("ai_your_brk", "Taxable brokerage ($)", "YOUR_BROKERAGE", 2_500, 1_000),
     ("ai_your_cash", "Cash ($)", "YOUR_CASH", 4_000, 500)],
]
_PARTNER = [
    [("ai_partner_401k", "401(k) ($)", "PARTNER_401K", 7_000, 1_000),
     ("ai_partner_roth", "Roth IRA ($)", "PARTNER_ROTH_IRA", 2_500, 1_000)],
    [("ai_partner_roth401k", "Roth 401(k) ($)", "PARTNER_ROTH_401K", 0, 1_000)],
    [("ai_partner_brk", "Taxable brokerage ($)", "PARTNER_BROKERAGE", 1_000, 1_000),
     ("ai_partner_cash", "Cash ($)", "PARTNER_CASH", 3_000, 500)],
]


def _rows(st, rows) -> None:
    for row in rows:
        for col, (key, label, ov, default, step) in zip(
                st.columns(2, vertical_alignment="bottom"), row):
            with col:
                ensure_default(st, key, safe_int(get_override(st, ov, default), default))
                v = st.number_input(label, min_value=0, max_value=100_000_000, step=step, key=key)
                set_override(st, ov, safe_int(v))


def _basis_row(st, prefix: str, balance_key: str, basis_key: str) -> None:
    """Optional adjusted cost basis for one taxable brokerage.

    Unknown is a real state, stored as None: the plan then assumes half the
    balance is basis and half is unrealized gain (the historical default, so
    a profile that never touches this projects as before). The amount box is
    only drawn once the user says they know the basis, and what it shows then
    is stored as the explicit basis -- a prefilled half-of-balance figure is
    never silently frozen in while the balance above it is edited. Basis may
    exceed the balance (an underwater position); 0 means every dollar sold
    is gain.
    """
    basis = get_override(st, basis_key, None)
    known_key, amount_key = f"{prefix}_basis_known", f"{prefix}_basis"
    ensure_default(st, known_key, basis is not None)
    known = st.toggle(
        "I know the brokerage cost basis", key=known_key,
        help="What you paid for the holdings, plus reinvested distributions -- "
             "the adjusted basis on the brokerage statement. Sales are taxed "
             "only on the gain above it.")
    if not known:
        set_override(st, basis_key, None)
        st.caption("Cost basis unknown: the plan assumes half the brokerage "
                   "balance is unrealized gain.")
        return
    balance = safe_int(get_override(st, balance_key, 0), 0)
    ensure_default(st, amount_key,
                   safe_int(basis, balance // 2) if basis is not None else balance // 2)
    v = st.number_input(
        "Brokerage cost basis ($)", min_value=0, max_value=100_000_000,
        step=1_000, key=amount_key,
        help="May be more than the balance if the account is underwater; "
             "selling then realizes a loss.")
    set_override(st, basis_key, safe_int(v))


def render(st) -> None:
    with section_expander(st, "Accounts", "account_balance"):
        st.caption("What each account holds today. The plan uses the totals.")

        st.markdown("**You**")
        _rows(st, _YOU)
        _basis_row(st, "ai_your_brk", "YOUR_BROKERAGE", "YOUR_BROKERAGE_COST_BASIS")

        if safe_int(get_override(st, "PARTNER_AGE", 0), 0) <= 0:
            # Single household: no partner accounts (About you zeroes them too).
            for k in ("PARTNER_401K", "PARTNER_ROTH_IRA", "PARTNER_ROTH_401K",
                      "PARTNER_BROKERAGE", "PARTNER_CASH"):
                set_override(st, k, 0)
            set_override(st, "PARTNER_BROKERAGE_COST_BASIS", None)
            return

        st.markdown("**Partner**")
        _rows(st, _PARTNER)
        _basis_row(st, "ai_partner_brk", "PARTNER_BROKERAGE",
                   "PARTNER_BROKERAGE_COST_BASIS")
