"""Practice-area panel: edit, save, reset, and compare sandbox scenarios.

Surfaces ``education.sandbox`` on the dashboard. Isolation is unchanged:
the panel reads/writes only the sandbox in session state; it never touches
the saved plan or profile, and there is deliberately no "copy into my plan"
button here (transfer stays an explicit, separate approval).
"""
from __future__ import annotations

import math

from education.md import esc
from education.sandbox import get_sandbox

# (field, plain-English label, kind) — kind drives formatting/validation.
FIELD_SPECS = (
    ("annual_expenses", "Yearly expenses", "money"),
    ("annual_spending", "Yearly spending goal", "money"),
    ("social_security", "Social Security per year", "money"),
    ("pension", "Pension per year", "money"),
    ("other_income", "Other income per year", "money"),
    ("starting_balance", "Starting savings", "money"),
    ("annual_withdrawal", "Yearly withdrawal", "money"),
    ("stock_alloc", "Share in stocks", "percent"),
    ("accounts", "Accounts listed", "accounts"),
)

EDITABLE_FIELDS = tuple(name for name, _, kind in FIELD_SPECS
                        if kind in ("money", "percent"))

_VERSION_KEY = "education_sandbox_version"


def format_value(field: str, value) -> str:
    """Human-readable cell text; meaning never rides on color alone."""
    kind = dict((name, k) for name, _, k in FIELD_SPECS).get(field)
    if value is None:
        return "—"
    if kind == "money":
        return f"${float(value):,.0f}"
    if kind == "percent":
        return f"{float(value):.0%}"
    if kind == "accounts":
        accounts = list(value or [])
        total = sum(float(a.get("balance", 0) or 0) for a in accounts
                    if isinstance(a, dict))
        noun = "account" if len(accounts) == 1 else "accounts"
        return f"{len(accounts)} {noun}, ${total:,.0f} total"
    return str(value)


def apply_panel_values(sandbox, values: dict) -> list[str]:
    """Validate and write edited inputs; returns fields that changed.

    Money inputs must be finite and not negative; the stock share must be
    between 0% and 100%. Raises ValueError with a plain-English message.
    """
    labels = {name: label for name, label, _ in FIELD_SPECS}
    changed = []
    for name, raw in dict(values).items():
        if name not in EDITABLE_FIELDS:
            raise ValueError(f"{name!r} cannot be edited in the practice area.")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{labels[name]} must be a number.") from None
        if not math.isfinite(value):
            raise ValueError(f"{labels[name]} must be a finite number.")
        if name == "stock_alloc":
            if not 0.0 <= value <= 1.0:
                raise ValueError("Share in stocks must be between 0% and 100%.")
        elif value < 0:
            raise ValueError(f"{labels[name]} cannot be negative.")
        if sandbox.get(name) != value:
            sandbox.set(name, value)
            changed.append(name)
    return changed


def comparison_rows(sandbox, names=None, include_current: bool = True) -> list[dict]:
    """Side-by-side rows: one per input, one column per scenario.

    Unknown scenario names are skipped (matching ``compare_scenarios``).
    """
    compared = sandbox.compare_scenarios(names)
    columns = {}
    if include_current:
        columns["Current practice"] = sandbox.snapshot()
    columns.update(compared)
    rows = []
    for field, label, _ in FIELD_SPECS:
        row = {"Input": label}
        for column, inputs in columns.items():
            row[column] = format_value(field, inputs.get(field))
        rows.append(row)
    return rows


def changed_inputs(sandbox, name_a: str, name_b: str | None = None) -> list[str]:
    """Labels of inputs that differ between two scenarios.

    With ``name_b=None`` the comparison is against the current practice
    inputs. Raises ValueError for unknown scenario names.
    """
    scenarios = sandbox.compare_scenarios([name_a] + ([name_b] if name_b else []))
    if name_a not in scenarios:
        raise ValueError(f"unknown scenario {name_a!r}")
    if name_b is not None and name_b not in scenarios:
        raise ValueError(f"unknown scenario {name_b!r}")
    left = scenarios[name_a]
    right = scenarios[name_b] if name_b else sandbox.snapshot()
    return [label for field, label, _ in FIELD_SPECS
            if format_value(field, left.get(field))
            != format_value(field, right.get(field))]


def _bump_version(state) -> None:
    """Fresh widget keys after load/reset so inputs show the new values."""
    state[_VERSION_KEY] = int(state.get(_VERSION_KEY, 0)) + 1


