# CI workflow and validation tiers

Goal: small changes validate in minutes; the full regression suite still
runs automatically and often. No test was removed to get there — the tiers
below only decide *when* each test runs.

## Baseline (measured 2026-12-25, before tiering)

- 182 test files; 12 carry `slow`/`integration` tests.
- Full fast tier weighted duration (`tools/ci_test_shard.py` WEIGHTS,
  anchored on CI runs): ~7,379s total, ~1,230s (~20.5 min) per shard
  across 6 shards, plus checkout + dependency install per job.
- Every push *and* PR ran all 6 fast shards + slow/integration, twice
  (push + pull_request triggers), so a minor PR could wait ~1 hour.
- Local reference points on the audit box: `compileall` over the tree
  0.4s; affected-test selection 0.07–1.8s; one selector test file
  (11 tests) ~14s including interpreter/pytest startup.

## Tiers

| Tier | When | What runs | Target |
| --- | --- | --- | --- |
| quick | every run | `compileall` (whole tree) + `ruff check` on changed Python files only (pre-existing tree-wide findings are not a gate; see CONTRIBUTING.md). No app dependencies installed. | ~1–2 min CI; <30s local equivalent |
| standard | pull requests | Tests mapped from the diff by `tools/ci_affected_tests.py`, in 1–6 duration-balanced fast shards (plan job picks the count, ~7 min weighted time per shard), plus the selected files' slow/integration tests. Docs-only PRs run **no** test jobs. | 5–10 min typical |
| full | push to `main`, nightly schedule (07:00 UTC), manual dispatch, PRs labelled `full-regression` | All 182 test files: 6 fast shards + the whole slow/integration tier. Browser e2e stays opt-in (`RUN_E2E=1`). | unchanged (~20–30 min wall) |

Sample standard selections (of 182 files): welcome component 4 files /
1 shard; `theme.css` 18 files / 3 shards; education content 8 files;
docs-only 0 files / 0 shards.

## Fail-safe rules (unchanged from affected-tests selection)

A PR runs the **full** suite when the diff touches core/shared code
(engine, config, `ui/app.py`, conftest, persistence/sim plumbing,
dependency files, CI itself), an unrecognised path, a deleted test, or
anything that maps to zero tests, and when the diff cannot be read.
Selection is a heuristic (import graph, filename topics, UI smoke set);
a mapping gap that slips through a PR is caught by the full run on the
merge push to `main` and again nightly — never "never".

## Mechanics

- One run per change: PR branches trigger only `pull_request`; pushes
  trigger only on `main`. Superseded PR runs are cancelled
  (`concurrency`); main and nightly runs always finish.
- A dependency-free `plan` job runs the selector once and outputs the
  mode, shard list/count, and whether the slow tier is needed, so
  small/docs PRs do not pay checkout + install for empty shards.
- pip caching via `actions/setup-python` keyed on `ui/requirements.txt`
  (fast/slow jobs). `fetch-depth: 0` is kept so the selector can diff
  against the PR base.
- JUnit artifacts upload on failure per shard (7-day retention);
  `--durations=50` keeps the slowest tests visible in every log.
- Job names: `plan`, `quick`, `fast (shard N)`, `slow + integration`.
  If branch protection requires checks by name, update it to these
  (shard count now varies, so require `plan`/`quick` plus the fast
  shards that exist, or no shard names at all).

## Which tier should an agent run locally?

Mirror CI: quick checks after every edit, the affected/feature tests
before opening a PR, full regression only for core/shared/financial-
engine changes or when the integration lead asks. Never claim full
regression passed unless it actually ran; report what ran and what did
not. (Local command wrappers are documented with the developer-command
setup; the selector itself is `python tools/ci_affected_tests.py
<changed paths...>` and `--full` prints the whole suite.)
