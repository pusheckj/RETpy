"""Reusable interactive-lesson framework for RETpy Learn.

One shared interface for every interactive experience — lessons, the
Retirement Challenge, and the experiment laboratories — so specialist
workstreams build content, not new plumbing:

- ``PredictionSpec``      predict before the answer is revealed
- ``KnowledgeCheckSpec``  question, options, explanation (existing content)
- ``ChartSpec``           labelled series + alt text + assumptions
- ``ExperimentSpec``      inputs -> registered compute -> metrics/chart/note
- ``DecisionBranchSpec``  choice nodes with consequences (Challenge-ready)
- ``ReflectionSpec``      a short written reflection prompt

Rules every consumer inherits:

- Specs are data (dataclasses / plain dicts). Validation fails loudly at
  build time, never mid-render.
- Compute functions are registered by id and receive a deep copy of the
  input values; they cannot mutate the caller's dict, the seed, or the
  user's plan. Results carry their assumptions so the UI always shows
  them next to the numbers.
- Financial math belongs to the existing RETpy engines or to a labelled
  teaching formula registered by its owner — never invented in a renderer.
- Renderers take ``st`` explicitly, escape all text through
  ``education.md.esc`` (literal ``$``), and report attempts through an
  optional callback so progress tracking stays in one place.
- Difficulty is metadata (beginner/intermediate/advanced), never a gate.

See ``docs/LEARN_ARCHITECTURE.md`` for ownership and integration points.
"""
from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from education.md import esc

DIFFICULTIES = ("beginner", "intermediate", "advanced")
INTERACTION_KINDS = (
    "prediction", "knowledge_check", "chart", "experiment", "branch",
    "reflection",
)


class FrameworkError(ValueError):
    """Raised when an interactive spec is malformed."""


def _difficulty(value: Any) -> str:
    value = str(value or "beginner").lower()
    if value not in DIFFICULTIES:
        raise FrameworkError(
            f"difficulty must be one of {DIFFICULTIES}, got {value!r}")
    return value


def _options(options: Sequence[Any], correct: Any, where: str) -> tuple[str, ...]:
    opts = tuple(str(o) for o in (options or ()))
    if len(opts) < 2:
        raise FrameworkError(f"{where}: needs at least two options")
    if not isinstance(correct, int) or not 0 <= correct < len(opts):
        raise FrameworkError(f"{where}: correct_index out of range")
    return opts


@dataclass(frozen=True)
class Attempt:
    """One recorded interaction; progress stores counts, not answers."""

    interaction_id: str
    kind: str
    correct: bool | None = None

    def __post_init__(self):
        if self.kind not in INTERACTION_KINDS:
            raise FrameworkError(f"unknown interaction kind {self.kind!r}")


class AttemptRecorder(Protocol):
    def __call__(self, attempt: Attempt) -> None: ...


# --------------------------------------------------------------------------
# Predictions and knowledge checks
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class PredictionSpec:
    """Ask for a prediction; reveal the answer only after a choice."""

    id: str
    prompt: str
    options: tuple[str, ...]
    correct_index: int
    reveal: str
    difficulty: str = "beginner"

    def __post_init__(self):
        object.__setattr__(self, "options",
                           _options(self.options, self.correct_index, self.id))
        object.__setattr__(self, "difficulty", _difficulty(self.difficulty))
        if not self.prompt or not self.reveal:
            raise FrameworkError(f"{self.id}: prompt and reveal are required")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, id: str) -> PredictionSpec:
        return cls(
            id=str(data.get("id") or id),
            prompt=str(data.get("prompt") or data.get("question") or ""),
            options=tuple(data.get("options") or ()),
            correct_index=data.get("correct_index"),
            reveal=str(data.get("reveal") or data.get("explanation") or ""),
            difficulty=data.get("difficulty", "beginner"),
        )

    def evaluate(self, chosen_index: int) -> tuple[bool, str]:
        if not 0 <= chosen_index < len(self.options):
            raise FrameworkError("chosen_index out of range")
        correct = chosen_index == self.correct_index
        lead = "Right." if correct else "Not quite — that is the point of predicting."
        return correct, f"{lead} {self.reveal}".strip()


