# Changelog: stratigraphic-crossroads

Semantic versions for the skill's rules and checker. The plugin's own version
in `plugin.json` is generated from content by `scripts/build_marketplace.py`
and is not this number.

## [0.1.0] — 2026-11-28

### Added
- `SKILL.md`: the Stratigraphic Crossroads engine as a Claude Code skill. Four pressures (two cresting, two deferred), a source for each, a Holds/Fractures bedrock verdict; the repo's output block first, then Sourcing, Folklore surfaced, Open questions touched, and a provenance stamp.
- `references/engine-spec.md`: the engine extracted verbatim, with path and line, from `mazze93/southern-cunning-field-almanac@605b9f5` (`docs/system/space-ops.md`, `README.md`, the design doc).
- `references/instruments.md`: the five failure modes, the core mechanic, the 7×7 grid columns and the Ethics of Use, quoted from the design doc.
- `references/open-questions.md`: OQ-1 to OQ-11, the gaps and conflicts the engine does not settle (bedrock wording, unfilled slots, tier lists, region list, Satina's surname, dead citation tokens). Each has a provisional handling; none is canon.
- `config/crossroads.config.json`: the provisional answers, the five source categories, provenance statuses and the folklore lexicon, each tied to its source line or OQ.
- `scripts/check_crossroads.py`: stdlib checker. Errors on a broken canonical block, unknown sources, evidence missing from the chapter, folklore without provenance, uncovered folklore terms, dead citation tokens, a missing stamp. Warns on unfilled slots, unresolved provenance and instruction-like wording.
- `tests/`: 27 unit tests against a pinned copy of Chapter One.
- `examples/ch01-waystation.crossroads.md`: a worked run on Chapter One, marked `reading: inferred`. Passes the checker with 0 errors and 3 warnings (all `Named, unresolved`).
