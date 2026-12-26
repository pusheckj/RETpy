<!-- Read AGENTS.md first. One task, one branch, one PR. Never merge your
     own PR without explicit owner instruction for that PR. -->

Closes #

## What changed
<!-- Plain-English bullets, user-visible first. Say where it is opened
     once live, and whether it is live yet (it isn't until merge+deploy). -->
-

## Files
<!-- Exact file list. If this PR combines parallel groups, group the
     files per group so a group can be split back out. -->
-

## Tests
<!-- Commands run + results. State plainly what was NOT run and why;
     CI is the arbiter for heavy tests. UI changes: phone/tablet/desktop
     widths verified. -->
-

## Risks / not done
<!-- Known gaps, assumptions, unsupported cases, follow-ups.
     Financial rules: authoritative source + tax year. -->
-

## Checklist
- [ ] Branched from current `main`; no direct commits to `main`
- [ ] Stayed inside the issue's claimed files (or coordinated first)
- [ ] Regression tests added for bug fixes; independent expected values for financial math
- [ ] No real profile numbers in code, tests, logs, or screenshots; hide-amounts respected
- [ ] No `.github/workflows/` changes (or flagged separately for owner handling)
- [ ] No tests deleted/skipped/weakened to get green