@dataclass(frozen=True)
class KnowledgeCheckSpec:
    id: str
    question: str
    options: tuple[str, ...]
    correct_index: int
    explanation: str
    difficulty: str = "beginner"

    def __post_init__(self):
        object.__setattr__(self, "options",
                           _options(self.options, self.correct_index, self.id))
        object.__setattr__(self, "difficulty", _difficulty(self.difficulty))
        if not self.question or not self.explanation:
            raise FrameworkError(f"{self.id}: question and explanation required")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, id: str) -> KnowledgeCheckSpec:
        return cls(
            id=str(data.get("id") or id),
            question=str(data.get("question") or ""),
            options=tuple(data.get("options") or ()),
            correct_index=data.get("correct_index"),
            explanation=str(data.get("explanation") or ""),
            difficulty=data.get("difficulty", "beginner"),
        )

    def evaluate(self, chosen_index: int) -> tuple[bool, str]:
        if not 0 <= chosen_index < len(self.options):
            raise FrameworkError("chosen_index out of range")
        correct = chosen_index == self.correct_index
        verdict = "Correct." if correct else "Not quite."
        return correct, f"{verdict} {self.explanation}".strip()


# --------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class ChartSpec:
    """Labelled series with a text alternative; meaning never color-only."""

    id: str
    title: str
    series: Mapping[str, Sequence[float]]
    kind: str = "line"  # line | bar
    x_label: str = ""
    y_label: str = ""
    alt_text: str = ""
    assumptions: tuple[str, ...] = ()

    def __post_init__(self):
        if self.kind not in ("line", "bar"):
            raise FrameworkError(f"{self.id}: chart kind must be line or bar")
        if not self.series:
            raise FrameworkError(f"{self.id}: chart needs at least one series")
        lengths = {len(v) for v in self.series.values()}
        if len(lengths) != 1 or 0 in lengths:
            raise FrameworkError(f"{self.id}: series must share a non-zero length")
        for name, values in self.series.items():
            for v in values:
                if not isinstance(v, int | float) or isinstance(v, bool):
                    raise FrameworkError(f"{self.id}: series {name!r} not numeric")

    @classmethod
    def from_result(cls, id: str, title: str, series, *,
                    assumptions=()) -> ChartSpec | None:
        """Build from an experiment/diagram series dict; None if unusable."""
        try:
            clean = {str(k): [float(x) for x in v]
                     for k, v in dict(series or {}).items() if v}
            kind = "bar" if clean and max(len(v) for v in clean.values()) == 1 \
                else "line"
            return cls(id=id, title=title, series=clean, kind=kind,
                       assumptions=tuple(assumptions))
        except (FrameworkError, TypeError, ValueError):
            return None


# --------------------------------------------------------------------------
# Experiments
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class InputSpec:
    name: str
    label: str
    default: float
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    widget: str = "slider"  # slider | number
    help: str = ""

    def __post_init__(self):
        if self.widget not in ("slider", "number"):
            raise FrameworkError(f"{self.name}: widget must be slider or number")
        if self.minimum is not None and self.maximum is not None \
                and self.minimum > self.maximum:
            raise FrameworkError(f"{self.name}: minimum above maximum")
        if self.widget == "slider" and (self.minimum is None
                                        or self.maximum is None):
            raise FrameworkError(f"{self.name}: sliders need min and max")

    def clamp(self, value: Any) -> float:
        try:
            v = float(value)
        except (TypeError, ValueError):
            v = float(self.default)
        if self.minimum is not None:
            v = max(float(self.minimum), v)
        if self.maximum is not None:
            v = min(float(self.maximum), v)
        return v

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InputSpec:
        lo, hi = data.get("minimum"), data.get("maximum")
        return cls(
            name=str(data["name"]),
            label=str(data.get("label") or data["name"]),
            default=float(data.get("default") or 0),
            minimum=float(lo) if lo is not None else None,
            maximum=float(hi) if hi is not None else None,
            step=float(data["step"]) if data.get("step") else None,
            widget=str(data.get("widget")
                       or ("slider" if lo is not None and hi is not None
                           else "number")),
            help=str(data.get("help") or ""),
        )


@dataclass(frozen=True)
class ExperimentResult:
    metrics: tuple[tuple[str, str], ...] = ()
    chart: ChartSpec | None = None
    note: str = ""
    assumptions: tuple[str, ...] = ()

    @classmethod
    def coerce(cls, raw: Any, *, id: str, title: str) -> ExperimentResult:
        """Accept the existing {metrics, series, note} dict shape."""
        if isinstance(raw, cls):
            return raw
        if not isinstance(raw, Mapping):
            raise FrameworkError(f"{id}: compute must return a result dict")
        assumptions = tuple(str(a) for a in (raw.get("assumptions") or ()))
        return cls(
            metrics=tuple((str(k), str(v)) for k, v in raw.get("metrics") or ()),
            chart=ChartSpec.from_result(id, title, raw.get("series"),
                                        assumptions=assumptions),
            note=str(raw.get("note") or ""),
            assumptions=assumptions,
        )


