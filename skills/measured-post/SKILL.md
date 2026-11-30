---
name: measured-post
description: Turn private, measured work (benchmark results, probe transcripts, scripts in a private repo) into a public blog post whose every number, chart and script traces back to committed evidence — a deterministic sanitized export, published script copies with checksums and marked redactions, charts generated from the dataset with tests that pin the plotted values, a prose-number audit, and a draft preview that never deploys. Use when writing up results, a benchmark, an investigation or a session for publication; when a post will cite numbers or ship code from a private repo; or when the user says "write this up with the data", "chart it for the blog", or "publish the evidence".
---

# measured-post

A measured post fails in two directions. **It leaks**: a home path, a private
repo name, an internal hostname rides along in a script or a JSON field. **It
drifts**: a number in the prose was typed from memory, in the wrong unit, or
from a run that the chart doesn't use. Both are silent at build time. This
skill makes both fail loudly.

The shape: **private evidence → one sanitized dataset → everything public
derives from that dataset**. Nothing in the post is hand-typed that the
dataset could supply.

## 1. Export one sanitized dataset (in the private repo)

Write an export script beside the evidence, not in the blog:

- **Deterministic**: sorted keys, no wall-clock time, fixed run list. Same
  inputs, same bytes out; print the output's sha256 so a rerun proves it.
- **Allowlist fields, don't denylist them.** Copy named measurement keys only.
  Drop file paths, error bodies, model or tool output text, raw usage blobs,
  hostnames: anything that can carry local state.
- **Provenance**: a `sources` map of every input file → its sha256.
- **Refuse to write** if a home-directory path (`/Users/<x>`, `/home/<x>`)
  survives in the serialized blob. Build that pattern so it can't match the
  guard's own source text: a bare `"/Users/"` literal in the exporter will trip
  a scan of the exporter.
- **Facts quoted in prose that came from a stop or a probe** (why a run was
  stopped, the memory state at the time) go into a committed file such as
  `STOP.txt` first, then into the export. If the evidence isn't on disk, the
  sentence doesn't go in the post.

## 2. Publish scripts as checksummed copies

When the code lives in a private repo, links to it fail for every reader.
Copy it into the site instead (`public/<post-assets>/`):

- One publish script, rerunnable. It refuses to run if the source files have
  uncommitted changes, and records the source commit.
- Publish as `.txt` so browsers display rather than download.
- **Redact by exact line match and mark it in place**
  (`# [redacted for publication: <kind>]`), then assert the expected redaction
  count applied. A redaction that silently matched nothing is a leak.
- Write `SHA256SUMS` with a header naming the source commit, covering the
  scripts and the dataset.
- **Scan the output for private strings and fail on any hit.** Keep that
  denylist outside the public repo (an env var or a private file): the list of
  things you must not publish is itself something you must not publish.

## 3. Charts derive from the dataset, with tests

- Copy the dataset into the site's source (e.g. `src/data/`) and the public
  assets dir; assert the two copies are identical.
- **One module of pure derivations** (`dataset → rows`) feeds every chart and
  generated table. Nothing in the MDX hard-codes a plotted value.
- **Tests pin the numbers that the prose argues from** (e.g. "prompt went from
  2,050 to 20,766 tokens"), plus a test that no home path is in the dataset.
  If a re-export changes a headline number, a test fails before the prose
  quietly becomes wrong.
- Follow the `dataviz` skill for form, colour and validation. Static charts
  (HTML/CSS or SVG at build time, zero hydration) suit a post. Ship a data table
  for every chart.
- **Say what the eye can't see.** Coincident marks hide each other (a
  before/after dot at the same value shows one dot). The derivation adds a note
  ("same at both settings"), so the table and the chart agree.
- Render it and look at it, in both themes and at phone width. Every chart bug
  found here was found by looking: labels styled as inline code, mixed tick
  formats, crowded rows, a table overflowing at 500px.

## 4. Audit the prose numbers

Before calling the draft done, extract every number from the post body and
check each against the dataset:

```zsh
grep -oE '[0-9][0-9,.]*' src/content/blog/<post>.mdx | sort -u
```

Each one must be either a dataset value (allowing formatting), a value derived
in the derivation module, or an obvious non-measurement (a version, a date, a
port). Anything else is typed from memory: find its source or cut it.

**Units come from the source.** `vm.swapusage` reports MiB; "8.5 of 10 GB" was
wrong where "8,561 of 10,240 MB" was right. Quote the unit the tool printed.

## 5. Preview without deploying

Draft posts are usually excluded from the build (`draft: true` filtered out of
the content collection), so a plain build can't show them. Use a chain that
always restores the flag:

```zsh
sed -i '' 's/^draft: true$/draft: false/' <post> && npm run build; \
  git checkout -- <post>
```

Then check that `git diff` shows no `draft:` change before you commit. Keep the
post on a branch with `draft: true`; publishing is the author's act, on review.

## 6. Before commit

- The site's full check (typecheck, build, tests, docs checks) passes.
- Scan the **staged diff** for private strings and secrets, not just the files
  you remember touching.
- The post says what was **not** measured, and which numbers are provisional.

## Perimeter

- A string denylist catches only the strings you listed. The allowlisted export
  is the real defence; the scan is the net under it.
- The prose audit checks that numbers have a source, not that the argument they
  support is sound.
