# Agent workflow — planning and coordinating work in RETpy

How work is planned, claimed, executed in parallel, and handed off in this
repo. The short contract is `AGENTS.md`; this is the detail. Written for AI
agents and humans alike — if you are an agent picking up a task cold, this
plus the issue should be everything you need.

## 1. Where work lives

- **GitHub Issues** are the plan of record. Every unit of work — feature,
  fix, audit, docs — starts as an issue from the *Agent task* template
  (`.github/ISSUE_TEMPLATE/agent-task.yml`). Bugs use the *Bug report*
  template. Chat instructions get transcribed into an issue before work
  starts, so any agent can pick it up.
- **Pull requests** are the delivery record. One task → one branch → one
  PR, linked with `Closes #N`.
- **Labels** (owner-applied; see §7) classify work: `agent-task`, `bug`,
  `ui`, `engine`, `education`, `ci`, `docs`, `blocked`, `needs-owner`.
- Nothing important lives only in a chat transcript or a local clone.

## 2. Anatomy of a task

A ready-to-claim issue states:

- **Goal** in plain English, user-visible outcome first.
- **Scope / out of scope** — especially what *not* to touch.
- **Claimed files** — the disjoint set this task may modify. This is the
  core parallel-safety mechanism: two tasks whose claimed sets don't
  overlap can run concurrently without coordination.
- **Acceptance criteria** — observable checks, including tests to add.
- **Constraints** — privacy, authoritative sources, no workflow changes,
  performance budgets, accessibility, etc. (defaults in `AGENTS.md`).
- **Dependencies / merge order** relative to other issues/PRs.

If any of these is missing, the claiming agent fills it in and comments
before writing code. Ambiguity about *which* of two live things a task
means is the one question worth asking the owner; otherwise commit with
sensible defaults and record them in the issue.

## 3. Claiming and executing

1. Comment `claiming — <agent/session name>` on the issue.
2. Fresh clone or worktree; branch from current `main`:
   `feat/<slug>`, `fix/<slug>`, `docs/<slug>`, `test/<slug>`.
3. Implement inside the claimed files. Need a file outside the claim?
   Comment on the issue first; if another task claims it, coordinate or
   sequence — don't just edit and hope.
4. Tests: narrowest tier first (`make check`, then `make affected` or a
   feature tier — see `docs/TEST_SELECTION.md`), regression test for
   every bug, independent expected values for financial math. UI work
   verified at phone/tablet/desktop widths.
5. Push, open PR with the handoff format from `AGENTS.md`, link the issue.
6. CI: PRs run quick + affected tests only (full suite on core/shared
   changes); full regression runs on `main`, nightly, manual dispatch,
   and `full-regression`-labelled PRs (`docs/CI_WORKFLOW.md`). While
   checks run, prepare the next task locally — don't idle, and don't
   stack pushes onto a PR whose checks you haven't read.
7. Owner reviews/merges. Agents merge only on explicit owner instruction
   for that specific PR. Merging deploys to the hosted app.

**Combining groups:** when several parallel groups can land together,
prefer one combined PR over several sequential ones — each PR costs a
full CI cycle. Keep the per-group file lists in the PR description so a
failing group can be split back out. Trade-off: one failing check blocks
the batch, so run the combined targeted tests locally before pushing, and
when a group renames/splits a function, grep tests for mocks of the old
name (targeted tests pass while a shard mocking the old name fails).

## 4. Parallel patterns that work here

- **Disjoint-file groups:** curriculum content / exercises / UX / engine
  each own separate files; integrate in one PR.
- **Audit-then-fix:** read-only audit issue first (findings as issue
  comments), then fix tasks claimed per finding.
- **Device matrix:** phone / tablet / desktop UI passes as three tasks
  with separate screenshot sets; one integration PR.
- **Head-start prep:** while a PR's checks run, build the next phase
  locally on top of the PR branch state; rebase onto `main` after merge.

## 5. Failure and recovery

- **Check failed:** read which job and why before changing anything.
  Annotations may not expose the failing test; reproduce the shard
  locally with the exact CI command (`tools/ci_test_shard.py`).
- **Check cancelled/timed out:** check for a duplicate run of the same
  head. Duplicate passed → slow runner; say so, don't push a "fix".
  Both timed out → real load problem: split heavy files, re-weight
  shards with wide margin (weights go stale when code slows).
- **Interrupted push/merge:** outcome unknown. Verify live branch/PR
  state before retrying; never re-run blindly and never assume it landed.
- **Stale base:** if `main` moved, refresh the branch and recompute the
  diff; a snapshot parented on an old base can be green yet conflict.
- **Workflow files:** `.github/workflows/` changes need owner handling.
  Prefer routes that avoid them (markers, sharding logic, test code).
  If unavoidable, flag the file separately in the PR and issue.
- **Blocked on owner:** label/comment `needs-owner` with the exact
  decision or tap needed and an ETA impact. Keep other work moving.

## 6. Communication norms

- Issue comments for decisions, claims, blockers, handoffs. PR
  descriptions for what shipped and how it was verified.
- Owner-facing status: one short plain-English line — done / broken /
  needs-owner — **with an ETA for the next action**. Detail lives in the
  issue/PR, not in chat. The owner is not a software engineer; lead with
  the user-visible result and where to open it once live.
- Correct errors out loud, old value vs new value, in the issue.
- A "stop / no thanks" from the owner closes that thread; don't re-pitch
  it in another form.

## 7. Setup that needs the GitHub API (owner, one-time)

These can't be created from files in the repo; the owner (or an agent
with API access and owner approval) creates them once:

- **Labels:** `agent-task`, `bug`, `ui`, `engine`, `education`, `ci`,
  `docs`, `blocked`, `needs-owner` (templates reference `agent-task` and
  `bug`; unknown labels in templates are ignored until created).
- **Project board** (optional): columns `Backlog → Claimed → In PR →
  In checks → Done`, fed by issues/PRs.
- **Branch protection on `main`** (recommended): require PR + green
  checks, no direct pushes. This enforces rule 1 of `AGENTS.md`
  mechanically instead of by convention.
