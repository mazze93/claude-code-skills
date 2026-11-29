# stratigraphic-crossroads

The story engine of **Go South for Cunning**, packaged as a Claude Code skill.
It reads one chapter and returns four pressures (two cresting, two deferred),
the source of each, and whether the bedrock holds. Ships in the
`southern-cunning` plugin, the first of the project's plugins.

- **Skill version:** 0.1.0 (see `CHANGELOG.md`)
- **Engine source:** `mazze93/southern-cunning-field-almanac` at `605b9f5`, `docs/system/space-ops.md`
- **Status:** working draft. Eleven open questions are the author's to settle.

## Install

```
/plugin marketplace add mazze93/claude-code-skills
/plugin install southern-cunning@mazze93
```

Then ask: "Run Ch. 1 through the Stratigraphic Crossroads."

## What it guarantees

The checker (`scripts/check_crossroads.py`, standard library only) holds a
reading to these rules:

| Rule | Why |
|---|---|
| The repo's block comes first: one heading, Cresting, Cresting, Deferred, Deferred, then `**Bedrock:** Holds\|Fractures because …` | It is the engine's own format (`space-ops.md` l.49-57) |
| Each filled pressure has a source from the spec's five and quotes the chapter | "Check where each pressure is sourced" |
| With `--chapter`, every quote must appear in the chapter | A reading cannot cite what the chapter doesn't say |
| Every folklore item has a provenance status, and folklore named in a pressure has an item of its own | "Every entry carries an origin marker" (Ethics of Use) |
| No dead `citeturn…` tokens | The design doc's citations point to nothing |
| A stamp says the engine version and `reading: inferred` or `reading: author` | Claude's reading is never passed off as the author's |

What it cannot check: whether a pressure is the right one, or whether the
bedrock call is fair. Those are judgment, and the author's.

## Files

| Path | What |
|---|---|
| `SKILL.md` | The procedure Claude follows |
| `references/engine-spec.md` | The engine, quoted from the official repo with line numbers |
| `references/instruments.md` | Failure modes, core mechanic, grid, Ethics of Use, quoted |
| `references/open-questions.md` | OQ-1 to OQ-11: what the sources leave open or contradict |
| `config/crossroads.config.json` | Provisional answers, source categories, folklore lexicon |
| `scripts/check_crossroads.py` | The checker |
| `tests/` | 27 tests against a pinned copy of Chapter One |
| `examples/ch01-waystation.crossroads.md` | A worked run on Chapter One |

## Run the checks

```zsh
cd ~/Code/tools/claude-code-skills/skills/stratigraphic-crossroads
python3 -m unittest discover -s tests -v
python3 scripts/check_crossroads.py examples/ch01-waystation.crossroads.md \
  --chapter tests/fixtures/ch01-waystation.json
```

Expected: 27 tests OK; the example gives 0 errors and 3 warnings.

## When the official repo changes

1. Re-read `docs/system/space-ops.md` and the design doc at the new commit.
2. Update the quotes in `references/` and the commit in the config and stamps.
3. When the author settles an open question, record the answer and date in
   `open-questions.md`, change the config, and add a test.
4. Bump the version in `CHANGELOG.md`, the config's `engine_version` and the
   example's stamp, then run the checks.
