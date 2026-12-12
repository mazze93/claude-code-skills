# harvest-moon — checkpoint

Last updated: 2026-12-11

- [x] 0. Global install backed up (768 entries, checksum ok) and removed. Lock entry dropped.
- [x] 1. Scaffold + container INTENTS row (projects-workspace 4621735)
- [x] 2. harvest_moon.py: limits, self-test, quarantine, inventory, harvest, run
- [x] 3. Tests: 21 unit tests; mutation check 13/13 guards killed
- [x] 4. First harvest: modern-web-guidance @583b65a. v0.1 probe INCONCLUSIVE, v0.2 ledger: 5 proposed, 1 withdrawn; blind v0.2 review pending
- [ ] 5. SKILL.md, CI, CHANGELOG, incubator README
- [ ] 6. PR + house-style proposal

## To resume
Read this file, then PLAN.md, then DECISIONS.md. The worktree is
`~/Projects/tools/worktrees/claude-code-skills-harvest-moon`, branch `skills/harvest-moon`.

## Needs Mazze
- `cognitive/ifguide/` is an unregistered directory (a tarball and a patch, not a repo). That's a
  WORKSPACE contract violation, left alone here.
