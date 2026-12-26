# Retirement Education Mode

A dedicated educational experience for people who are already retired:
understand how retirement money works, practice with hypothetical scenarios,
and connect each concept to your own RETpy profile. Core principles: education before
calculation, empowerment over prescription, progressive complexity, and
transparency about assumptions. Lessons follow an eight-step structure
(concept, why it matters, example, visualization, experiment, connect to
your finances, knowledge check, summary) and take roughly 5–10 minutes.

## Architecture

Interactive components (predictions, experiments, decision branches,
reflections) share one framework; see `docs/LEARN_ARCHITECTURE.md`.

The educational layer lives in `ui/education/` and follows existing repo
conventions (Streamlit UI in `ui/`, engine in `retirement_sim/`, pure
helpers unit-testable without Streamlit). It contains **no duplicate
financial calculations**: exercises call the existing engines
(`retirement_sim.account_simulation`, `retirement_sim.config`, Monte Carlo
in `mc_parallel.py`/`mc_jobs.py`, historical data in
`historical_returns.py`).

| Piece | File | Owner |
|---|---|---|
| Curriculum registry, lesson framework | `ui/education/registry.py` | Architect |
| Learning progress + persistence | `ui/education/progress.py` | Architect |
| Glossary lookup | `ui/education/glossary.py` | Architect |
| Lesson content (Modules 1–5), checks, sources | `ui/education/content_mvp.py` | Curriculum |
| Interactive exercises | `ui/education/exercises.py` | Exercises |
| Isolated practice sandbox | `ui/education/sandbox.py` | Exercises |
| Dashboard, navigation, lesson layout | `ui/education/dashboard.py`, `lesson_view.py` | UX |
| Contextual "what does this mean?" explanations | `ui/education/explain.py` | UX |

Interfaces:

- Content is data-only plain dicts: `MODULES`, `GLOSSARY`, `SOURCES`,
  `STEP_ORDER`, `CONTENT_VERSION`. `registry.Registry.from_content()`
  validates it (eight steps present, knowledge-check answers in range,
  every module topic covered by a lesson, unique IDs) and raises
  `ContentError` on defects, so bad content fails at load, not mid-lesson.
- `Registry` offers `modules`, `lessons`, `module(id)`, `lesson(id)`,
  `next_lesson(id)`, `search(query)`, `source(id)`. Navigation is free;
  `next_lesson` is a hint, never a gate.
- `Progress` tracks lessons viewed/completed, exercises completed,
  knowledge-check results, saved-scenario names, and the resume point.
  It serializes to one JSON string under session key
  `le_education_progress`, which `ui/utils/persist.py` already mirrors as a
  scalar `le_`-prefixed extra into the browser tab/device copy and the
  downloaded profile's `extra` section — progress survives refresh and
  reopening with no persistence-layer changes. Progress holds no financial
  inputs.
- Sandbox state is isolated: exercises deep-copy whitelisted profile
  fields, never mutate the real profile or its assumptions, and label
  hypothetical numbers as hypothetical. Transferring a scenario into the
  planner is an explicit user action only.

Accessibility: large readable type, high contrast, generous spacing, large
controls, acronyms spelled out, chart descriptions in text, meaning never
carried by color alone. Premium and respectful, not gamified.

## Capability matrix

Categories: **Supported** = existing engine/UI does this today;
**Adapter** = engine capability exists, education layer wraps/simplifies it;
**Educational-only** = teach the concept, engine does not model it (say so
in the lesson; never imply otherwise).