@dataclass(frozen=True)
class ExperimentSpec:
    """Inputs plus a registered compute id; values are always a copy."""

    id: str
    title: str
    inputs: tuple[InputSpec, ...]
    compute_id: str
    instructions: str = ""
    observe: str = ""
    assumptions: tuple[str, ...] = ()
    difficulty: str = "beginner"

    def __post_init__(self):
        object.__setattr__(self, "difficulty", _difficulty(self.difficulty))
        names = [i.name for i in self.inputs]
        if len(names) != len(set(names)):
            raise FrameworkError(f"{self.id}: duplicate input names")

    def defaults(self, seed: Mapping[str, Any] | None = None) -> dict[str, float]:
        seed = seed or {}
        return {i.name: i.clamp(seed.get(i.name, i.default))
                for i in self.inputs}

    def run(self, values: Mapping[str, Any] | None = None) -> ExperimentResult:
        compute = get_experiment_compute(self.compute_id)
        # Deep copy + clamp: compute can never reach the caller's dict,
        # the profile seed, or out-of-range values.
        clean = self.defaults(copy.deepcopy(dict(values or {})))
        result = ExperimentResult.coerce(
            compute(clean), id=self.id, title=self.title)
        if self.assumptions and not result.assumptions:
            result = ExperimentResult(
                metrics=result.metrics, chart=result.chart, note=result.note,
                assumptions=self.assumptions)
        return result


_COMPUTE: dict[str, Callable[[dict], Any]] = {}


def register_experiment(compute_id: str,
                        fn: Callable[[dict], Any], *,
                        replace: bool = False) -> None:
    if compute_id in _COMPUTE and not replace:
        raise FrameworkError(f"experiment compute {compute_id!r} already registered")
    _COMPUTE[compute_id] = fn


def get_experiment_compute(compute_id: str) -> Callable[[dict], Any]:
    try:
        return _COMPUTE[compute_id]
    except KeyError:
        raise FrameworkError(
            f"no experiment compute registered as {compute_id!r}") from None


def registered_experiments() -> tuple[str, ...]:
    return tuple(sorted(_COMPUTE))


# --------------------------------------------------------------------------
# Decision branches (Retirement Challenge and lesson branches)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class BranchChoice:
    label: str
    next_node: str
    consequence: str = ""


@dataclass(frozen=True)
class BranchNode:
    id: str
    prompt: str
    choices: tuple[BranchChoice, ...] = ()
    outcome: str = ""  # terminal nodes carry an outcome, no choices

    @property
    def terminal(self) -> bool:
        return not self.choices


@dataclass(frozen=True)
class DecisionBranchSpec:
    id: str
    title: str
    start: str
    nodes: Mapping[str, BranchNode]
    difficulty: str = "beginner"
    assumptions: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "difficulty", _difficulty(self.difficulty))
        if self.start not in self.nodes:
            raise FrameworkError(f"{self.id}: start node {self.start!r} missing")
        for node in self.nodes.values():
            if node.terminal and not node.outcome:
                raise FrameworkError(f"{self.id}: terminal {node.id!r} needs outcome")
            for choice in node.choices:
                if choice.next_node not in self.nodes:
                    raise FrameworkError(
                        f"{self.id}: {node.id!r} points at missing "
                        f"{choice.next_node!r}")
        # Every node reachable from start; no dead content.
        seen, stack = set(), [self.start]
        while stack:
            nid = stack.pop()
            if nid in seen:
                continue
            seen.add(nid)
            stack.extend(c.next_node for c in self.nodes[nid].choices)
        if seen != set(self.nodes):
            raise FrameworkError(
                f"{self.id}: unreachable nodes {sorted(set(self.nodes) - seen)}")


@dataclass
class BranchSession:
    """Mutable walk through a DecisionBranchSpec; pure, testable, resettable."""

    spec: DecisionBranchSpec
    node_id: str = field(init=False)
    history: list[tuple[str, str]] = field(default_factory=list, init=False)

    def __post_init__(self):
        self.node_id = self.spec.start

    @property
    def node(self) -> BranchNode:
        return self.spec.nodes[self.node_id]

    @property
    def done(self) -> bool:
        return self.node.terminal

    def choose(self, index: int) -> BranchChoice:
        if self.done:
            raise FrameworkError("branch already finished; reset to replay")
        if not 0 <= index < len(self.node.choices):
            raise FrameworkError("choice index out of range")
        choice = self.node.choices[index]
        self.history.append((self.node_id, choice.label))
        self.node_id = choice.next_node
        return choice

    def reset(self) -> None:
        self.node_id = self.spec.start
        self.history.clear()


