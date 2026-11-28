---
title: Open questions the engine does not settle
version: 0.1.0
date: 2026-11-28
owner: Mazze (every item is an author's call)
method: each item names the sources that disagree or fall silent. Where the engine needs a working answer to run, the provisional choice is in config/crossroads.config.json and is marked there. Nothing here is canon.
---

# Open questions

Each question has an id the engine cites when a reading touches it. When
Mazze answers one, record the answer and its date here, change the config,
and bump the skill's version.

| id | Question | What the sources say | Provisional handling | Status |
|---|---|---|---|---|
| OQ-1 | Which wording of the bedrock test is canonical? | `space-ops.md` l.31: "convert a shared exit into a private instrument". `space-ops.html`: "convert a shared door into a private instrument". `README.md` l.79: "turn a shared door into a private weapon". | Use the `space-ops.md` wording; list the others as variants. | open |
| OQ-2 | May the engine add sections after the canonical block (sourcing, evidence, folklore provenance)? | The spec asks to "check where each pressure is sourced" but its output format has no place for the source. | Canonical block first and unchanged in shape; additions follow under their own headings. | open |
| OQ-3 | What if a chapter evidences fewer than two cresting or two deferred pressures? | The spec says "four pressures" and gives no fallback. | Write `[none evidenced]` in that slot. Never invent a pressure to fill it. The checker warns. | open |
| OQ-4 | How is a pressure that is both bearing down and not yet triggered classified? Can one pressure have two sources? | "actively bearing down" vs "present but not yet triggered"; sources are listed with slashes, no rule on combining. | Classify by what the chapter shows happening on the page; allow one or more sources joined with ` + `. | open |
| OQ-5 | Which region list is canon? | Design doc and Ritual sheet: Appalachia, Piedmont, Bogs & blackwater, Lowcountry, Bayous, Everglades, Crossroads lines. Drive rulebook draft: Appalachia, Piedmont, Tidewaters, Lowcountry, Gulf Coast, River Basin, Crossroads. | Name a region only when the chapter places the scene there; use the design doc's names. | open |
| OQ-6 | Which tier list governs, and are composites Tier 3 or their own tag? | `space-ops.md` puts "composites" in Tier 3. The design doc lists more works per tier and gives "Composite, inspired by…" as a separate attribution tag. | Accept `Tier 1`, `Tier 2`, `Tier 3` and `Composite, inspired by` as distinct statuses. | open |
| OQ-7 | Should the engine name failure modes or grid cells at all? | The engine spec mentions neither. `space-ops.md` §3 ties failure modes to Almanac entries, not chapters. | Optional `#### Instruments touched` section, only when a pressure plainly involves one. Off unless asked. | open |
| OQ-8 | Satina's surname: Sandelarr, Sandelaar, or other? | Repo Ch. 1 (`ch01-waystation.json`): "Sandelarr". Ritual sheet and claude.ai project notes: "Sandelaar", called confirmed canon in the notes. Dec 2025 Drive draft: "Sandivestan". | Quote the chapter's own spelling; never normalise it. Flag this question when the surname appears. | open |
| OQ-9 | Is "Holds / fractures" strictly binary? | The template offers the two words and nothing else. | Binary. Strain short of a fracture goes in the `because` clause. | open |
| OQ-10 | Is there a fuller engine spec elsewhere? | `space-ops.md` is cut off mid-sentence at line 112, and the status map (2026-11-28) found it matches a truncated paste of a Drive rulebook draft. The claude.ai project notes were not readable to this build. | This skill encodes only what the repo shows. Re-extract if a fuller spec lands in the repo. | open |
| OQ-11 | What provenance do the design doc's citations actually have? | They are unresolved research-tool tokens (e.g. `citeturn7search0`). | Status `Named, unresolved`, quoting the doc's own words about the source; never print the token. The checker warns. | open |
