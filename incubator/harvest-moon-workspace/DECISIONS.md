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

## 2026-12-11 · First sweep: ~/.agents/skills (78 skills), rules corrected again
- **Why:** a side agent pointed out that the other ~70 installed skills were unchecked.
- **Rule fixes from the sweep, each with a test and a mutant (24/24 killed):** Markdown table pipes and
  case-insensitive "Python"/"Node" columns read as pipe-to-shell; `printf … | python3 -I -c` (program from
  -c, data on stdin) read as pipe-to-shell; a byte-order mark at file start read as hidden text; a docs
  URL `enterprise-cloud@latest` read as unpinned; auto-yes on an exact pinned version scored like @latest.
  Critical findings fell from 8 to 3. Every one left was confirmed by reading the line.
- **Result:** 3 critical (cloudflare, hf-cli, origin: real `curl … | sh` lines); 2 same pattern
  (find-skills `npx skills add … -g -y`; web-perf `npx -y chrome-devtools-mcp@latest`).
- **No removals.** Mazze approved removing modern-web-guidance only. cloudflare and web-perf are our
  vendored copies, so the fix is to edit them in-repo with a NOTICE update. The rest is Mazze's call.
- **12 skills have unknown provenance** (in neither the lock nor a link), `synced` among them. That's a
  finding in itself.
- The first harvest's INVENTORY was regenerated under the final rules (154 masked, was 175). HARVEST.md
  is unchanged: its unit list came from the earlier run, and the tool never overwrites a judgement.

## 2026-12-12 · Rejections become leads (Mazze's idea), and the first lead
- **Decision:** harvest-moon v0.4 adds `leads`. High exec/network/supply findings plus every listener, from code files
  (not Markdown, not tests), grouped by rule and file. leads.json is deterministic; LEADS.md is written once, with
  rules of engagement: a lead is not a vulnerability, probe only our own local copy, specimen code never runs,
  disclose privately, and nothing is filed without Mazze. Tests + mutants 33/33 with a control.
- **First lead, opendining/ableton-mcp-server L-02** (eval/exec of socket input, no auth). Static read: handle()
  keeps reading after a malformed line. Measured: `probes/cross_protocol_lines.py`, our own stand-in that never evaluates
  anything, shows a browser-shaped POST body dispatched as its own JSON line, with and without a trailing newline;
  both controls ok across 4 runs. Standing: robust for the transport chain. **Browser delivery is unrun**, so this
  is not yet a drive-by claim.
- **Contrast:** ahujasid's whole-buffer framing makes cross-protocol impossible (gone). ClaudeLive frames by line,
  so the token is its only stop; a new test sends a browser-shaped POST and proves it is refused.
