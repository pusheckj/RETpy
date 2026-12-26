# AGENTS.md — RETpy agent coordination

Read this before starting any task in this repo. It is the shared contract for
human and AI agents working in parallel. Longer detail:
`docs/AGENT_WORKFLOW.md` (coordination), `docs/TEST_SELECTION.md` (which tests
to run), `docs/CI_WORKFLOW.md` (CI tiers).

## What this repo is

RETpy is an open-source retirement-planning Monte Carlo app: a Python
simulation engine (`retirement_sim/`) plus a Streamlit UI (`ui/`) with three
modes — Money check-up, Retirement planner, and Learn (Education Mode).
Hosted on Streamlit Community Cloud from `main`; merging to `main` deploys.

## Repo map

| Path | Owns |
|---|---|
| `retirement_sim/` | Simulation engine: accounts, taxes, healthcare, Monte Carlo (`account_simulation.py`, `config.py`, `mc_parallel.py`, `mc_jobs.py`) |
| `ui/app.py` | Streamlit entry point, mode routing, run orchestration |
| `ui/components/` | Planner/check-up UI components, animations, welcome |
| `ui/education/` | Learn mode: curriculum content, registry, progress, exercises, sandbox, dashboard |
| `ui/utils/` | Persistence, sim runner, privacy (hide-amounts), helpers |
| `ui/styles/` | Theme CSS (single source; responsive + accessibility rules live here) |
| `tests/` | Pytest suite; `conftest.py` isolates tests from real user profiles |
| `Makefile`, `tools/dev.py` | Developer commands: `make check`, `make affected`, feature tiers, `make test-full` |
| `tools/ci_affected_tests.py` | Maps a PR diff to the tests it must run (fails safe to full) |
| `tools/ci_test_shard.py` | Fast-tier shard assignment + per-file weights |
| `docs/` | Architecture, methodology, tax model, education mode, agent workflow, test selection, CI workflow |
| `.github/workflows/ci.yml` | CI tiers: quick + affected on PRs, full on main/nightly/manual (see Testing) |

Key docs before changing behavior: `docs/ARCHITECTURE.md`,
`docs/METHODOLOGY.md`, `docs/TAX_MODEL.md`, `docs/EDUCATION_MODE.md`.

## Hard rules

1. **Never commit or push directly to `main`.** Branch + PR + green CI +
   owner merge, every time. `main` is the live deployed app.
2. **One task, one branch, one PR.** Name branches `feat/<slug>`,
   `fix/<slug>`, `docs/<slug>`, `test/<slug>`.
3. **Stay inside your claimed files.** Parallel agents claim disjoint file
   sets in their issue (see protocol). If you must touch a file another
   agent claimed, stop and coordinate in the issue first.
4. **Privacy first.** The server never stores user financial inputs. Never
   log, print, commit, or paste real profile numbers, exports, or
   screenshots containing them. Hide-amounts mode must never leak raw
   values into the page, exports, or captions.
5. **No invented financial rules.** Tax/benefit/healthcare claims need an
   authoritative source (IRS, SSA, CMS, Healthcare.gov, state) with tax
   year noted. Annually-adjusted dollar limits are not hard-coded in
   education content. Document assumptions and unsupported cases.
6. **Passing tests ≠ correctness.** Financial changes need an independent
   expected value (hand calculation or authoritative table) in the test,
   not a snapshot of current output.
7. **No workflow-file changes** (`.github/workflows/`) unless the task is
   explicitly about CI. They need owner handling; flag them separately.
8. **Don't weaken tests to get green.** No deleting/skipping tests for
   runtime. Fix the cause; if a test is wrong, say why in the PR.

## Parallel work protocol

1. **Claim:** open (or take) an issue using the *Agent task* template. Fill
   in scope, claimed files, and acceptance criteria before writing code.
   Comment `claiming` with your agent/session name.
2. **Branch from current `main`** in your own clone/worktree. Never share a
   working tree between agents.
3. **Combine deliberately:** several small groups that can land together go
   in one PR (one review, one CI cycle, one merge); keep a per-group file
   list in the PR description so a group can be split back out if checks
   fail. Don't combine unrelated work just to save a cycle — affected-test
   CI makes small PRs cheap.
