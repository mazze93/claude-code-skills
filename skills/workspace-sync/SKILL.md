---
name: workspace-sync
description: Reconcile the ~/Projects workspace against WORKSPACE.md and GitHub — clone missing repos into their domains, report drift, add/move projects with map-and-territory discipline. Use when asked to "sync the workspace", "clone my repos", "add a repo to the workspace", or "check workspace status".
---

# /workspace-sync

The workspace root `~/Projects` (alias `~/Code`) is a thin container repo
(`mazze93/projects-workspace`); every project is a sibling clone under a domain
dir. `WORKSPACE.md` is the map and the intent — **if disk and map disagree,
reconcile toward the map.** It is also the *only* registry: `scripts/ws` reads
it through `scripts/ops/ws_registry.py`. There is no second list to update.

## Commands (all via `~/Projects/scripts/ws`)

```sh
scripts/ws list      # registry vs disk (✓/✗; marks archived/uncloneable rows)
scripts/ws status    # dirty/ahead/behind across every in-tree clone
scripts/ws outside   # vaults, ~/Research, ~/Security, ~/Secure-Pride state
scripts/ws sync      # fetch + ff-pull every CLEAN managed clone (dirty ones untouched)
scripts/ws missing   # clone absent managed rows; reports failures, keeps going, exits 1
scripts/ws muster    # jj-colocated repos: work that could be stranded
scripts/ws brief     # morning surface: muster · status · outside · missing · abandoned
scripts/ws open <q>  # ranked match of a project dir; opens it in Zed
```

Run `ws` from the **primary checkout** (`~/Projects/scripts/ws`). `ws` treats
the checkout holding the script as the fleet root, so `missing`/`sync` refuse
to run from a container worktree (override: `WS_ALLOW_WORKTREE=1`).

## Adding a new project (the contract, rule 3)

1. Decide its domain: `blog/ apps/ tools/ cognitive/ creative/ skills/
   templates/ meta/ archive/`. Doesn't fit? STOP and ask — never invent a
   top-level dir. Secure Pride is not a domain: it lives outside the workspace
   (`~/Secure-Pride`, org `Secure-Pride`).
2. Add its row to the right domain table in `WORKSPACE.md` (Project · Path ·
   Posture · Status · Purpose). The Status cell drives cloning: `archived`,
   `preserved`, `moved out` and `unversioned` rows are never cloned.
   `scripts/ops/workspace-register.zsh PATH_KEY ANCHOR ROW` inserts a row
   idempotently, commits and pushes.
3. `scripts/ws missing` to clone it. Commit message: `map: add <name> to <domain>/`.

## Moving / retiring a project

Same-commit rule applies: move the dir and update its `WORKSPACE.md` row in
one commit. `scripts/ops/workspace_move.sh --source … --dest …` dry-runs by
default and writes a manifest plus rollback script (`--apply` to move).
Retired repos go to `archive/`, not deleted.

## Full resync on a fresh machine

```sh
gh auth login
gh repo clone mazze93/projects-workspace ~/Projects
cd ~/Projects && bash scripts/install-hooks.sh && bash scripts/ws missing
ln -sfn ~/Projects ~/Code
```

## Guardrails

- Never `git add` a project into the container — the allowlist .gitignore and
  pre-commit hook will fight you; they are right.
- Secure Pride stays outside this workspace; never log its identifiers unmasked.
- A local-only project with no GitHub repo gets Status `unversioned`, so
  `ws missing` does not try to clone it.
- New GitHub repos that are empty (0 KB) are listed under "Not cloned" in
  WORKSPACE.md rather than cloned.
- `scripts/ops/rot_check.sh` is the drift detector (map ↔ disk, dead paths).
