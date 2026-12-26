# RETpy Learn — interactive architecture

Audit baseline (2026-12-26, on the Learn-seeding fix): 10 modules / 42
lessons as data dicts (`content_mvp.py`, `content_mvp2.py`), validated by
`registry.py`; progress in `progress.py` (one JSON extra, browser-mirrored);
real diagrams for every lesson (`diagrams.py`); 11 lessons mapped to
engine-backed exercises (`exercises.py`), the other 31 on labelled teaching
calculators (`interactive.py`), all seeded from entered values with
hide-amounts disabling seeding; sandbox isolated from the saved plan.
Education test baseline: 106 passed (`pytest tests/ -k education`).

Limitations this framework removes: knowledge checks were rendered ad hoc,
experiments had no shared input/result/assumption contract, and there was
no prediction, decision-branch, or reflection component for the Retirement
Challenge and laboratories to reuse.

## Shared framework (`ui/education/framework.py`)

| Component | Spec | Renderer | Notes |
|---|---|---|---|
| Prediction | `PredictionSpec` | `render_prediction` | Reveal hidden until a choice |
| Knowledge check | `KnowledgeCheckSpec` | `render_knowledge_check` | Same shape as existing content |
| Chart | `ChartSpec` | `render_chart` | Labelled series, alt text, assumptions |
| Experiment | `ExperimentSpec` + `InputSpec` | `render_experiment` | Compute registered by id |
| Decision branch | `DecisionBranchSpec` + `BranchSession` | `render_branch` | Challenge-ready state machine |
| Reflection | `ReflectionSpec` | `render_reflection` | Session-only text, never persisted |

Contracts every workstream inherits:

- **Specs are data.** Build from dicts (`from_dict`) or dataclasses;
  validation raises `FrameworkError` at build time (bad options, dangling
  branch nodes, unreachable nodes, slider without bounds, unknown
  difficulty).
- **Compute registry.** `register_experiment(id, fn)` once at import;
  duplicate ids raise. `ExperimentSpec.run(values)` deep-copies and clamps
  inputs, so compute cannot mutate the caller's dict, the profile seed, or
  the saved plan. Results coerce from the existing
  `{metrics, series, note}` dict shape and always carry `assumptions`,
  rendered next to the numbers.
- **No competing formulas.** Lab/Challenge compute calls the RETpy engine
  (`retirement_sim/`) or is a labelled teaching formula owned by that
  workstream. Renderers never calculate.
- **Attempts.** Renderers report `Attempt(id, kind, correct)` through an
  optional callback. `Progress.record_attempt` stores counts only — never
  chosen answers or reflection text — and round-trips in the existing
  persisted JSON (older payloads load unchanged).
- **Difficulty** (`beginner`/`intermediate`/`advanced`) is metadata on
  specs and lessons, never a navigation gate.
- **Text safety.** All rendered text passes `education.md.esc` (literal
  `$`); meaning never by color alone; charts carry alt text.

## Curriculum integration

`plan_for_lesson(lesson)` assembles a `LessonInteractionPlan` from existing
content with no content change (knowledge checks + experiment inputs).
Optional lesson fields light up more, in place:

```python
"prediction": {"prompt": "...", "options": [...], "correct_index": 1,
               "reveal": "..."},
"branch": {"title": "...", "start": "a", "assumptions": [...],
           "nodes": [{"id": "a", "prompt": "...",
                      "choices": [{"label": "...", "next": "b",
                                   "consequence": "..."}]},
                     {"id": "b", "prompt": "...", "outcome": "..."}]},
"reflection": {"prompt": "..."},
"difficulty": "intermediate",
```

`lesson_view.render_lesson` renders prediction before the visualization
reveal, branch after the experiment, reflection before the summary, and
forwards attempts to the dashboard's progress recorder. Missing or
malformed optional fields degrade to the current lesson, never a crash.

## Ownership for parallel workstreams

| Workstream | Owns | Builds on |
|---|---|---|
| 1 Architecture/integration | `framework.py`, `progress.py`, this doc | — |
| 2 Lesson framework content | lesson `prediction`/`branch`/`reflection` fields | `plan_for_lesson` |
| 3 Retirement Challenge | new `challenge.py` scenario + nodes | `DecisionBranchSpec`, `BranchSession` |
| 4 Laboratories | new `labs.py`, registered computes | `ExperimentSpec`, engine calls |
| 5 UX/navigation | `dashboard.py`, `lesson_view.py`, CSS | renderers, `Progress.summary` |
| 6 QA/validation | tests, independent expected values | spec validation, attempt counts |

Shared-interface changes go through workstream 1; everyone else adds
content/compute behind the existing specs.

## Assumptions and limits

- Framework charts use Streamlit native charts (no new dependency);
  lesson diagrams keep Plotly via `diagrams.py`.
- Branch state lives in session state; progress counts persist, branch
  position does not (resume = last lesson, as today).
- Reflection text is intentionally not persisted (privacy).
