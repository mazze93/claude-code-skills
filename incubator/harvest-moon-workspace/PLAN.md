# harvest-moon — plan (2026-12-11)

**Ask, restated.** Build harvest-moon: a deterministic, scripted, self-aware pipeline
that takes a third-party skill or plugin, holds it in quarantine as data (nothing it
contains is ever executed), inventories what in it is risky, and helps us harvest the
strong ideas into skills we author ourselves. Named after Neil Young's *Harvest Moon*: a
record any musician lifts from without shame. If it works, propose it as the house style
for tooling work in place of ad-hoc shell sessions.

**In scope.**
- `incubator/harvest-moon/` — `SKILL.md`, `harvest_moon.py` (stdlib, `python3 -I`), `tests/`.
- `incubator/harvest-moon-workspace/` — this journal, and `harvests/<name>@<sha12>/` records.
- `.github/workflows/harvest-moon-tests.yml`, `CHANGELOG.md`, `incubator/README.md`.
- First subject: `GoogleChrome/modern-web-guidance` (removed from this machine 2026-12-11;
  backup at `~/Projects/inbox/2026-12-11/modern-web-guidance-removed-2026-12-11.tar.gz`).

**Method borrowed from IF-Guide** (`cognitive/ifguide`, the 2026-11-23 replication):
- Attribution to small units, then suppression: each skill splits into units, the units carrying
  risk are masked, and those are never copied.
- A small proxy does the selection: deterministic rules plus a cheap model rank and fill in the ledger;
  a strong model or Mazze makes the adopt/withdraw calls.
- Claim standing: each harvested idea is robust (2+ sources), fragile (1) or gone (0).
  An unrun check counts for nothing. Withdrawn ideas stay in the ledger with the reason.
- A matched control (the missing Probe 4): seeded random units go to review beside the ranked ones. If
  random units yield as many ideas, the ranking isn't doing the work.

## Phases
0. Back up and remove the global install. ✓ (done before the scaffold, verified file for file)
1. Scaffold + intent row.
2. `harvest_moon.py`: limits, quarantine, inventory, harvest, run, self-test.
3. Tests (unittest), each guard red-checked.
4. First harvest: modern-web-guidance @ upstream commit, records committed.
5. SKILL.md (procedure, cheap-model handoff, limits), CI workflow, CHANGELOG, incubator README.
6. PR. House-style proposal written, but **not** adopted: it needs a second subject first.