def render_sandbox_panel(session_state=None, profile=None,
                         on_scenario_saved=None, on_scenario_deleted=None):
    """Edit / save / load / delete / reset / compare. Returns the sandbox."""
    import streamlit as st

    state = st.session_state if session_state is None else session_state
    sandbox = get_sandbox(state, profile)
    version = int(state.get(_VERSION_KEY, 0))

    st.markdown(
        "Try different numbers here. **Nothing in this practice area "
        "changes your saved plan.** Save a version to compare it with "
        "another, or reset to start over from your original numbers."
    )

    values = {}
    columns = st.columns(2)
    for index, (field, label, kind) in enumerate(FIELD_SPECS):
        if kind == "accounts":
            columns[index % 2].markdown(
                esc(f"**{label}:** {format_value(field, sandbox.get(field))}"))
            continue
        key = f"education-sandbox-{field}-{version}"
        # Widgets created on generic defaults must follow a profile that
        # arrives later; visitor edits are preserved.
        try:
            from education.profile_context import sync_seeded_widget
        except Exception:
            sync_seeded_widget = None
        if kind == "percent":
            _v = round(float(sandbox.get(field) or 0.0) * 100)
            if sync_seeded_widget is not None:
                _v = sync_seeded_widget(state, key, _v)
            values[field] = columns[index % 2].slider(
                label, min_value=0, max_value=100,
                value=int(_v), step=5,
                format="%d%%", key=key,
                help="The rest is assumed to be in bonds and cash.") / 100.0
        else:
            _v = float(sandbox.get(field) or 0.0)
            if sync_seeded_widget is not None:
                _v = sync_seeded_widget(state, key, _v)
            values[field] = columns[index % 2].number_input(
                label, min_value=0.0, value=float(_v),
                step=1_000.0, format="%.0f", key=key)
    try:
        apply_panel_values(sandbox, values)
    except ValueError as exc:  # defensive; widgets already constrain input
        st.warning(str(exc))

    st.markdown("**Save this version**")
    name = st.text_input(
        "Name for this version", key="education-scenario-name",
        placeholder="For example: Spend a little more")
    if name.strip() in sandbox.scenario_names():
        st.caption(esc(f"Saving will replace the saved version named "
                   f"“{name.strip()}”."))
    if st.button("Save scenario", key="education-scenario-save"):
        if not name.strip():
            st.warning("Give the version a name first, then save.")
        else:
            saved = sandbox.save_scenario(name)
            if on_scenario_saved is not None:
                on_scenario_saved(saved)
            st.success(esc(f"Saved “{saved}”. Your saved plan was not changed."))

    saved_names = sandbox.scenario_names()
    if saved_names:
        st.markdown("**Saved versions**")
        choice = st.selectbox("Choose a saved version", saved_names,
                              key="education-scenario-choice")
        load_col, delete_col, reset_col = st.columns(3)
        if load_col.button("Load", key="education-scenario-load"):
            sandbox.load_scenario(choice)
            _bump_version(state)
            st.rerun()
        if delete_col.button("Delete", key="education-scenario-delete"):
            sandbox.delete_scenario(choice)
            if on_scenario_deleted is not None:
                on_scenario_deleted(choice)
            st.rerun()
        if reset_col.button("Reset to original numbers",
                            key="education-scenario-reset"):
            sandbox.reset()
            _bump_version(state)
            st.rerun()

        st.markdown("**Compare versions**")
        picked = st.multiselect(
            "Versions to compare with your current practice numbers",
            saved_names, default=saved_names,
            key="education-scenario-compare")
        if picked:
            st.table(comparison_rows(sandbox, picked))
            for scenario in picked:
                differing = changed_inputs(sandbox, scenario)
                if differing:
                    st.markdown(esc(
                        f"“{scenario}” differs from your current practice "
                        f"numbers in: {', '.join(differing)}."))
                else:
                    st.markdown(esc(
                        f"“{scenario}” matches your current practice numbers."))
        else:
            st.caption("Pick at least one saved version to compare.")
    else:
        st.caption("No saved versions yet. Change a number above, name it, "
                   "and save it to start comparing.")
        if st.button("Reset to original numbers",
                     key="education-scenario-reset"):
            sandbox.reset()
            _bump_version(state)
            st.rerun()
    return sandbox