# --------------------------------------------------------------------------
# Reflection
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class ReflectionSpec:
    id: str
    prompt: str
    placeholder: str = "A sentence or two is enough."
    min_chars: int = 1

    def __post_init__(self):
        if not self.prompt:
            raise FrameworkError(f"{self.id}: reflection prompt required")

    def validate(self, text: Any) -> tuple[bool, str]:
        text = str(text or "").strip()
        if len(text) < self.min_chars:
            return False, "Write a little before moving on."
        return True, "Noted. Reflections stay in this session only."


# --------------------------------------------------------------------------
# Lesson plan: assemble components from existing lesson content
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class LessonInteractionPlan:
    lesson_id: str
    difficulty: str
    prediction: PredictionSpec | None
    checks: tuple[KnowledgeCheckSpec, ...]
    experiment_inputs: tuple[InputSpec, ...]
    branch: DecisionBranchSpec | None
    reflection: ReflectionSpec | None


def _branch_from_dict(data: Mapping[str, Any], *, id: str) -> DecisionBranchSpec:
    nodes = {}
    for raw in data.get("nodes") or ():
        choices = tuple(
            BranchChoice(label=str(c["label"]), next_node=str(c["next"]),
                         consequence=str(c.get("consequence") or ""))
            for c in raw.get("choices") or ())
        nodes[str(raw["id"])] = BranchNode(
            id=str(raw["id"]), prompt=str(raw.get("prompt") or ""),
            choices=choices, outcome=str(raw.get("outcome") or ""))
    return DecisionBranchSpec(
        id=str(data.get("id") or id), title=str(data.get("title") or ""),
        start=str(data.get("start") or ""), nodes=nodes,
        difficulty=data.get("difficulty", "beginner"),
        assumptions=tuple(str(a) for a in data.get("assumptions") or ()))


def plan_for_lesson(lesson: Mapping[str, Any]) -> LessonInteractionPlan:
    """Optional content fields light up components; absence is normal.

    Content may add ``prediction``, ``branch``, ``reflection`` and
    ``difficulty`` dicts/values to a lesson; existing lessons plan to
    their knowledge checks + experiment inputs with no content change.
    """
    lid = str(lesson.get("id") or "lesson")
    prediction = None
    if isinstance(lesson.get("prediction"), Mapping):
        prediction = PredictionSpec.from_dict(
            lesson["prediction"], id=f"{lid}-prediction")
    branch = None
    if isinstance(lesson.get("branch"), Mapping):
        branch = _branch_from_dict(lesson["branch"], id=f"{lid}-branch")
    reflection = None
    if isinstance(lesson.get("reflection"), Mapping):
        raw = lesson["reflection"]
        reflection = ReflectionSpec(
            id=str(raw.get("id") or f"{lid}-reflection"),
            prompt=str(raw.get("prompt") or ""),
            placeholder=str(raw.get("placeholder")
                            or "A sentence or two is enough."))
    experiment = lesson.get("experiment")
    inputs = ()
    if isinstance(experiment, Mapping):
        inputs = tuple(InputSpec.from_dict(f)
                       for f in experiment.get("inputs") or ())
    return LessonInteractionPlan(
        lesson_id=lid,
        difficulty=_difficulty(lesson.get("difficulty", "beginner")),
        prediction=prediction,
        checks=tuple(
            KnowledgeCheckSpec.from_dict(c, id=f"{lid}-check-{i}")
            for i, c in enumerate(lesson.get("knowledge_checks") or ())),
        experiment_inputs=inputs,
        branch=branch,
        reflection=reflection,
    )


# --------------------------------------------------------------------------
# Renderers (st passed in; all text escaped; attempts reported)
# --------------------------------------------------------------------------

def _record(on_attempt, attempt: Attempt) -> None:
    if on_attempt is not None:
        on_attempt(attempt)


def render_prediction(st, spec: PredictionSpec, *,
                      on_attempt: AttemptRecorder | None = None) -> bool | None:
    """Returns correctness once chosen, else None. Reveal stays hidden."""
    st.markdown(f"**Predict first.** {esc(spec.prompt)}")
    options = [esc(o) for o in spec.options]
    choice = st.radio("Your prediction", options, index=None,
                      key=f"predict-{spec.id}")
    if choice is None:
        st.caption("Choose one — then see what actually happens.")
        return None
    correct, feedback = spec.evaluate(options.index(choice))
    st.markdown(esc(feedback))
    _record(on_attempt, Attempt(spec.id, "prediction", correct))
    return correct


