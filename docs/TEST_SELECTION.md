# Test selection guide

Goal: small changes validate in minutes; full regression still runs on
main/nightly/manual. Never claim a tier passed unless it actually ran.

## Setup (clean checkout)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r ui/requirements.txt pytest==8.3.4 pytest-timeout==2.3.1 ruff==0.6.9
```

## Commands

| Command | What | Target |
|---|---|---|
| `make check` | compile + ruff + smoke tests | <30s |
| `make affected` | tests affected vs `origin/main` (same selector as CI) | 1–3 min typical |
| `make test-education` | education content/exercises/UX | 1–3 min |
| `make test-ui` | UI/layout/AppTest/persistence | varies |
| `make test-engine` | simulation/withdrawal/pension engine | varies |
| `make test-tax` | tax + authoritative benchmarks | varies |
| `make test-integration` | slow + integration tier | long |
| `make test-full` | everything except opt-in e2e | full regression |

No Make (Windows): `python tools/dev.py check` etc. Extra pytest args:
`python tools/dev.py test-tax -- -k roth -x`.

## Which tier for which change

| Change | Required validation |
|---|---|
| Docs / lesson wording | `make check` (+ education if lesson) |
| Education curriculum | `make test-education` |
| UI styling/layout | `make test-ui` + phone/tablet/desktop visual check |
| Profile persistence | `make test-ui` (persist* included) |
| Financial calculations | `make test-engine` |
| Tax calculations | `make test-tax` (benchmarks must stay exact) |
| Monte Carlo engine | `make test-engine` + `make test-integration` |
| Shared config / core plumbing | `make affected` (selector fails safe to full) |
| Major refactor | `make test-full` |

Rules: narrowest appropriate tier first; broader when touching shared
infrastructure or financial logic; report tests run, not run, and why.
The affected selector is heuristic — full suite on main is the backstop.
Do not mock financial calculations in tests that validate them, weaken
assertions, or skip tests silently (dev.py errors on empty groups).
