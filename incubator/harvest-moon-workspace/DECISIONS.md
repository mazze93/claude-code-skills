# harvest-moon — decisions

## 2026-12-11 · Assumption checked: nothing like this exists yet
- **Assumption:** no harvest/quarantine tool exists in claude-code-skills.
- **Checked:** no harvest, steal, distill or vendor skill in `skills/` or `incubator/`.
  `skill-rescue` moves *our own* stranded skills into git; `find-skills` discovers skills.
  The vendoring of cloudflare/skills (42caf2b) was done once, by hand.

## 2026-12-11 · Removal, not pinning
- **Decision:** remove modern-web-guidance entirely. Don't pin it or vendor its CLI.
- **Why:** Mazze: a local copy only moves the attack surface. Pinned code still runs with full
  agent permissions. The value was the 216 guides (text), not the binary.
- **Reverse:** the backup tarball holds the skill, both npx cache versions (0.0.196 and 1.0.4),
  and the pre-removal `.skill-lock.json`.

## 2026-12-11 · Incubator, not skills/
- **Decision:** start in `incubator/harvest-moon/`.
- **Why:** repo rule (incubator/README.md): a skill that has not shown it helps has no plugin.
  This is IF-Guide's own discipline turned on ourselves: no standing until a check has run.
- **Reverse:** promote via skill-map.json once two harvests show it pays.

## 2026-12-11 · Records in the repo, specimens out of git
- **Decision:** commit MANIFEST/INVENTORY/HARVEST per subject; gitignore `specimen/`.
- **Why:** quarantine is deterministic from (source, commit), so a specimen can be regenerated;
  committing third-party text would be vendoring by accident. `~/Research` has its own rules.
- **Reverse:** drop the gitignore line.

## 2026-12-11 · "Not the size that matters": an interpretation
- Mazze cited it as my best suggestion. I never wrote those words. I'm reading it as: harvest the
  few high-influence ideas, not the package. That matches IF-Guide (~2% of tokens, picked
  by a small proxy). Recorded as an interpretation, open to correction.

## 2026-12-11 · First live harvest: rules corrected, ranking inconclusive
- **What happened:** modern-web-guidance @583b65a. v0.1 had 1 critical and 607 high findings. The critical one
  was false: `node == null || node` read as a pipe into node. 420 of 426 coercion hits were technical
  "MANDATORY:" in guides, and 312 of 318 HTML comments sat inside code fences. Each rule now has a scoped
  keep/drop condition, a test, and a mutant (18/18 killed). After the fix every high finding is real:
  607 = `npx -y …@latest` instructions plus 2 pushy description lines.
- **Ranking probe:** ranked 8/25 vs control 1/5. **INCONCLUSIVE**: one unit of difference. v0.2 makes only
  Markdown prose a candidate, lists masked SKILL.md units for method, and defaults to 10 controls.
- **v0.2 unit review left for a blind judge:** I read the v0.1 key, and 16 units overlap.
- **INVENTORY.json is not committed** (1.6 MB of specimen excerpts; regenerable). Run sha256 prefix: 8c9695af4be8a802.