def render_knowledge_check(st, spec: KnowledgeCheckSpec, *, number: int = 1,
                           on_attempt: AttemptRecorder | None = None,
                           ) -> bool | None:
    st.markdown(f"**Question {number}.** {esc(spec.question)}")
    options = [esc(o) for o in spec.options]
    choice = st.radio("Choose one answer", options, index=None,
                      key=f"check-{spec.id}")
    if choice is None:
        return None
    correct, feedback = spec.evaluate(options.index(choice))
    st.markdown(esc(feedback))
    _record(on_attempt, Attempt(spec.id, "knowledge_check", correct))
    return correct


def render_chart(st, spec: ChartSpec) -> None:
    if spec.title:
        st.markdown(f"**{esc(spec.title)}**")
    data = {esc(name): list(values) for name, values in spec.series.items()}
    if spec.kind == "bar":
        st.bar_chart(data)
    else:
        st.line_chart(data)
    if spec.alt_text:
        st.caption(esc(spec.alt_text))
    for assumption in spec.assumptions:
        st.caption(esc(f"Assumption: {assumption}"))


def render_experiment(st, spec: ExperimentSpec, *,
                      seed: Mapping[str, Any] | None = None,
                      on_attempt: AttemptRecorder | None = None,
                      ) -> ExperimentResult:
    """Inputs -> registered compute -> metrics, chart, note, assumptions."""
    if spec.title:
        st.markdown(f"**{esc(spec.title)}**")
    if spec.instructions:
        st.markdown(esc(spec.instructions))
    st.caption("Hypothetical. It cannot change your saved plan.")
    defaults = spec.defaults(seed)
    values = {}
    for inp in spec.inputs:
        key = f"exp-{spec.id}-{inp.name}"
        if inp.widget == "slider":
            values[inp.name] = st.slider(
                esc(inp.label), min_value=float(inp.minimum),
                max_value=float(inp.maximum), value=defaults[inp.name],
                step=float(inp.step) if inp.step else None, key=key,
                help=esc(inp.help) or None)
        else:
            values[inp.name] = st.number_input(
                esc(inp.label), value=defaults[inp.name],
                min_value=float(inp.minimum) if inp.minimum is not None else None,
                max_value=float(inp.maximum) if inp.maximum is not None else None,
                step=float(inp.step) if inp.step else None, key=key,
                help=esc(inp.help) or None)
    result = spec.run(values)
    for label, value in result.metrics:
        st.metric(esc(label), esc(value))
    if result.chart is not None:
        render_chart(st, result.chart)
    if result.note:
        st.markdown(esc(result.note))
    for assumption in result.assumptions:
        st.caption(esc(f"Assumption: {assumption}"))
    if spec.observe:
        st.markdown(f"**What to observe:** {esc(spec.observe)}")
    _record(on_attempt, Attempt(spec.id, "experiment"))
    return result


def render_branch(st, spec: DecisionBranchSpec, *,
                  on_attempt: AttemptRecorder | None = None) -> BranchSession:
    """Session-state backed walk; choices show consequences immediately."""
    state_key = f"branch-{spec.id}"
    session = st.session_state.get(state_key)
    if not isinstance(session, BranchSession) or session.spec is not spec:
        session = BranchSession(spec)
        st.session_state[state_key] = session
    if spec.title:
        st.markdown(f"**{esc(spec.title)}**")
    for assumption in spec.assumptions:
        st.caption(esc(f"Assumption: {assumption}"))
    node = session.node
    st.markdown(esc(node.prompt))
    if session.done:
        st.markdown(esc(node.outcome))
        if st.button("Play again", key=f"branch-reset-{spec.id}"):
            session.reset()
        return session
    labels = [esc(c.label) for c in node.choices]
    choice = st.radio("Your decision", labels, index=None,
                      key=f"branch-choice-{spec.id}-{node.id}")
    if choice is not None:
        picked = session.choose(labels.index(choice))
        if picked.consequence:
            st.markdown(esc(picked.consequence))
        _record(on_attempt, Attempt(spec.id, "branch"))
        if session.done:
            st.markdown(esc(session.node.outcome))
    return session


def render_reflection(st, spec: ReflectionSpec, *,
                      on_attempt: AttemptRecorder | None = None) -> bool:
    st.markdown(f"**Reflect.** {esc(spec.prompt)}")
    text = st.text_area("Your reflection", placeholder=esc(spec.placeholder),
                        key=f"reflect-{spec.id}")
    ok, message = spec.validate(text)
    if text:
        st.caption(esc(message))
        if ok:
            _record(on_attempt, Attempt(spec.id, "reflection"))
    return ok
