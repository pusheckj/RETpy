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

## Rebuild: 6 sections, 15 topics, 5 flagship tools (2026-12-26)

Product: "Retirement, understood." Understand / Explore / Evaluate per
topic; decisions first; tangible models over quizzes. No mandatory quiz,
score, or completion gate anywhere in the new navigation.

| Piece | File | Contract |
|---|---|---|
| Catalog | `ui/education/topics.py` | `SECTIONS` (6), `TOPICS` (15 numbered + 5 unnumbered protection reference topics), `TOOLS` (5 flagship), `SUBJECTS` (dashboard doors), `validate_catalog()` |
| Topic template | `ui/education/topic_view.py` | `render_topic(st, topic, analysis=None, detail=None, on_navigate=None, legacy_titles=None)`: eyebrow, question, Why this matters, Explore the impact, What to examine, Interpretation, Further detail, Related topics |
| Shared tool layout | `ui/education/tool_layout.py` | `render_tool_layout(st, title, purpose, key_output, assumptions, analysis, results, detail, stacked=False)`; `Assumption` provenance (`InputSource.USER/RETPY/ILLUSTRATIVE`); `DollarBasis` nominal vs today's dollars; `probability_caption(n)` |
| Dashboard | `ui/education/dashboard.py` | Start here, Continue exploring (last topic), Explore by subject, topic picker, topic view; labs/sandbox/challenge and the previous lessons (reference library) below |
| Progress | `ui/education/progress.py` | Schema v3 adds `last_topic_id`/`last_tool_id`; v1/v2 payloads load unchanged |

Tool registration (Agents 3-5): implement the renderer in the module named
by `ToolSpec.module_hint` (`education.income_planner`,
`education.stress_tester`, `education.tax_lab`,
`education.healthcare_planner`, `education.resilience`), render through
`render_tool_layout`, and call
`topics.register_tool_renderer(tool_id, renderer)` where
`renderer(st, topic)` draws the analysis slot. Duplicate registration
raises. Until a tool registers, its topics state purpose/inputs/outputs
and show no illustrative results. Tool ids: `income-planner` (topics
1-6; opening view is the Financial Overview), `stress-tester` (7-9),
`tax-withdrawal-lab` (10-12), `healthcare-longevity-planner` (13-14),
`resilience-analyzer` (15 + protection).

Content (Agent 2): topic prose lives on `Topic` fields (`question`,
`context`, `examine`, `interpretation`, `key_output`) in `topics.py`;
rewrite there, keeping ids/numbers/tool links. Every topic lists
`legacy_lessons` covering its ground — all 42 existing lessons are mapped
(test-enforced) — so the reference library can be retired topic by topic
as tools land, not in one flag day.

Modelling rules tools inherit: identical starting conditions when
comparing strategies; nominal vs real dollars always labelled
(`basis_caption`); guaranteed vs variable income distinguished; Monte
Carlo shown with simulation count and never as certainty
(`probability_caption`); simplifications state what is omitted; tax rules
behind versioned, testable functions with the tax year visible; inputs
labelled user-provided / RETpy-derived / illustrative; experiments never
mutate the saved plan (seed read-only, hide-amounts disables seeding).

Deviations and open integration decisions:

- Specification table gives the Income Planner topics 1, 2, 4, 5, 6;
  topic 3 (account structure) is served by its Financial Overview opening
  view, recorded in `topics.py`.
- Section 6 protection subjects are unnumbered reference topics, keeping
  the numbered curriculum at exactly 15.
- Existing labs, Retirement Challenge, and practice sandbox remain below
  the topic view during transition; integration should fold labs into the
  flagship tools rather than keep both.
- `render_tool_layout(stacked=True)` is the mobile order (result first);
  Streamlit cannot detect viewport width server-side, so the dashboard
  uses columns (theme wraps them) until a width signal exists.
- Milestones: M1 (catalog, navigation, schema, dashboard) and the M2
  template are in; M2's complete worked topic awaits the Stress Tester
  analysis slot (topic 8, sequence risk) from Agent 4.
