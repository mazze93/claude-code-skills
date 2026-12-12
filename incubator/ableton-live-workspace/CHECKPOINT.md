# ableton-live: checkpoint

Last updated: 2026-12-12

- [x] 0. Facts, candidates, intent row (projects-workspace c0d4f99)
- [x] 1. harvest-moon v0.3 code-risk rules (R-EXEC, R-SUBPROCESS, R-BIND-ALL, R-LISTEN); mutants 28/28
- [x] 2. Harvest the four candidates: verified findings + ledger (HARVEST-LEDGER.md)
- [x] 3. Design from the ledger
- [x] 4. Build: Remote Script (core + shell), stdio MCP server, installer, skill. 29 tests; mutation check 22/22 with an unmutated control (the control caught a flaky test and two tests that guarded nothing)
- [ ] 5. GATE: install into Live (Mazze)
- [x] 6. Draft PR #47 (base skills/harvest-moon)

## To resume
Worktree `~/Projects/tools/worktrees/claude-code-skills-ableton-live`, branch `plugins/ableton-live`
(stacked on skills/harvest-moon). Read this, then PLAN.md, then DECISIONS.md.

## Needs Mazze
- Gate 5: the install into Live.
