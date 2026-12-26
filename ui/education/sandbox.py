"""Learning sandbox: hypothetical inputs, isolated from the real plan.

Isolation contract (brief section 7):
- Seeding deep-copies the profile snapshot; the original is never mutated.
- Exercises read/write only the sandbox copy.
- Saved scenarios live in the sandbox, not the planner.
- Transferring a scenario to the planner is explicit: ``export_scenario``
  returns a plain dict for the caller to apply after user approval. This
  module never writes planner/profile/session keys itself, except its own
  ``education_sandbox`` session slot via ``get_sandbox``.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

SESSION_KEY = "education_sandbox"

# Hypothetical fields lessons may seed from a profile snapshot. Anything
# else in the snapshot is ignored rather than carried into the sandbox.
SEED_FIELDS = (
    "annual_expenses", "annual_spending", "social_security", "pension",
    "other_income", "starting_balance", "annual_withdrawal", "stock_alloc",
    "accounts",
)

DEFAULT_INPUTS = {
    "annual_expenses": 75_000.0,
    "annual_spending": 70_000.0,
    "social_security": 30_000.0,
    "pension": 15_000.0,
    "other_income": 0.0,
    "starting_balance": 1_000_000.0,
    "annual_withdrawal": 40_000.0,
    "stock_alloc": 0.6,
    "accounts": [],
}


@dataclass
class Sandbox:
    """Hypothetical exercise inputs plus named saved scenarios."""

    inputs: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_INPUTS))
    scenarios: dict = field(default_factory=dict)
    _seed: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if not self._seed:
            self._seed = copy.deepcopy(self.inputs)

    # -- construction ------------------------------------------------------
    @classmethod
    def from_profile(cls, profile=None):
        """Seed from a profile snapshot without mutating or retaining it."""
        inputs = copy.deepcopy(DEFAULT_INPUTS)
        if profile:
            for name in SEED_FIELDS:
                if name in profile and profile[name] is not None:
                    inputs[name] = copy.deepcopy(profile[name])
        return cls(inputs=inputs)

    # -- inputs ------------------------------------------------------------
    def get(self, name, default=None):
        return copy.deepcopy(self.inputs.get(name, default))

    def set(self, name, value):
        if name not in SEED_FIELDS:
            raise ValueError(
                f"unknown sandbox input {name!r}; "
                f"expected one of {list(SEED_FIELDS)}")
        self.inputs[name] = copy.deepcopy(value)

    def update(self, values):
        for name, value in dict(values).items():
            self.set(name, value)

    def reset(self):
        """Restore the seeded inputs; saved scenarios are kept."""
        self.inputs = copy.deepcopy(self._seed)

    def reseed(self, profile=None) -> bool:
        """Follow a profile loaded/entered after the sandbox was created.

        Fields the visitor has not edited (still at the old seed) take the
        new profile values; edited fields keep the visitor's numbers.
        The seed itself always moves, so Reset returns to the new profile.
        Returns True when any current input changed.
        """
        if not profile:
            return False
        new_seed = Sandbox.from_profile(profile).inputs
        changed = False
        for name in SEED_FIELDS:
            if self.inputs.get(name) == self._seed.get(name) \
                    and self.inputs.get(name) != new_seed.get(name):
                self.inputs[name] = copy.deepcopy(new_seed[name])
                changed = True
        self._seed = new_seed
        return changed

    def snapshot(self):
        return copy.deepcopy(self.inputs)

    # -- saved scenarios ---------------------------------------------------
    def save_scenario(self, name):
        name = str(name).strip()
        if not name:
            raise ValueError("scenario name must not be empty")
        self.scenarios[name] = copy.deepcopy(self.inputs)
        return name

    def load_scenario(self, name):
        if name not in self.scenarios:
            raise ValueError(
                f"unknown scenario {name!r}; "
                f"saved: {sorted(self.scenarios)}")
        self.inputs = copy.deepcopy(self.scenarios[name])

    def delete_scenario(self, name):
        self.scenarios.pop(name, None)

    def scenario_names(self):
        return sorted(self.scenarios)

    def compare_scenarios(self, names=None):
        """Side-by-side input dicts for the named (or all) scenarios."""
        names = list(names) if names is not None else self.scenario_names()
        return {name: copy.deepcopy(self.scenarios[name])
                for name in names if name in self.scenarios}

    # -- explicit transfer ---------------------------------------------------
    def export_scenario(self, name=None):
        """Return inputs for the caller to apply to the planner.

        Deliberately a pure read: applying it is the planner's job and
        requires the user's explicit approval in the UI.
        """
        if name is None:
            return copy.deepcopy(self.inputs)
        if name not in self.scenarios:
            raise ValueError(f"unknown scenario {name!r}")
        return copy.deepcopy(self.scenarios[name])


def get_sandbox(session_state, profile=None):
    """Fetch/create the sandbox in a Streamlit-like session-state mapping.

    Only ``SESSION_KEY`` is touched; planner/profile keys are never read
    for writing or modified.
    """
    sandbox = session_state.get(SESSION_KEY)
    if not isinstance(sandbox, Sandbox):
        sandbox = Sandbox.from_profile(profile)
        session_state[SESSION_KEY] = sandbox
    else:
        # Created on generic defaults before a profile was loaded/entered:
        # follow it now instead of ignoring the profile forever.
        sandbox.reseed(profile)
    return sandbox


def render_sandbox_controls(session_state=None, profile=None):
    """Save / load / reset controls. Returns the sandbox."""
    import streamlit as st

    state = st.session_state if session_state is None else session_state
    sandbox = get_sandbox(state, profile)
    st.caption("Practice area: nothing here changes your actual plan "
               "unless you explicitly copy a scenario into it.")
    name = st.text_input("Scenario name", key="education_scenario_name")
    columns = st.columns(3)
    if columns[0].button("Save scenario") and name.strip():
        sandbox.save_scenario(name)
        st.success(f"Saved “{name.strip()}”.")
    saved = sandbox.scenario_names()
    if saved:
        choice = columns[1].selectbox("Saved scenarios", saved,
                                      key="education_scenario_choice")
        if columns[1].button("Load scenario"):
            sandbox.load_scenario(choice)
            st.rerun()
    if columns[2].button("Reset exercise"):
        sandbox.reset()
        st.rerun()
    return sandbox
