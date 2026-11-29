---
title: Stratigraphic Crossroads, engine spec as extracted
version: 0.1.0
extracted: 2026-11-28
source_repo: mazze93/southern-cunning-field-almanac
source_commit: 605b9f5
method: verbatim extraction (curly quotes and apostrophes normalised to straight). Every rule below is quoted from the source with its path and line. Nothing here is new canon.
---

# Stratigraphic Crossroads: the engine as the repo states it

This file is the only basis for the engine's rules. If the official repo
changes, re-extract from it and bump the skill's version. Do not add a rule
here that the repo does not say; add it to `open-questions.md` instead.

## 1. The engine

Source: `docs/system/space-ops.md`, section 2 (lines 35 to 61).

> When analyzing or drafting chapters, use this engine instead of a plot outline.
>
> - Map **four pressures**:
>   - Two **cresting** (actively bearing down).
>   - Two **deferred** (present but not yet triggered).
> - Check **where** each pressure is sourced:
>   - Land / history / community / contract / personal attachment.
> - Confirm whether the **bedrock holds**:
>   - Does the character action align with the project's moral bedrock, or fracture it?

> The goal is to surface moral obligation and costs, not to summarize plot beats.

`docs/system/space-ops.html` adds one framing sentence the Markdown lacks:

> It is a moral instrumentation layer, not a plot outline.

## 2. The output format

Source: `docs/system/space-ops.md`, lines 49 to 57. Reproduced exactly.

```md
### Stratigraphic Crossroads — Ch. N

- Cresting: [pressure A]
- Cresting: [pressure B]
- Deferred: [pressure C]
- Deferred: [pressure D]

**Bedrock:** Holds / fractures because [...]
```

The engine emits this block first and unchanged in shape. Everything the
skill adds (sourcing, evidence, folklore provenance, a stamp) comes after it.
Those additions are this skill's design, not the repo's; see OQ-2.

## 3. The bedrock

Source: `docs/system/space-ops.md`, lines 10 to 12.

> Both run on the same bedrock:
>
> > The work is only worth doing if it keeps a door open for everybody it has gathered.

The stress test, `docs/system/space-ops.md` line 31:

> does this keep a door open for everybody it has gathered, or does it convert a shared exit into a private instrument?

The same test is worded differently in two other places (see OQ-1).

## 4. Precedence between novel and Almanac

Source: `docs/system/space-ops.md`, lines 26 to 28.

> When the **novel** and the **Almanac** overlap:
>   - Almanac governs **world rules**.
>   - Novel governs **character ethics**.

The bedrock check is a character-ethics question, so the chapter's own text
governs it. Folklore the reading names is a world-rules question, so the
Almanac governs how it is described and sourced.

## 5. Extraction over invention

Source: `docs/system/space-ops.md`, lines 29 and 30.

> Prefer **extraction over invention**:
>   - If a rule, ritual, or mechanic can be pulled from existing Almanac language, do that instead of designing from scratch.

## 6. Provenance tiers

Source: `docs/system/space-ops.md`, lines 22 to 24.

> - **Tier 1** — WPA/LOC primary archives, Hurston, Georgia Writers' Project.
> - **Tier 2** — scholarly syntheses: Chireau, Hazzard‑Donald, Anderson, Brown, Young.
> - **Tier 3** — regional fieldwork docs and composites.

The Almanac design doc (`southern-cunning-field-almanac.md`, lines 45 to 77)
gives longer tier lists. They overlap but differ (see OQ-6).

## 7. Attribution tags

Source: `southern-cunning-field-almanac.md`, line 97.

> every spread should carry a small footer line like "Collected/attested in…" and "Recorded by…" (or "Composite, inspired by…" when you synthesize). This is an archival move: it keeps the work honest about what is documented versus invented.

## 8. The query pattern the engine answers

Source: `README.md` line 70 and `docs/system/space-ops.md` line 104.

> Run Ch. [N] through the Stratigraphic Crossroads. Name the four pressures, mark cresting/deferred, check whether the bedrock holds.
