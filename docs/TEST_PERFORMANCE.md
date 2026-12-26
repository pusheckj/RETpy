# Test performance report (Agent 2, 2026-12-25)

Measured on the shared dev VM (1.5 shared CPUs; absolute seconds are
pessimistic vs GitHub runners, ratios are the signal). Base:
`retpy-ci-affected-work` (PR #20 branch state, main `0a7483a`).

## Baseline

- 4,312 tests, 184 files. Collection: 14.5s cold bytecode, ~3-4s warm.
- Per-test fixture overhead is not the problem: the autouse config/env
  isolation snapshot costs ~1.7ms/test (~7s over the whole suite).
- The cost is full-app AppTests. The planner's first draw autoruns the
  primary analysis at production size (500 hosted / 1,000 local paths),
  then queues follow-up sweeps (age scan, what-if baseline, FI, SWR,
  mortgage, goal levers) that drain one per rerun with the bg pool off.
  Layout/widget tests paid minutes for numbers they never read.
- Slowest measured locally before the change:
  - `test_results_tiles_wording.py::test_fi_number_already_fi_flag_and_grid_reach` 210s
  - `test_results_tiles_wording.py::test_swr_sweep_finds_the_crossing_for_a_rich_household` 176s
    (18-point grid x 300-path floor = 5,400 sims; the floor is production
    accuracy behaviour, not test waste)
  - `test_mode_switch_sidebar.py` file 31.9s (planner-radios test 21.0s)
  - `test_persist_tiles.py` file 36.1s, `test_top_card_layout.py` 20.6s,
    `test_collapsible_tiles.py` 19.0s
  - CI weights told the same story at runner scale: persist AppTest files
    380-520s each, mode-switch 220s, top-card 210s, collapsible 200s;
    estimated shard load ~20.5m of the 30m cap.

## Change: cap simulations in layout-only AppTests

`tests/conftest.py::cap_app_simulations(monkeypatch, cap=40)`:

- Caps `plan_primary_analysis` at 40 real engine paths (same result
  shape, same rendering paths, seeded as usual).
- Stubs the follow-up plans (what-if baseline, age scan, FI, SWR,
  mortgage, goal levers) as already done with an empty result. Their
  own tests cover them (test_deferred_scan, test_fi_number,
  test_results_tiles_wording, test_goal_levers_card, test_bg_extras).
- Explicitly not for tests asserting a success rate, earliest age, or
  any follow-up result; those keep production-size runs.

Applied to files asserting layout/widgets/restore state only:
`test_mode_switch_sidebar`, `test_top_card_layout`,
`test_collapsible_tiles`, `test_theme_persistence`,
`test_investments_section` (planner-sidebar test), `test_persist_tiles`,
`test_persist_apptest`, `test_persist_apptest_b`, `test_persist_apptest_c`,
`test_persist_income_tile`.

Shard weights in `tools/ci_test_shard.py` updated to match;
`tests/test_ci_reliability.py` heavy-file set updated (capped files
left it; sweep/privacy/page-script files entered it).

## After (same VM)

| File | Before | After |
| --- | ---: | ---: |
| test_mode_switch_sidebar | 31.9s | 8.3s |
| test_top_card_layout | 20.6s | 5.5s |
| test_collapsible_tiles | 19.0s | 7.9s |
| test_persist_tiles (+investments planner test) | 36.1s | 22.6s combined |
| 9 capped files together (81 tests) | — | 43.4s total |
| Estimated CI shard load | ~20.5m | ~14.7m (883s max) |

No tests removed, combined, or reclassified: still 4,312 collected.
No financial/tax/simulation assertion changed; capped tests assert
radios, layout rows, tile state, theme, section order, and restore
state, none of which read the numbers.

## Remaining hotspots (for Agent 1 / Agent 4, not done here)

1. Sweep tests (`test_results_tiles_wording` FI/SWR, `test_fi_number`,
   `test_mc_jobs`): real engine sweeps with 300-path floors. Options:
   move to the slow tier (full regression keeps them), or accept.
   Do not lower the production scan floors for test speed.
2. `test_persist_apptest*` split files could recombine now that each is
   ~90s estimated; the reliability test still forbids recombining.
   Recombining saves collection/import per shard, small win, some risk.
3. More layout-only AppTests may qualify for the cap
   (`test_page_script`, `test_stable_slots`, `test_widget_default_race`,
   `test_privacy`, `test_debts_ui`): each needs its assertions checked
   for number-reading first, as was done for the ten files above.
