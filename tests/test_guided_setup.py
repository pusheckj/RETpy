"""Check-up answers carry into the planner, and the guided setup walks a new
planner visitor through the rest (utils/simple_to_full.py,
components/guided_setup.py, app.py routing + the version switch)."""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(_ROOT, "ui")
APP = os.path.join(UI, "app.py")
for _p in (_ROOT, UI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from utils import simple_to_full as s2f  # noqa: E402
from utils.derived import KEEP_AMOUNTS_MODE  # noqa: E402
from utils import simple_finance as sf  # noqa: E402
from utils.simple_finance import DEFAULT_INPUTS  # noqa: E402
from components import guided_setup as gs  # noqa: E402

CHECKUP = {**DEFAULT_INPUTS, "gross_salary_annual": 80_000.0, "needs_monthly": 2_600.0,
           "wants_monthly": 900.0, "cash_savings": 5_000.0, "retirement_contrib_pct": 5.0,
           "employer_match_pct": 4.0, "ira_contrib_annual": 1_000.0}


# ---------------------------------------------------------------- the mapping

def test_example_numbers_are_never_copied():
    assert not s2f.used(DEFAULT_INPUTS) and not s2f.used(None) and s2f.used(CHECKUP)


def test_checkup_answers_map_onto_planner_keys():
    ov = s2f.carried(CHECKUP)
    assert ov["YOUR_BASE_SALARY"] == 80_000 and ov["YOUR_CASH"] == 5_000
    assert ov["YOUR_401K_CONTRIBUTION"] == 4_000 and ov["YOUR_401K_MATCH_PCT"] == 0.04
    assert ov["YOUR_BACKDOOR_ROTH"] == 1_000 and ov["YOUR_HSA_CONTRIBUTION"] == 0  # not HSA-eligible
    assert ov["SAVINGS_MODE"] == KEEP_AMOUNTS_MODE and ov["YOUR_BROKERAGE_CONTRIBUTION"] == 0
    # total spending = the check-up's until housing is asked: needs in Other, less the
    # minimum debt payments ($600), which move to the planner's Debts section
    assert ov["SPEND_OTHER_MONTHLY"] == 2_000 and ov["SPEND_DISCRETIONARY_MONTHLY"] == 900
    assert [d["name"] for d in ov["DEBTS"]] == ["Credit card", "Car loan", "Student loan"]
    assert ov["DEBTS"][0] == {"name": "Credit card", "kind": "credit_card", "balance": 6_500.0,
                              "apr": 0.24, "min_payment": 160.0}
    assert ov["DEBT_EXTRA_MONTHLY"] == 150
    assert ov["SPEND_RENT_MONTHLY"] == ov["MORTGAGE_MONTHLY"] == ov["HOME_VALUE"] == 0
    assert ov["SPEND_FOOD_MONTHLY"] == ov["SPEND_UTILITIES_MONTHLY"] == 0


def test_housing_comes_out_of_other_and_values_fit_the_inputs():
    assert s2f.spending_split(CHECKUP, 1_400)["SPEND_OTHER_MONTHLY"] == 600     # less $600 minimums
    assert s2f.spending_split(CHECKUP, 1_400, 0)["SPEND_OTHER_MONTHLY"] == 1_200
    assert s2f.spending_split(CHECKUP, 9_999)["SPEND_OTHER_MONTHLY"] == 0
    huge = s2f.carried({**CHECKUP, "needs_monthly": 900_000.0, "gross_salary_annual": 9e7,
                        "retirement_contrib_pct": 100.0, "hsa_eligible": True,
                        "hsa_contrib_annual": 50_000.0})
    assert huge["SPEND_OTHER_MONTHLY"] == 20_000 and huge["YOUR_BASE_SALARY"] == s2f.SALARY_MAX
    assert huge["YOUR_401K_CONTRIBUTION"] == sf.contribution_limits(False, None, 0)["401k"]   # the year's limit
    assert huge["YOUR_HSA_CONTRIBUTION"] == s2f.CONTRIB_MAX


def test_keep_amounts_mode_gets_the_engines_sweep():
    """account_simulation invests un-spent income for any mode starting "Auto"."""
    assert KEEP_AMOUNTS_MODE.startswith("Auto")
    src = open(os.path.join(_ROOT, "retirement_sim", "account_simulation.py"), encoding="utf-8").read()
    assert 'savings_mode.startswith("Auto")' in src


def test_restore_repairs_saved_state():
    assert gs.restore(None) is None and gs.restore({"status": "nope"}) is None
    r = gs.restore({"status": "active", "step": 99, "seen": ["gs_age", 3], "checkup": "x"})
    assert r == {"status": "active", "step": 0, "seen": ["gs_age"], "checkup": None}


def test_other_state_tax_defaults_to_a_state_rate():
    from retirement_sim import config as cfg
    from utils.widget_sync import DIRECT_MAPPINGS
    assert cfg.YOUR_MARGINAL_TAX_RATE == 0.05
    assert DIRECT_MAPPINGS["st_marginal"][1](None) == 5.0


# ---------------------------------------------------------------- the walkthrough

def _setup_script():
    import os
    import sys
    sys.path[:0] = [os.environ["GS_TEST_UI"], os.path.dirname(os.environ["GS_TEST_UI"])]
    import streamlit as st
    from components import guided_setup
    if not guided_setup.started(st):
        guided_setup.begin(st, st.session_state.get("simple_inputs"))
    if guided_setup.active(st):
        guided_setup.render(st)
    elif guided_setup.skipped(st):
        guided_setup.render_banner(st)


@pytest.fixture
def wizard(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("GS_TEST_UI", UI)

    def make(simple=None, **overrides):
        at = AppTest.from_function(_setup_script, default_timeout=60)
        at.session_state["user_overrides"] = {"YOUR_AGE": 25, "PARTNER_AGE": 25,
                                              "PARTNER_401K": 7_000, "YEARS_UNTIL_FIRST_CHILD": 3,
                                              "FIRST_CHILD_MONTHLY_COST": 2_100, **overrides}
        if simple is not None:
            at.session_state["simple_inputs"] = simple
        return at.run()
    return make


def test_setup_tags_its_row_radios_as_pills_on_first_load(wizard):
    """The planner's tagger never runs while the walkthrough replaces the planner, so
    the setup page carries its own (an invisible component that adds `.mc-seg`)."""
    at = wizard()
    assert not at.exception, at.exception
    assert at.get("iframe"), "no tagger component on the setup page"


def _next(at):
    at.button(key="gs_next").click().run()
    assert not at.exception, at.exception
    return at.session_state["setup"]


def _walk_to(at, step_title):
    """Answer each step minimally until ``step_title`` is showing."""
    answers = {
        "About you": lambda: (at.number_input(key="gs_age").set_value(31),
                              at.radio(key="gs_household").set_value(gs.JUST_ME)),
        "Children": lambda: (at.number_input(key="gs_kids_have").set_value(0),
                         at.number_input(key="gs_kids_plan").set_value(0)),
        "Where you live": lambda: at.selectbox(key="gs_state").set_value("California"),
        "Your income": lambda: at.number_input(key="gs_salary").set_value(
            at.number_input(key="gs_salary").value or 70_000),
        "Your home": lambda: (at.radio(key="gs_home").set_value(gs.RENT).run(),
                              at.number_input(key="gs_rent").set_value(1_400)),
    }
    for _ in range(len(gs.STEPS)):
        title = gs.STEPS[at.session_state["setup"]["step"]].title
        if title == step_title:
            return
        if title in answers:
            answers[title]()
        _next(at)
    raise AssertionError(f"never reached {step_title}")


def test_required_answers_hold_the_step(wizard):
    at = wizard()
    assert at.session_state["setup"]["checkup"] is None
    assert at.number_input(key="gs_age").value is None            # never the sample's 25
    s = _next(at)
    assert s["step"] == 0 and s["error"] == "Enter your age to continue."
    assert any("Enter your age" in w.value for w in at.warning)


def test_a_value_typed_right_before_next_is_kept(wizard):
    at = wizard()
    at.number_input(key="gs_age").set_value(40)
    at.radio(key="gs_household").set_value(gs.JUST_ME)
    s = _next(at)                                                   # one run: edit + click
    assert s["step"] == 1 and at.session_state["user_overrides"]["YOUR_AGE"] == 40


def test_just_me_clears_the_sample_partner(wizard):
    at = wizard()
    _walk_to(at, "Children")
    ov = at.session_state["user_overrides"]
    assert ov["PARTNER_AGE"] == 0 and ov["PARTNER_401K"] == 0 and ov["FILING_STATUS"] == "Single"


def test_kids_any_number(wizard):
    """One child is one child (the old step stored a phantom second child at
    $0), and three born plus two planned are five."""
    at = wizard()
    _walk_to(at, "Children")
    assert not any("up to two" in c.value for c in at.caption)
    at.number_input(key="gs_kids_have").set_value(1).run()
    at.number_input(key="gs_kid0_age").set_value(6)
    at.number_input(key="gs_kids_plan").set_value(0)
    _next(at)
    kids = at.session_state["user_overrides"]["CHILDREN"]
    assert [(k["years_until_birth"], k["monthly_cost"]) for k in kids] == [(-6, 2_100)]
    at.button(key="gs_back").click().run()
    assert at.number_input(key="gs_kids_have").value == 1                    # answers kept
    assert at.number_input(key="gs_kid0_age").value == 6
    at.number_input(key="gs_kids_have").set_value(3).run()
    at.number_input(key="gs_kid1_age").set_value(2)
    at.number_input(key="gs_kid2_age").set_value(9)
    at.number_input(key="gs_kids_plan").set_value(2).run()
    at.number_input(key="gs_kids_in").set_value(1)
    _next(at)
    kids = at.session_state["user_overrides"]["CHILDREN"]
    assert [k["years_until_birth"] for k in kids] == [-9, -6, -2, 1, 4]       # oldest first
    assert [k["monthly_cost"] for k in kids] == [2_100] + [1_400] * 4


def test_kids_need_every_age_and_at_most_six(wizard):
    at = wizard()
    _walk_to(at, "Children")
    at.number_input(key="gs_kids_have").set_value(2).run()
    at.number_input(key="gs_kid0_age").set_value(4)
    at.number_input(key="gs_kids_plan").set_value(0)
    assert _next(at)["error"] == "Enter each child's age."
    at.number_input(key="gs_kid1_age").set_value(1)
    at.number_input(key="gs_kids_plan").set_value(5).run()
    at.number_input(key="gs_kids_in").set_value(2)
    assert "up to 6" in _next(at)["error"]


def test_checkup_answers_prefill_and_housing_comes_out_of_other(wizard):
    at = wizard(simple=CHECKUP)
    assert at.session_state["setup"]["checkup"]["needs"] == 2_600
    _walk_to(at, "Your income")
    assert at.number_input(key="gs_salary").value == 80_000
    assert any(c.value.startswith("✓ From your check-up.") for c in at.caption)
    _walk_to(at, "Saving each year")
    assert at.number_input(key="gs_401k_pct").value == 5.0
    assert at.radio(key="gs_invest").value == gs.KEEP
    _walk_to(at, "Monthly spending")
    # 2,600 needs - 1,400 rent - 600 minimum debt payments (now in the Debts section)
    assert at.session_state["user_overrides"]["SPEND_OTHER_MONTHLY"] == 600
    assert any("✓ Matches your check-up" in m.value for m in at.markdown)


def test_finishing_hands_over_to_the_planner(wizard):
    at = wizard(simple=CHECKUP)
    _walk_to(at, "All set")
    assert any("**Income:**" in m.value for m in at.markdown)
    s = _next(at)
    assert s["status"] == "done"
    assert at.session_state["ay_your_age"] == 31                    # side panel synced
    assert at.session_state["sv_mode"] == KEEP_AMOUNTS_MODE
    assert at.session_state["results"] is None and "_autorun_done" not in at.session_state


def test_skip_then_continue(wizard):
    at = wizard()
    at.button(key="gs_skip").click().run()
    assert at.session_state["setup"]["status"] == "skipped"
    assert "gs_resume" in [b.key for b in at.button]
    at.button(key="gs_resume").click().run()
    assert at.session_state["setup"]["status"] == "active"


# ---------------------------------------------------------------- the app

def _app(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("RETIREMENT_SIM_HOSTED", "1")
    # 300s like the other full-app fixtures: the switching test chains several
    # full-app runs (check-up, planner, back) at the same 60s per-run limit the
    # theme-persistence test measured past in CI (71.1s/79.2s, 2026-12-21).
    at = AppTest.from_file(APP, default_timeout=300).run()
    at.button(key="device_skip").click().run()
    return at


def test_planner_from_the_welcome_screen_starts_the_walkthrough(monkeypatch):
    at = _app(monkeypatch)
    next(b for b in at.button if b.label == "Open the retirement planner").click().run()
    assert not at.exception, at.exception
    assert at.session_state["setup"]["status"] == "active"
    assert at.session_state["setup"]["checkup"] is None
    assert not at.sidebar.children                                  # no side panel yet
    assert at.radio(key="mode_switch_full").value == "Retirement planner"


def test_switching_from_the_checkup_copies_it_and_back_keeps_both(monkeypatch):
    at = _app(monkeypatch)
    next(b for b in at.button if b.label == "Start the money check-up").click().run()
    at.number_input(key="simple_w_gross_salary_annual").set_value(91_000).run()
    at.radio(key="mode_switch_simple").set_value("Retirement planner").run()
    assert not at.exception, at.exception
    assert at.session_state["app_mode"] == "full"
    assert at.session_state["user_overrides"]["YOUR_BASE_SALARY"] == 91_000
    at.number_input(key="gs_age").set_value(29).run()
    at.radio(key="mode_switch_full").set_value("Money check-up").run()
    assert at.session_state["app_mode"] == "simple"
    assert at.number_input(key="simple_w_gross_salary_annual").value == 91_000
    at.radio(key="mode_switch_simple").set_value("Retirement planner").run()
    assert at.number_input(key="gs_age").value == 29                # walkthrough answer kept


def test_step_bar_is_not_a_progress_bar():
    """A progress bar on the page is what animations.js reads as "a simulation
    is running" (it shows the Simulating overlay)."""
    src = open(os.path.join(UI, "components", "guided_setup.py"), encoding="utf-8").read()
    assert "st.progress(" not in src and "mc-setup-bar" in src
    assert ".stProgress" in open(os.path.join(UI, "components", "animations.py"), encoding="utf-8").read()


def test_entered_values_are_labelled_your_plan():
    from components.top_bar import _resolve_names
    assert _resolve_names("Custom (keep current values)") == "Your plan"


def _savings_script():
    import os
    import sys
    sys.path[:0] = [os.environ["GS_TEST_UI"], os.path.dirname(os.environ["GS_TEST_UI"])]
    import streamlit as st
    from components import sec_savings
    sec_savings.render_body(st)


def test_keep_amounts_mode_in_the_savings_section(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("GS_TEST_UI", UI)
    at = AppTest.from_function(_savings_script, default_timeout=60)
    at.session_state["user_overrides"] = {
        "SAVINGS_MODE": KEEP_AMOUNTS_MODE, "PARTNER_AGE": 0, "YOUR_BASE_SALARY": 80_000,
        "YOUR_401K_CONTRIBUTION": 4_000, "YOUR_BROKERAGE_CONTRIBUTION": 9_999,
        "PARTNER_401K_CONTRIBUTION": 5_000}
    at.run()
    assert not at.exception, at.exception
    assert at.radio(key="sv_mode").value == KEEP_AMOUNTS_MODE
    assert at.number_input(key="sv_manual_your_401k").value == 4_000
    assert "sv_manual_your_brk" not in [n.key for n in at.number_input]   # the rest is swept
    ov = at.session_state["user_overrides"]
    assert ov["YOUR_BROKERAGE_CONTRIBUTION"] == 0 and ov["PARTNER_401K_CONTRIBUTION"] == 0


def test_single_parent_files_head_of_household(wizard):
    at = wizard()
    _walk_to(at, "Children")                                      # "Just me" on step one
    at.number_input(key="gs_kids_have").set_value(1).run()
    at.number_input(key="gs_kid0_age").set_value(7)
    at.number_input(key="gs_kids_plan").set_value(0)
    _next(at)
    assert at.session_state["user_overrides"]["FILING_STATUS"] == "Head of household"


def test_an_unanswered_question_opens_blank_after_skip_and_continue(wizard):
    """Skipping step 1 without answering, then "Continue setup", must not show
    the sample household's age as if it were the visitor's."""
    at = wizard()
    assert at.number_input(key="gs_age").value is None
    at.button(key="gs_skip").click().run()
    at.button(key="gs_resume").click().run()
    assert at.number_input(key="gs_age").value is None
    at.number_input(key="gs_age").set_value(41).run()     # an answered one does come back
    at.button(key="gs_skip").click().run()
    at.button(key="gs_resume").click().run()
    assert at.number_input(key="gs_age").value == 41


def test_retirement_age_slider_has_a_typed_box(wizard):
    """The walkthrough's one slider (key gs_target) keeps its key and gains gs_target__box."""
    at = wizard()
    _walk_to(at, "Retirement")
    assert at.slider(key="gs_target").value == at.number_input(key="gs_target__box").value
    at.number_input(key="gs_target__box").set_value(52).run()
    assert at.slider(key="gs_target").value == 52
    at.slider(key="gs_target").set_value(58).run()
    assert at.number_input(key="gs_target__box").value == 58
    at.number_input(key="gs_target__box").set_value(200).run()          # clamped to the range
    assert at.slider(key="gs_target").value == 99
    _next(at)
    assert at.session_state["user_overrides"]["TARGET_RETIREMENT_AGE"] == 99


# ---------------------------------------------------------------- QA round: setup fixes

def _kid_ov(years_until_birth=-3, cost=2_100):
    return {"years_until_birth": years_until_birth, "monthly_cost": cost, "leaves_home_age": 18,
            "college_annual_cost": 40_000, "college_years": 4, "college_funding_pct": 0.0}


def test_review_total_includes_the_children_at_home():
    ov = {"YOUR_AGE": 30, "PARTNER_AGE": 0, "SPEND_OTHER_MONTHLY": 1_000, "SPEND_RENT_MONTHLY": 1_500,
          "CHILDREN": [_kid_ov(-3, 2_100), _kid_ov(2, 1_400)]}
    line = next(l for l in gs.review_lines(ov) if l.startswith("**Spending:**"))
    assert "$4,600 a month" in line.replace("\\", "")                      # 1,000 + 1,500 + 2,100
    assert "$2,100 for children at home" in line.replace("\\", "")
    assert "Planned children add their costs" in line                       # the 2nd is not born yet


def test_review_warns_when_spending_beats_pay_after_tax():
    ov = {"YOUR_AGE": 25, "PARTNER_AGE": 0, "YOUR_BASE_SALARY": 40_000, "FILING_STATUS": "Single",
          "STATE_CHOICE": "TX", "SPEND_RENT_MONTHLY": 2_200, "SPEND_OTHER_MONTHLY": 3_300,
          "PARTNER_OTHER_MONTHLY": 0}
    assert gs.yearly_shortfall(ov) > 20_000
    assert gs.yearly_shortfall({**ov, "SPEND_RENT_MONTHLY": 800, "SPEND_OTHER_MONTHLY": 1_000}) == 0


def test_the_last_step_shows_the_shortfall_warning(wizard):
    at = wizard(YOUR_BASE_SALARY=40_000, PARTNER_AGE=0, FILING_STATUS="Single", STATE_CHOICE="TX",
                SPEND_RENT_MONTHLY=2_200, SPEND_OTHER_MONTHLY=3_300, PARTNER_OTHER_MONTHLY=0)
    at.session_state["setup"] = {**at.session_state["setup"], "step": len(gs.STEPS) - 1}
    at.run()
    assert any("more than your pay after taxes" in w.value for w in at.warning)


def test_partner_retirement_age_is_asked_and_defaults_to_together(wizard):
    at = wizard(YOUR_AGE=40, PARTNER_AGE=37, FILING_STATUS="Married filing jointly",
                TARGET_RETIREMENT_AGE=55)
    at.session_state["setup"] = {**at.session_state["setup"], "step": 8}
    at.run()
    assert at.session_state["setup"]["step"] == 8 and at.slider(key="gs_target").value == 55
    assert at.number_input(key="gs_partner_later").value == 0
    assert at.session_state["user_overrides"]["PARTNER_RETIREMENT_AGE"] is None      # retire together
    at.number_input(key="gs_partner_later").set_value(3).run()
    # you retire at 55 (partner is 52 then); three years later is the partner's 55
    assert at.session_state["user_overrides"]["PARTNER_RETIREMENT_AGE"] == 55
    assert any("they're 55" in c.value for c in at.caption)
    at.number_input(key="gs_partner_later").set_value(-2).run()
    assert at.session_state["user_overrides"]["PARTNER_RETIREMENT_AGE"] == 50
    at.number_input(key="gs_partner_later").set_value(0).run()
    assert at.session_state["user_overrides"]["PARTNER_RETIREMENT_AGE"] is None


def test_a_single_person_is_not_asked_when_their_partner_retires(wizard):
    at = wizard(PARTNER_AGE=0)
    at.session_state["setup"] = {**at.session_state["setup"], "step": 8}
    at.run()
    assert "gs_partner_later" not in [n.key for n in at.number_input]


def test_checkup_marriage_and_partner_pay_open_the_setup_questions(wizard):
    at = wizard(simple={**CHECKUP, "married": True, "partner_salary_annual": 70_000.0}, PARTNER_AGE=0)
    assert at.session_state["setup"]["checkup"]["married"] is True
    assert at.radio(key="gs_household").value == gs.SPOUSE            # offered, still needs their age
    at.number_input(key="gs_age").set_value(34)
    at.number_input(key="gs_partner_age").set_value(33)
    _next(at)
    _walk_to(at, "Your income")
    assert at.number_input(key="gs_partner_salary").value == 70_000


def test_single_checkup_does_not_prefill_a_spouse(wizard):
    at = wizard(simple=CHECKUP)
    assert at.radio(key="gs_household").value is None


def test_checkup_debts_carry_into_the_planner_and_the_review(wizard):
    at = wizard(simple=CHECKUP)
    ov = at.session_state["user_overrides"]
    assert [d["name"] for d in ov["DEBTS"]] == ["Credit card", "Car loan", "Student loan"]
    _walk_to(at, "Monthly spending")
    assert any("Debts section" in c.value for c in at.caption)
    _walk_to(at, "All set")
    line = next(m.value for m in at.markdown if "**Debts:**" in m.value)
    assert "3 debts" in line and "28,700" in line                   # 6,500 + 4,200 + 18,000 owed


def test_redoing_the_children_step_keeps_a_childs_childcare_and_its_lowered_monthly_cost(wizard):
    """Skip setup, use the typical childcare in Family, then continue setup: the Children step must
    not reset the childcare box (which would drop money from the plan)."""
    kid = {**cfg_defaults(), "years_until_birth": -2, "monthly_cost": 1_700, "childcare_monthly": 1_500}
    at = wizard(CHILDREN=[kid])
    _walk_to(at, "Children")
    at.number_input(key="gs_kids_have").set_value(1).run()
    at.number_input(key="gs_kid0_age").set_value(2)
    at.number_input(key="gs_kids_plan").set_value(0)
    _next(at)
    (kept,) = at.session_state["user_overrides"]["CHILDREN"]
    assert kept["childcare_monthly"] == 1_500 and kept["monthly_cost"] == 1_700
    assert kept["years_until_birth"] == -2


def test_children_without_childcare_still_follow_the_steps_monthly_cost(wizard):
    at = wizard(CHILDREN=[{**cfg_defaults(), "years_until_birth": -2, "monthly_cost": 900}])
    _walk_to(at, "Children")
    at.number_input(key="gs_kids_have").set_value(1).run()
    at.number_input(key="gs_kid0_age").set_value(2)
    at.number_input(key="gs_kids_plan").set_value(0)
    at.number_input(key="gs_kid_cost").set_value(1_234)
    _next(at)
    (kid,) = at.session_state["user_overrides"]["CHILDREN"]
    assert kid["monthly_cost"] == 1_234 and kid["childcare_monthly"] == 0


def cfg_defaults():
    from retirement_sim import config as cfg
    return dict(cfg.CHILD_DEFAULTS)


# ---------------------------------------------------------------- loaded data clears the banner

class _FakeSt:
    def __init__(self):
        self.session_state = {"setup": {"status": "skipped", "step": 2, "seen": [],
                                        "checkup": None},
                              "user_overrides": {}}


def test_loading_a_saved_profile_clears_the_finish_setup_banner():
    """Skip the walkthrough, then load your own saved inputs: the planner is
    set up, so the banner must go (it also persisted across refreshes)."""
    from components import save_load
    st = _FakeSt()
    assert gs.skipped(st)
    save_load._apply_restored(st, {"YOUR_AGE": 40, "YOUR_CASH": 12_345}, "mine.json")
    assert st.session_state["setup"]["status"] == "done"
    assert not gs.skipped(st)
    assert st.session_state["user_overrides"]["YOUR_CASH"] == 12_345


def test_loading_the_personal_profile_clears_the_finish_setup_banner(monkeypatch):
    from components import profile_picker
    monkeypatch.setattr(profile_picker, "PERSONAL_PROFILE_SECTIONS", {})
    st = _FakeSt()
    assert profile_picker.apply_personal_sections(st)
    assert st.session_state["setup"]["status"] == "done"
    assert not gs.skipped(st)
