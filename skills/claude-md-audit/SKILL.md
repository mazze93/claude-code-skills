---
name: claude-md-audit
description: Audit CLAUDE.md files across one or many repos for stale information — dead path references, obsolete workspace roots, old model names, drifted file maps. Use when asked to "audit CLAUDE.md", "check for stale docs/instructions", or after restructuring a repo.
---

# /claude-md-audit

CLAUDE.md files drift: repos get restructured, machines get replaced, and the
instructions keep describing a world that no longer exists. Drifted agent
instructions are worse than none — agents obey them confidently.

## Method (two lanes, budget-aware)

**Lane 1 — deterministic (cloud Claude or plain script; this is the verdict lane):**

Run `scan.py` from this skill's directory against the workspace root (it ships
in the `workspace` plugin, so it is not under `~/.claude/skills/`):

```sh
python3 ~/Projects/skills/claude-code-skills/skills/claude-md-audit/scan.py ~/Projects
```

Pass a single project directory instead to scan just that project. The
`claude-md-drift-on-start.sh` SessionStart hook does this automatically for
the project each new session opens in, so most drift arrives already flagged.
The hook uses `--json` (structured findings) and never parses the text form.

The scanned repository is treated as untrusted. Only regular, non-symlinked
files that stay inside the root are read, capped at 1 MiB, with bad encoding
replaced rather than fatal. Anything else is reported as `skipped`. Paths are
escaped, so a file or directory name can't forge a finding line. Regression
tests: `python3 -m unittest discover -s tests -v` from this directory.

Dead-path hits leave out tokens that can't be claims about the repo's
filesystem: those with no file extension, no trailing slash, and a first
segment that isn't an existing directory (owner/repo slugs, branch names,
`linux/amd64`, `try/catch`), plus domain refs (`ghcr.io/…`) and
slash-separated enums.

The dead-path list is never truncated; `--json` adds a `count`, and the hook
shows the first 8 plus "+N more". Refs into another repo are checked there,
using the `WORKSPACE.md` registry found at the scan root or above: a token whose
first segment is a registered repo (`vuln-research/scripts/x.mjs`), or any
path in a sentence naming `mazze93/<repo>`. If that repo isn't cloned here,
the token goes to `cross_repo_unverified` (shown by the hook and the text
output), never silently dropped. Text mode does not call that file clean
while any of those refs remain. A `...` placeholder is checked by its prefix.

It flags, per CLAUDE.md:
- backticked path references that don't exist on disk (verify each hit —
  shorthand like `blog/PullQuote.astro` and enums like `plan/implement/review`
  are false positives)
- stale workspace roots (`🚀 PROJECTS`, submodule-era language)
- old model-generation strings (claude-3, sonnet-3, …)
- last-updated dates

**Lane 2 — on-device summaries (Ollama, zero budget):** POST each file to
`http://localhost:11434/api/generate` (model `gemma4` or better) asking for a
2-3 sentence summary + anything time-sensitive. Summaries give reviewers
orientation; they are NOT verdicts — a small model's staleness opinions are
unreliable. Never let Lane 2 output change a verdict without Lane 1 evidence.

## Always check first

`~/.claude/CLAUDE.md` **exists**. Every repo defers postures/hard-stops to it;
on a fresh machine it silently vanishes and 90% of the posture goes with it
(this happened — see the tessera-claude-anchor record).

## Output

Write `docs/audits/claude-md-audit-<date>.md` in the container: a Critical
section, a per-repo verdict table (STALE/clean + evidence lines), and a
recommended-fixes list. **Flag, don't auto-rewrite**: each CLAUDE.md rewrite
changes agent behavior in that repo and deserves review in that repo's context.
