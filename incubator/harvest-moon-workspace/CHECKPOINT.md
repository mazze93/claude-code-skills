# harvest-moon — checkpoint

Last updated: 2026-12-12

- [x] 0. Global install backed up (768 entries, checksum ok) and removed. Lock entry dropped.
- [x] 1. Scaffold + container INTENTS row (projects-workspace 4621735)
- [x] 2. harvest_moon.py: limits, self-test, quarantine, inventory, harvest, run
- [x] 3. Tests: 21 unit tests; mutation check 13/13 guards killed
- [x] 4. First harvest: modern-web-guidance @583b65a. v0.1 probe INCONCLUSIVE, v0.2 ledger: 5 proposed, 1 withdrawn; blind v0.2 review pending
- [x] 5. SKILL.md, HOUSE-STYLE.md (proposed), CI workflow, CHANGELOG, incubator README
- [x] 6. PR #46 opened (left open: carries the house-style proposal); HOUSE-STYLE.md proposed, not adopted
- [x] 6b. House style adopted by Mazze 2026-12-12 (rules 11-13 added); PR #46 to merge

- [x] 4b. Sweep of ~/.agents/skills: 3 critical, 2 same pattern, confirmed by reading; no removals (Mazze's call)

- [x] 7. Leads stage (v0.4) + first lead probed (opendining L-02: transport chain robust; browser delivery unrun)
- [x] 8. Sandbox stage (sandbox/ 0.1.0): image from the container template, base pinned by digest; `check` all 12 locks shut + network control opened; 30 tests, mutants 36/36 with control
- [ ] 9. First sandboxed run: opendining's real handler with stubbed Live modules (third source for L-02)

## To resume
Read this file, then PLAN.md, then DECISIONS.md. The worktree is
`~/Projects/tools/worktrees/claude-code-skills-harvest-moon`, branch `skills/harvest-moon`.

## Needs Mazze
- OrbStack's docker VM shares the whole Mac (`machine.docker.isolated: false`, the default). A kernel
  escape from the sandbox would reach /Users. Isolating it (as `Roccuntia` already is) changes docker for
  every project on this Mac, so it's Mazze's call. Until then: only read, measured specimens go in.
- Whether and how to disclose opendining L-02, after the browser probe.
- Decide on the sweep's flagged skills: find-skills, hf-cli, origin (third-party); pin web-perf and cloudflare in-repo?
- The v0.2 blind unit review needs a judge that has never seen a key (cheap-model handoff).
- `cognitive/ifguide/` is an unregistered directory (a tarball and a patch, not a repo). That's a
  WORKSPACE contract violation, left alone here.
