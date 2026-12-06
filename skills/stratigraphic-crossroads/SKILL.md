---
name: stratigraphic-crossroads
description: Run a chapter of Go South for Cunning (Mazze's Southern Gothic novel, paired with The Southern Cunning Field Almanac) through the Stratigraphic Crossroads, the project's story engine. Names four pressures (two cresting, two deferred), sources each one, and checks whether the bedrock holds, with chapter evidence and provenance for any folklore it names. Use when asked to "run Ch. N through the Stratigraphic Crossroads", "map the pressures", "does the bedrock hold", or to analyse or draft a chapter of the novel.
---

# Stratigraphic Crossroads

The story engine of Go South for Cunning. It is "a moral instrumentation
layer, not a plot outline": its job is "to surface moral obligation and
costs, not to summarize plot beats" (official repo, `docs/system/space-ops.md`).

Every rule here comes from `references/engine-spec.md`, which quotes the
official repo (`mazze93/southern-cunning-field-almanac`) line by line. What
the repo leaves unsettled is in `references/open-questions.md`. Do not fill
those gaps with your own canon.

## Before you read

1. **Get the chapter from the official repo.** Chapters live at
   `mazze-leczzare-arc/content/chapters/*.json`; the prose is in
   `blocks[].content`. If the author pastes a draft, use that and say so in
   the stamp. Read the whole chapter. A pressure read from a summary is a
   guess.
2. **Read `references/engine-spec.md`.** It is short. Read
   `references/instruments.md` too when the chapter touches Almanac material.

## The reading

3. **List candidate pressures, each with the line that shows it.** Quote the
   chapter exactly. A pressure with no line behind it is not in the chapter.
4. **Mark each cresting or deferred.** Cresting means "actively bearing
   down"; deferred means "present but not yet triggered". Choose by what the
   page shows happening, not by what you expect later (OQ-4).
5. **Keep two of each.** If the chapter shows fewer, write `[none evidenced]`
   in the slot (OQ-3). Never invent a pressure to fill four.
6. **Source each pressure**: land, history, community, contract, personal
   attachment. Join two with ` + ` when the chapter supports both.
7. **Check the bedrock.** The bedrock: "The work is only worth doing if it
   keeps a door open for everybody it has gathered." The test: does the
   character's action keep that door open, "or does it convert a shared exit
   into a private instrument?" The novel governs character ethics, so judge
   by the chapter, not by Almanac rules. The verdict is Holds or Fractures
   (OQ-9); put the strain in the `because` clause.
8. **Give provenance for every folklore element you name.** Title each item
   by the element itself. Status is one of `Tier 1`, `Tier 2`, `Tier 3`,
   `Composite, inspired by`, or `Named, unresolved`. Take source wording only
   from the Almanac design doc. Its citations are dead tokens
   (`citeturn…`): quote the doc's words about the source, mark it
   `Named, unresolved`, and never print the token (OQ-11). An in-world field
   note (FN-1.1) is extra; it is never real-world provenance.
9. **Hold the ethics line.** Gullah Geechee culture is present tense.
   Conjure is historically situated, not décor. Seminole and Miccosukee
   material is community narrative, not a game asset. Describe, don't
   instruct.

## Output

The repo's block comes first, unchanged in shape. The sections after it are
this skill's additions (OQ-2).

```md
### Stratigraphic Crossroads — Ch. N

- Cresting: <pressure>
- Cresting: <pressure>
- Deferred: <pressure>
- Deferred: <pressure>

**Bedrock:** Holds|Fractures because <reason>

#### Sourcing

| Slot | Source | Evidence |
|---|---|---|
| C1 | contract | "exact line from the chapter" |
| C2 | community + land | "…" |
| D1 | … | "…" |
| D2 | … | "…" |

#### Folklore surfaced

- **<element>.** Provenance: <status>. <source words from the design doc, with line>. In-world: <FN ref, if any>.
  (or `- None surfaced.`)

#### Open questions touched

- OQ-n: <how this reading met it>

<!-- crossroads: engine 0.1.0 · spec mazze93/southern-cunning-field-almanac@<commit> docs/system/space-ops.md · reading: inferred · <date> -->
```

`reading: inferred` is mandatory for anything you wrote. Only the author's
own reading gets `reading: author`.

## Check before you hand it over

Run from this skill's directory:

```zsh
python3 scripts/check_crossroads.py <reading.md> --chapter <chapter.json>
```

It fails on: a broken canonical block, a source outside the five, evidence
that does not appear in the chapter, folklore without a provenance status, a
folklore term used in a pressure with no item of its own, a dead citation
token, a missing stamp. It warns on `[none evidenced]`, `Named, unresolved`,
and instruction-like wording. Fix errors. Report warnings to the author.

## Don'ts

- Don't normalise canon. Quote the chapter's spelling of names, even where
  sources disagree (Satina's surname: OQ-8).
- Don't summarise plot. Four pressures and a verdict.
- Don't present your reading as the author's meaning.
- Don't name a region, failure mode or grid cell unless the chapter plainly
  places it there (OQ-5, OQ-7).

A worked run on Chapter One is in `examples/ch01-waystation.crossroads.md`.