| Module | Supported | Adapter needed | Educational-only |
|---|---|---|---|
| 1. Understanding Your Money | Account types (traditional/Roth/taxable/HSA), balances, home equity, pension + Social Security income in profile/config | Categorize-my-accounts view from profile; liquid vs investable totals | — |
| 2. How Retirement Income Works | Income sources, RMDs, pension/SS, essential vs discretionary spending inputs | Income-statement builder (gap = expenses − guaranteed income) | — |
| 3. Understanding Investments | Allocation inputs, stock/bond/cash returns, historical replay 1926–2025, fees | Hypothetical portfolio builder with allocation comparison | Fund/ETF selection, individual securities |
| 4. Inflation and Purchasing Power | Inflation assumption, real-dollar modeling, healthcare inflation | Purchasing-power projector at 2/3/5% | Personal inflation baskets |
| 5. Withdrawing Money in Retirement | Withdrawal ordering, guardrails/dynamic spending, Roth ladder, SEPP, Rule of 55, sequence risk in engine | Withdrawal-rate calculator, 3/4/5% comparison, early-crash exercise | — |
| 6. Market Risk and Simulations | Monte Carlo (parametric + historical), success rates with confidence interval, percentiles, reproducibility | Simplified simulation controls + plain-English success-rate explanation | Fat-tailed models (characterized, not default) |
| 7. Taxes in Retirement | Federal/state tax engine, capital gains, NIIT, SS taxation, RMDs, Roth conversions, IRMAA MAGI | Marginal-vs-effective visual, conversion explorer on tax engine | Estate/gift tax, step-up basis, tax-loss harvesting lots |
| 8. Social Security and Pensions | Claiming ages, COLA, pension amount/start/COLA/taxable share, SS taxation | Claiming-age comparison, cumulative benefits | Survivor step-down in simulation (recorded, inert — no mortality model); spousal optimization |
| 9. Medicare and Healthcare | Medicare premiums, IRMAA two-year lookback, ACA premium credits pre-65, healthcare costs | IRMAA threshold explorer, healthcare-cost scenarios | Part D/Advantage/Medigap plan choice, long-term-care insurance, coverage determinations |
| 10. Planning for the Unexpected | Longevity horizon, stress presets, large-expense modeling, housing changes | Unexpected-expense and longevity exercises | Survivor household transition, beneficiaries, estate planning, inherited-account rules (teach only) |

## MVP scope (this round)

Modules 1–5 complete: lessons, exercises, knowledge checks, glossary,
dashboard with free navigation, progress persistence, sandbox isolation,
contextual explanations linked to lessons, personalized examples from the
user's profile where available (with generic fallback). Modules 6–10 are
**not** placeholder pages; they arrive in later phases (simulation
integration, then remaining curriculum) per the brief.

## Accuracy rules

Cite authoritative sources (IRS, SSA, CMS/Medicare, SEC, FINRA, Treasury)
with applicable tax years; label simplified calculations; distinguish
historical observations from forecasts; rules of thumb (e.g., the 4% rule)
are never presented as guarantees. The mode teaches financial reasoning;
it does not provide individualized professional advice.

## Integration (MVP)

- Entry point: **Learn** in the version switch (`ui/app.py` `MODES`),
  beside Money check-up and Retirement planner. Education mode renders
  only the dashboard; no simulation runs and the saved plan is untouched.
- Dashboard progress reads/writes `ui/education/progress.py`
  (`le_education_progress`); `ui/utils/persist.py` carries the `le_`
  extras and the untouched full plan while in education mode, so progress
  and plan both survive refresh and mode switches. Viewing a lesson,
  answering a check, and marking a lesson complete all record progress.
- Lesson experiments map to `ui/education/exercises.py` where an engine
  exercise exists (account categorization, income statement, allocation
  history, inflation, withdrawal rate, sequence risk — see
  `LESSON_EXERCISES` in `ui/education/lesson_view.py`); other lessons render their
  hypothetical sandbox inputs with the observe prompt and invent no math.
- Contextual explanation: the planner success-rate card
  (`ui/components/stats_row.py`) carries the "What does this percentage
  mean?" expander from `ui/education/explain.py`.
- Known gaps: connect-to-your-finances steps show the generic prompt and
  fallback (profile values are not yet injected); sandbox scenario
  save/reset controls exist in `ui/education/sandbox.py` but are not yet
  surfaced in the dashboard; Modules 6–10 await later phases.
