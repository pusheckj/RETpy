"""Shared interactive framework: specs, isolation, branches, progress."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))

from education.framework import (  # noqa: E402
    Attempt,
    BranchChoice,
    BranchNode,
    BranchSession,
    ChartSpec,
    DecisionBranchSpec,
    ExperimentSpec,
    FrameworkError,
    InputSpec,
    KnowledgeCheckSpec,
    PredictionSpec,
    ReflectionSpec,
    plan_for_lesson,
    register_experiment,
    render_branch,
    render_experiment,
    render_prediction,
)
from education.progress import Progress  # noqa: E402


def test_prediction_evaluates_and_validates():
    spec = PredictionSpec.from_dict(
        {"prompt": "Fees?", "options": ["small", "large"],
         "correct_index": 1, "reveal": "Compounding."}, id="p1")
    assert spec.evaluate(1)[0] is True
    assert "Compounding" in spec.evaluate(0)[1]
    with pytest.raises(FrameworkError):
        PredictionSpec(id="x", prompt="?", options=("a",), correct_index=0,
                       reveal="r")
    with pytest.raises(FrameworkError):
        spec.evaluate(5)


def test_knowledge_check_and_difficulty_validation():
    check = KnowledgeCheckSpec.from_dict(
        {"question": "Q?", "options": ["a", "b"], "correct_index": 0,
         "explanation": "Because.", "difficulty": "advanced"}, id="c1")
    assert check.evaluate(0) == (True, "Correct. Because.")
    with pytest.raises(FrameworkError):
        KnowledgeCheckSpec(id="x", question="?", options=("a", "b"),
                           correct_index=0, explanation="e",
                           difficulty="expert")


def test_chart_validation_and_coercion():
    with pytest.raises(FrameworkError):
        ChartSpec(id="c", title="t", series={"a": [1], "b": [1, 2]})
    chart = ChartSpec.from_result("c", "t", {"a": [1.0], "b": [2.0]})
    assert chart.kind == "bar"
    assert ChartSpec.from_result("c", "t", {}) is None


def test_experiment_isolation_clamping_and_assumptions():
    seen = {}

    def compute(values):
        seen.update(values)
        values["balance"] = -999  # must not reach the caller
        return {"metrics": [("End", "$1")],
                "series": {"Path": [values["balance"] if False else 1, 2]},
                "note": "n"}

    register_experiment("test-fw-growth", compute)
    with pytest.raises(FrameworkError):
        register_experiment("test-fw-growth", compute)
    spec = ExperimentSpec(
        id="e1", title="Growth", compute_id="test-fw-growth",
        inputs=(InputSpec(name="balance", label="Balance", default=100,
                          minimum=0, maximum=1000),),
        assumptions=("Teaching formula.",))
    caller = {"balance": 5000}
    result = spec.run(caller)
    assert caller == {"balance": 5000}          # caller untouched
    assert seen["balance"] == 1000              # clamped to maximum
    assert result.assumptions == ("Teaching formula.",)
    assert result.chart is not None and result.chart.kind == "line"
    with pytest.raises(FrameworkError):
        ExperimentSpec(id="e2", title="t", compute_id="nope",
                       inputs=()).run({})


def _branch():
    return DecisionBranchSpec(
        id="b1", title="Crash", start="a",
        nodes={
            "a": BranchNode(id="a", prompt="Market falls 20%.",
                            choices=(
                                BranchChoice("Sell", "sold", "Locks in loss."),
                                BranchChoice("Hold", "held", "Stays invested."))),
            "sold": BranchNode(id="sold", prompt="", outcome="Missed recovery."),
            "held": BranchNode(id="held", prompt="", outcome="Recovered."),
        })


def test_branch_session_walk_reset_and_validation():
    session = BranchSession(_branch())
    assert not session.done
    choice = session.choose(1)
    assert choice.consequence == "Stays invested."
    assert session.done and session.node.outcome == "Recovered."
    with pytest.raises(FrameworkError):
        session.choose(0)
    session.reset()
    assert session.node_id == "a" and session.history == []
    with pytest.raises(FrameworkError):  # dangling target
        DecisionBranchSpec(id="bad", title="t", start="a", nodes={
            "a": BranchNode(id="a", prompt="?", choices=(
                BranchChoice("x", "missing"),))})
    with pytest.raises(FrameworkError):  # unreachable node
        DecisionBranchSpec(id="bad2", title="t", start="a", nodes={
            "a": BranchNode(id="a", prompt="?", outcome="end"),
            "b": BranchNode(id="b", prompt="?", outcome="end")})


def test_reflection_validation():
    spec = ReflectionSpec(id="r1", prompt="What will you check?")
    assert spec.validate("")[0] is False
    assert spec.validate("My cash reserve.")[0] is True


def test_plan_for_existing_and_enriched_lesson():
    lesson = {
        "id": "l1", "difficulty": "intermediate",
        "knowledge_checks": [{"question": "Q?", "options": ["a", "b"],
                              "correct_index": 1, "explanation": "E."}],
        "experiment": {"inputs": [{"name": "balance", "label": "Balance",
                                   "default": 10, "minimum": 0,
                                   "maximum": 100}]},
        "prediction": {"prompt": "P?", "options": ["a", "b"],
                       "correct_index": 0, "reveal": "R."},
        "reflection": {"prompt": "Reflect?"},
    }
    plan = plan_for_lesson(lesson)
    assert plan.difficulty == "intermediate"
    assert plan.prediction.id == "l1-prediction"
    assert plan.checks[0].correct_index == 1
    assert plan.experiment_inputs[0].widget == "slider"
    assert plan.reflection.prompt == "Reflect?"
    bare = plan_for_lesson({"id": "l2"})
    assert bare.prediction is None and bare.checks == ()


def test_progress_attempt_counts_round_trip_and_legacy():
    progress = Progress()
    progress.record_attempt(Attempt("l1-prediction", "prediction", True))
    progress.record_attempt(Attempt("l1-prediction", "prediction", False))
    restored = Progress.from_json(progress.to_json())
    assert restored.interaction_attempts == {"l1-prediction": 2}
    assert restored.interaction_correct == {"l1-prediction": 1}
    legacy = Progress.from_json('{"version": 1, "lessons_completed": ["l1"]}')
    assert legacy.lessons_completed == {"l1"}
    assert legacy.interaction_attempts == {}


class _FakeSt:
    """Minimal Streamlit stand-in recording rendered text."""

    def __init__(self, radio_choice=None):
        self.radio_choice = radio_choice
        self.session_state = {}
        self.text = []
        self.metrics = []

    def markdown(self, text, **kw):
        self.text.append(str(text))

    def caption(self, text, **kw):
        self.text.append(str(text))

    def radio(self, label, options, index=None, key=None):
        return self.radio_choice

    def slider(self, label, **kw):
        return kw["value"]

    def number_input(self, label, **kw):
        return kw["value"]

    def metric(self, label, value):
        self.metrics.append((label, value))

    def line_chart(self, data):
        self.text.append(f"line:{sorted(data)}")

    def bar_chart(self, data):
        self.text.append(f"bar:{sorted(data)}")

    def button(self, label, key=None):
        return False

    def text_area(self, label, **kw):
        return ""


def test_renderers_escape_dollars_and_report_attempts():
    attempts = []
    spec = PredictionSpec(id="p9", prompt="Is $500,000 enough?",
                          options=["Yes", "No"], correct_index=1,
                          reveal="Depends on spending.")
    st = _FakeSt(radio_choice="No")
    assert render_prediction(st, spec, on_attempt=attempts.append) is True
    assert any("\\$500,000" in t for t in st.text)  # escaped, no math span
    assert attempts[0].kind == "prediction" and attempts[0].correct

    register_experiment("test-fw-render", lambda v: {
        "metrics": [("End", "$2")], "series": {"P": [1, 2]}, "note": "Done."})
    exp = ExperimentSpec(
        id="e9", title="Try", compute_id="test-fw-render",
        inputs=(InputSpec(name="x", label="X", default=1, minimum=0,
                          maximum=10),),
        assumptions=("Illustrative.",))
    st2 = _FakeSt()
    render_experiment(st2, exp, on_attempt=attempts.append)
    assert st2.metrics == [("End", "\\$2")]
    assert any("Assumption: Illustrative." in t for t in st2.text)
    assert attempts[-1].kind == "experiment"

    st3 = _FakeSt(radio_choice="Hold")
    session = render_branch(st3, _branch(), on_attempt=attempts.append)
    assert session.done
    assert attempts[-1].kind == "branch"
