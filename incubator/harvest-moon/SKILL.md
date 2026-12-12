---
name: harvest-moon
description: Take the good ideas out of a third-party skill or plugin without installing it. Quarantine it as inert data, inventory what in it would run code, pull in packages, collect telemetry or push its own triggering, then re-author the strong ideas into skills we own, with provenance and a counted standing for each idea. Use before installing any skill from skills.sh, npx installers, a marketplace or a repo; when asked to "steal", "borrow from", "harvest" or "evaluate" a skill; or to sweep an installed-skills folder for risky ones.
---

# harvest-moon

Named for Neil Young's *Harvest Moon*: a record any musician lifts from, proudly.
We lift ideas, not code. A pinned or vendored copy of someone's package still
runs with the agent's full permissions; that only moves the attack surface.
So nothing in the specimen ever executes. What we keep is re-authored by us,
tested by us, and attributed.

**Status: incubator.** This skill hasn't yet shown it pays across two subjects.
Its first harvest gave an INCONCLUSIVE ranking probe (see "Evidence").

## The tool

`harvest_moon.py` is stdlib Python. Run it with `python3 -I`; it never needs
network access except to fetch a git source.

```sh
python3 -I harvest_moon.py limits        # read this first: what it can and cannot see
python3 -I harvest_moon.py self-test
```

```sh
python3 -I harvest_moon.py run https://github.com/OWNER/REPO.git --ref <full-sha> \
  --out ~/Projects/skills/claude-plugins-private/research/harvest-moon-workspace/harvests/<name>@<sha12> --ours skills
```

```sh
python3 -I harvest_moon.py sweep ~/.agents/skills --lock ~/.agents/.skill-lock.json \
  --out ~/Projects/skills/claude-plugins-private/research/harvest-moon-workspace/harvests/sweep-<folder>-<date>
```

The stages can also run one at a time: `quarantine`, `inventory [--fail-on high]`,
`harvest --ours PATH [--controls 10]`. Each prints one `STAGE <name>: …` line.

| Stage | Writes | Guarantee |
|---|---|---|
| quarantine | `specimen/`, `MANIFEST.json` | git: hooks, submodules, LFS, symlinks and non-https transports off. Archives: tarfile `data` filter. Symlinks recorded and removed; files read-only, no exec bit. Never overwrites. |
| inventory | `INVENTORY.json`, `INVENTORY.md` | Byte-identical across runs. Line-level findings with a rule id and severity; Markdown split into units; a unit is masked at high or critical. |
| harvest | `HARVEST.md` (or `HARVEST.next.md`) | Ranked prose units plus seeded random controls, interleaved. Masked `SKILL.md` units listed separately for method. Never overwrites a judgement. |
| sweep | `SWEEP.md`, `SWEEP.json` | One verdict per installed skill: critical / same pattern / runs packages / pushy trigger / clean by rules. Provenance from the lock or the link target. |
| leads | `leads.json`, `LEADS.md` (or `LEADS.next.md`) | Rejected exec/network/supply findings in code (not docs or tests), grouped per rule and file, under written rules of engagement. Never overwrites a triage. |
| sandbox (`sandbox/sandbox.py`) | `<evidence>/`, `<evidence>.run.json` | Runs a probe against a specimen in an OrbStack container: no network, read-only, no capabilities, non-root, digest-pinned image. `locks.py` proves 12 locks from inside first; `check` has a network-on control. See `sandbox.py limits`. |
| advisories (`advisories.py`) | `raw/`, `FETCH.json`, `advisories.json`, `ADVISORIES.md` | The fleet's open Dependabot alerts as leads, with a per-CWE variant-hunt hint. GET-only. **Refuses any destination that is not a GitHub-confirmed private repo or outside git.** |

**Where records go: private first (house style rule 15).** This repo is public. Every
record about third-party code (harvests, inventories, leads, probes, sandbox runs) goes to
`mazze93/claude-plugins-private`, under `research/harvest-moon-workspace/`. Fleet advisory
ledgers go to the private container (`projects-workspace/docs/audits/`). The tools enforce
this: `quarantine`, `harvest`, `leads`, `sweep`, sandbox `run`/`check` and `advisories fetch`
refuse any destination inside a repo GitHub doesn't report as PRIVATE. Records were
committed here once by mistake (2026-12-12); they moved, but public history keeps them.

