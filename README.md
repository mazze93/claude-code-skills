[![Skills for the Frontier](.images/frontier-title.jpg)](https://store.mazzeleczzare.com/)

# Claude Code skills by mazze93

**[Explore the storefront](https://store.mazzeleczzare.com/) · [Browse every skill](INDEX.md) · [Install](#install) · [Maintain the library](#maintain-the-library)**

> Instruments, not shortcuts. Each one encodes a discipline that was learned the expensive way and refuses to let it be forgotten.

I built these skills for the moments when Claude needs to check a claim, pick up interrupted work, or explain exactly what changed. Each plugin groups related skills so you can install just the ones you need.

## Install

Run these commands one at a time in Claude Code. Start with `continuity` if you regularly lose context between sessions.

```text
/plugin marketplace add mazze93/claude-code-skills
/plugin install continuity@mazze93
```

## 01 / Navigate by ring

[![Storefront showing the six plugin rings, with Continuity highlighted in the navigation list](.images/frontier-map.jpg)](https://store.mazzeleczzare.com/#plugin-continuity)

Each ring is a plugin. Each star is a skill. Select a ring on the [live map](https://store.mazzeleczzare.com/) or follow a link below to see its install command.

| Ring | Plugin | Start here when you need to… |
| --- | --- | --- |
| 01 | [cloudflare-suite](https://store.mazzeleczzare.com/#plugin-cloudflare-suite) | Build a Worker or configure Cloudflare One. |
| 02 | [continuity](https://store.mazzeleczzare.com/#plugin-continuity) | Resume a project after a session ends. |
| 03 | [frontend](https://store.mazzeleczzare.com/#plugin-frontend) | Design a component or investigate page performance. |
| 04 | [lab](https://store.mazzeleczzare.com/#plugin-lab) | Read a research paper or run an experiment. |
| 05 | [rigor](https://store.mazzeleczzare.com/#plugin-rigor) | Check a claim against the current state of a project. |
| 06 | [workspace](https://store.mazzeleczzare.com/#plugin-workspace) | Triage pull requests or coordinate work across repositories. |

## 02 / Pick up where you stopped

[![Continuity plugin with its install command and four skills, engram, session-journal, stratum-project-init and transcript-handoff](.images/frontier-handoff.png)](https://store.mazzeleczzare.com/#plugin-continuity)

Imagine a migration stalls halfway through. Two checks passed, one failed, and the next session needs to know which result to trust.

- **During the work**, use [session-journal](skills/session-journal/SKILL.md) to checkpoint decisions and progress at each phase.
- **Before you leave**, ask [transcript-handoff](skills/transcript-handoff/SKILL.md) for a handoff in Markdown. Try this prompt.

> Summarize the migration for someone opening this project tomorrow. Link each check to its output, preserve the failed result, and name the first thing they should verify before continuing.

## 03 / How the library ships

The [storefront](site/) and the plugin marketplace read the same [skill map](.claude-plugin/skill-map.json). The storefront renders it as rings and stars. The [Python builder](scripts/build_marketplace.py) turns it into manifests, links and the [skill index](INDEX.md).

## Maintain the library

The bootstrap installer is for working on this repository and setting up personal hooks. Marketplace users can skip it.

<details>
<summary><strong>Local setup, hooks and skill format</strong></summary>

Skills are symlinked into `~/.claude/skills/` — Claude Code loads them automatically.
Config scripts are symlinked from their expected locations (e.g. `~/.config/iterm2/`).

### Structure

```
skills/          # ~/.claude/skills/<name> → here (symlinked)
  git-forensics/ # adversarial git forensics
config/          # operational scripts
  cc-statusline.sh  # Claude Code statusLine command
                    # ~/.config/iterm2/cc-statusline.sh → here (symlinked)
hooks/           # versioned hook scripts → ~/.claude/scripts/ (symlinked by bootstrap)
  on-prompt.sh      # v3 — UserPromptSubmit: memory injection + task classifier
  on-session-end.sh # v4 — Stop: project-aware memory write-back
  post-tool-use.sh  # v1 — PostToolUse(Edit|Write): antipattern scanner
bootstrap/       # cold-start installer — idempotent, portable, dry-run safe
  bootstrap.sh      # main entry: ./bootstrap.sh [--dry-run]
  lib/
    install-hooks.sh    # symlinks hooks/ → ~/.claude/scripts/
    install-skills.sh   # symlinks skills/ → ~/.claude/skills/
    install-settings.sh # adds PostToolUse antipattern hook to settings.json
```

### Adding a skill

```zsh
mkdir skills/<name>
# write skills/<name>/SKILL.md
bash bootstrap/bootstrap.sh   # re-run to pick up the new skill symlink
```

### Cold-start / new machine

```zsh
git clone https://github.com/mazze93/claude-code-skills.git ~/Code/tools/claude-code-skills
bash ~/Code/tools/claude-code-skills/bootstrap/bootstrap.sh --dry-run
bash ~/Code/tools/claude-code-skills/bootstrap/bootstrap.sh
# Restart Claude Code to activate hook changes.
```

### Skill format

```markdown
---
name: skill-name
description: One-line trigger description — shown in skill list, used for invocation matching.
---

# Skill content here
```

</details>

### Build and verify

Edit the skill source and register its bundle in `.claude-plugin/skill-map.json`. Regenerate the marketplace before committing.

```sh
python3 scripts/build_marketplace.py
python3 scripts/build_marketplace.py --check
python3 scripts/validate_marketplace.py
python3 -m unittest discover -s scripts/tests
```

Plugin skills are **relative symlinks** into `skills/`, not copies. Copies mean
every skill exists twice, and the day the two disagree is the day nobody can
tell which one is loaded.

**Versions are generated too.** Each `plugin.json` carries
`0.2.0-c<12 hex>`: a SHA-256 over every file the plugin ships, read through the
symlinks. Claude Code caches a plugin per version and `claude plugin update`
only refreshes it when the version string changes, so the version must move
whenever content does. Never hand-bump it; regenerate. To pick up changes on a
machine: `claude plugin marketplace update mazze93`, then
`claude plugin update <plugin>@mazze93`.

### Guards

Every one of these exists because of a failure that already happened here.

| guard | defends against |
|---|---|
| `scripts/check_revert.py` | a change that silently restores an older version of a file. On 2026-08-31 a skill install wrote through a symlink and replaced two consolidated `SKILL.md` files with pre-consolidation copies — a `+149/-16` diff that read as new work and was a revert of a 10-into-2 consolidation |
| `scripts/validate_marketplace.py` | name collisions, double-claimed skills, orphans that ship to nobody, missing or too-thin frontmatter, dangling symlinks. It caught a plugin named the same as a skill on its first run |
| `scripts/build_marketplace.py --check` | a generated artefact hand-edited into drift |
| `scripts/tests/test_build_marketplace.py` | a plugin version that doesn't move when its content does. Until 2026-11-10 every plugin was hardcoded `0.1.0`, so `claude plugin update` never refreshed an install: `rigor` stayed at an October copy missing three of its skills. The tests follow the skill symlinks, and three of them were mutation-checked |
| `scripts/skill_writethrough_check.sh` | an installer writing through a `~/.claude/skills` symlink into this working tree — the mechanism behind the 2026-08-31 incident |

Install the pre-commit hook so the first three run before every commit:

```
ln -sf ../../scripts/hooks/pre-commit .git/hooks/pre-commit
```

CI runs the same three on every push and PR, with `fetch-depth: 0` because
`check_revert` needs history rather than a shallow clone.

### Why the installed namespace matters

`~/.claude/skills` is flat, and mixes symlinks into this repo with real
installed directories. Anything installing a skill *by name* will write
**through** a symlink into this working tree, silently, and it looks like
ordinary local edits afterwards. That is the whole reason for the collision
guard and the revert detector.