4. **Rebase/refresh** if `main` moves under you; recompute your diff
   against the new base before pushing. A snapshot whose parent is an old
   base can pass checks and still conflict.
5. **Hand off** with the format below, in the PR description and the issue.
6. **Merge order** is stated in the issue when PRs depend on each other;
   verify checks between merges. The owner merges; agents never merge
   their own PR without explicit owner instruction for that PR.

## Testing

Pick the narrowest tier that covers your change; go broader for shared
infrastructure or financial logic. Full guide: `docs/TEST_SELECTION.md`;
CI tiers: `docs/CI_WORKFLOW.md`. Windows without Make:
`python tools/dev.py <target>`.

| Tier | Command | When |
|---|---|---|
| Quick | `make check` | After every edit (<30s: compile, ruff, smoke tests) |
| Affected | `make affected` | Before opening a PR (same selector CI runs) |
| Feature | `make test-education` / `test-ui` / `test-engine` / `test-tax` | Changes in that area (tax benchmarks must stay exact) |
| Integration | `make test-integration` | Monte Carlo engine, process-pool, full-app flows |
| Full | `make test-full` | Major refactor, core/shared changes, integration lead asks |

- Setup (locked set, same as CI): `pip install -r ui/requirements.txt
  pytest==8.3.4 pytest-timeout==2.3.1 ruff==0.6.9`, Python 3.12.
- CI mirrors the tiers: PRs run quick + affected tests (docs-only PRs run
  no test jobs); core/shared, unrecognised, or unmappable diffs fail safe
  to the full suite. Full regression (6 fast shards + slow/integration)
  runs on every `main` push, nightly, manual dispatch, and PRs labelled
  `full-regression` — a test leaving routine PR CI is never untested.
- Agents do not trigger full regression after every small edit; the
  integration lead coordinates broader runs. Report which tests ran,
  which did not, and why. Never claim full regression passed unless it
  actually ran. Heavy AppTests may not finish on a small VM — say so
  plainly; CI is the arbiter, don't claim a local pass you didn't run.
- New behavior needs a regression test. Split/moved test files must pass
  **standalone in a fresh process**, not only inside their shard (order
  dependence has bitten before). When a group renames/splits a function,
  search tests for mocks of the old name.
- Never mock financial calculations in tests that validate them, weaken
  assertions, or skip tests silently to save time. UI tests should inject
  deterministic results instead of running full simulations; dedicated
  tests keep validating real simulation output.
- Shard weights go stale when code slows down. Leave wide margin under
  the 30-min shard cap; if you add heavy tests, weight them in
  `tools/ci_test_shard.py` and keep `tests/test_ci_reliability.py` green.
- A cancelled/timed-out check is not automatically a code failure —
  reproduce the shard locally with the exact CI command before "fixing"
  code or weights.
- UI changes: verify at phone (~390px), tablet (~820px), and desktop
  (~1440px) widths; no overlap/clipping/horizontal overflow. Accessibility:
  WCAG AA contrast, visible keyboard focus, ≥44px touch targets,
  reduced-motion honored, meaning never by color alone.

## Handoff format

Every PR description and final issue comment uses this shape:

```
## What changed
- <plain-English bullets, user-visible first>

## Files
- <exact file list, grouped by work group if combined>

## Tests
- <commands run + results; what was NOT run and why>

## Risks / not done
- <known gaps, assumptions, follow-ups>
```

Status updates to the owner: one short plain-English line — what's done,
what's broken, what needs the owner — **with an ETA for the next action**
(check result, fix push, merge). No hashes/test-count detail unless asked.

## Communication

- The issue is the record: scope, claims, decisions, handoffs live there,
  not in chat. Link PRs to issues (`Closes #N`).
- Blocked? Comment what you tried, the exact error, and what you need.
  Don't silently retry a failed push/merge; verify branch/PR state first —
  an interrupted write may or may not have landed.
- Disagree with a prior decision? Say so in the issue with evidence before
  changing direction.