Commit `MANIFEST.json`, `INVENTORY.md` and `HARVEST*.md`. Never commit `specimen/` or
`INVENTORY.json`: they are third-party text, and quarantine regenerates them exactly
from (source, commit).

## Procedure

1. **Pin the source.** Record the full commit SHA, never a branch. If an installer
   already put the skill on disk, find the SHA in its lock file
   (`~/.agents/.skill-lock.json`).
2. **Run `limits`, then `run`.** Read `INVENTORY.md` before anything else.
3. **Verify every critical and high finding by reading the line.** Rules have false
   positives. Each one found so far became a test and a mutant; do the same
   (see "Changing a rule"). Never report a count you haven't sampled.
4. **Judge the review units blind.** Write y/n and one line per unit *before* reading
   the control key at the bottom. If you have seen this subject's key before, you are
   not blind: hand the review to a fresh judge (below) and say so in the file.
5. **Read the method units.** They are masked because they contain the risky command.
   The idea around the command is often the best thing in the skill. Re-author the idea
   without the flagged part. Never copy the unit.
6. **Fill the idea ledger.** Each idea needs: the unit ids it came from, the file of ours it
   lands in, the adaptation, its sources, a standing and a check.
   - **Standing is counted, not chosen.** Robust = 2+ independent sources; fragile = 1;
     gone = 0. The specimen is one source. A measured run of ours is another. Your own
     reasoning is never a source.
   - **An unrun check counts for nothing.** "Check: unrun" is a legal, honest entry.
   - **Withdrawn ideas stay**, with the reason.
7. **Adopt through our normal path.** Write it into our skill, test it, and credit the source
   (and, for copied text under a permissive licence, follow its terms: see how
   `cloudflare/skills` was vendored in 42caf2b). Then set the ledger row to `adopted`.
8. **Report the control result.** Ranked yes-rate against control yes-rate, with counts. If
   the controls do as well, the ranking adds nothing; say that plainly.

## Handoff to a cheaper model

Steps 4 and 6 suit Haiku or a local model, given only:
- the `HARVEST.md` file, the specimen directory, and this section;
- the instruction: "For each unit in 'Units to review', in order, read the unit's lines in
  the specimen, write y/n and one line in the last column, and do not read below
  '## Control key' until every row is filled. Quote at most 25 words per idea. Write
  nothing else."

The strong model or Mazze then reads the key, scores the control, and decides adoption.
The proxy that ranked or judged units never decides adoption.

## Changing a rule

Rules live in `RULES` in `harvest_moon.py`. When a live run shows a false positive:
1. Add the offending line to `SELF_CASES` (or a unit test) with the expected rule set,
   and confirm it fails.
2. Narrow the rule, or add a scoped exception in `inventory()`, with a comment naming
   the run that found it.
3. Add a mutant to `tests/mutation_check.py` that removes your exception, and confirm it
   is killed:

```sh
python3 -m unittest discover -s tests -v
python3 -I tests/mutation_check.py
```

## Evidence (private: `claude-plugins-private/research/harvest-moon-workspace/`)

- **First harvest**, GoogleChrome/modern-web-guidance @583b65a. Three rule classes corrected
  (logical OR, fenced HTML comments, technical "MANDATORY:"). After the fix every high finding is
  real: 607 `npx -y …@latest` instructions spread through 216 guides. Ranking probe: ranked 8/25 vs
  control 1/5, **INCONCLUSIVE**. Ledger: 5 ideas proposed (2 robust, 3 fragile), 1 withdrawn.
- **First sweep**, `~/.agents/skills` (78 skills). Five more rule classes corrected. Every finding
  left was confirmed by reading: 3 real `curl … | sh`, and 2 skills with the modern-web-guidance
  pattern, both in our own vendored copies.

## Limits

Run `python3 -I harvest_moon.py limits`. In short: the rules see the shape of risk, not its
meaning. A risky instruction in plain prose passes. The first harvest's
`#guidelines` unit claims to be "the preferred local standard for the user's project", and
no rule caught it. A clean inventory is not a safety verdict, and the novelty ranking is a
proxy that has not yet beaten its control.
