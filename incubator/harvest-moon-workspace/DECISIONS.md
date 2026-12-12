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
