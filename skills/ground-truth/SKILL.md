---
name: ground-truth
description: >-
  Measure the live state before acting on any remembered or reported one. Memory
  files, CLAUDE.md notes, a previous session's summary, your own last message, and
  the user's description of where things stand are all claims, and claims go stale.
  This skill measures the shell the commands will run in, where the repository and
  its branches actually stand (squash merges included), and where the work the user
  is pointing at was written down. It then reconciles each belief against the
  measurement and fixes stale notes in the same session. Use at the start of resumed
  or multi-session work; when the user says "you're not up to date", "read the work
  on X", or "as we found before"; before the first commit, PR or merge of a session;
  before relying on a remembered fact about the environment (aliases, interpreter
  versions, tool availability); and whenever a command behaves differently than
  memory predicted.
---

# ground-truth

Everything you carry into a session is a claim about a world that kept moving:
auto-memory, CLAUDE.md, journals, the last session's summary, the user's framing,
and your own previous message. Acting on a stale claim looks exactly like acting on
a true one until something breaks, and by then the stale claim has usually been
repeated into a new commit, PR body or memory file. ground-truth puts one cheap
measurement in front of the first consequential action.

This is not touchstone. Touchstone challenges a claim that something is *correct*.
ground-truth establishes what *is*: which state you are in before you decide
anything. Corroborate does the same for one unexplained change; ground-truth does
it for the session's starting position.

## Why this exists (the session that produced it)

In one session, every one of these was a remembered claim acted on before it was
measured:

- "The branch is 6 commits ahead and needs a PR." Five of the six had been
  squash-merged a week earlier. `git cherry` and patch-id triage reported all six
  as unique, because a squash has no per-commit twin.
- "`ls` is eza, `rm` is `rm -i`, non-interactive `python3` is the system 3.9." All
  three had been fixed four days earlier by an rc-file guard for agent shells. Two
  memory notes still said otherwise. The session then wrote a *third* note
  repeating the stale claim, before a hook's message revealed the change.
- "Read the work on terminal inconsistencies." The search covered memory folders,
  not the inbox where the audit lived, so the work was found only at the end of the
  session, after its recommendations had already been acted against.
- "There's no GNU `timeout` on this Mac." There was, by the time it was checked.

Each was one command away from the truth.

## Workflow

### 1. List the claims you are about to rely on

Before the first consequential action, write down, in a scratch list or in your
reply, the facts you are about to depend on, and where each came from:
memory / CLAUDE.md / user / your last message / a tool result older than this
session. Include the implicit ones: "this branch is unmerged", "this file is
untracked", "this alias exists", "PR #N is open", "the user's referenced work is in
the place I'd expect".

### 2. Measure the shell, in the shell

```sh
source <skill-dir>/scripts/shell_probe.sh
```

Source it in the same shell your commands will run in. An agent's tool shell
replays a snapshot of the user's rc files, so a subprocess would measure a
different shell. It reports what `rm ls cat cp mv grep sed find echo` resolve to
(alias, function, builtin, binary), the interpreter paths and versions, GNU vs BSD
`sed`, `timeout`, `LC_ALL`, `noclobber`, and three zsh behaviours that silently
change pasted commands: unmatched globs (`?` in a URL errors), `^`/`#` globbing,
and `echo` expanding `\x42`. Save the output beside earlier runs and diff them; a
change since the last run means a memory note is now wrong.

### 3. Measure the repository after a fetch

```sh
python3 <skill-dir>/scripts/ground_truth.py repo --repo <path> [--trunk origin/main]
```

It reports the current branch against upstream and trunk; tracked changes,
untracked paths, and ignored-but-present files (evidence often lives there); the
open PR for the branch; and every local branch ahead of trunk, with each commit
classed as `landed_via_pr#N`, `landed_by_patch`, or `unmerged`. The PR class comes
from GitHub's merged-PR commit lists, the only record that survives a squash.
Without an authenticated `gh`, unattributed commits are classed
`unmerged_or_squashed` and the lookup is reported as unavailable. It never guesses.

### 4. Find the work the user is pointing at

```sh
python3 <skill-dir>/scripts/ground_truth.py recent <root>... --days 14 --grep '<terms>'
```

Search where the work could be, not where you would have put it: inboxes,
scratch and evidence directories, journals, *gitignored* paths. Memory folders are
summaries of the work, not the work. Read what you find in full before acting, and
say which file you read.

### 5. Reconcile, then fix what was stale

For each claim from step 1, mark it **held**, **stale** (and what is true now), or
**unmeasured** (and why). Then:

- A stale memory or doc note: correct it now, dated, with the measurement as
  evidence (mark it superseded rather than silently rewriting history). See rot,
  fix rot: a note that is wrong today is a defect, not context.
- A stale claim in your own earlier message: say so plainly in your next reply.
- Unmeasured claims that the next action depends on: measure them, or name them as
  assumptions to the user.

Only then take the first consequential action.

## Gotchas

- **The fix is not the measurement.** Don't write a new memory note from a
  remembered claim, even to "reinforce" it. That is how one stale note becomes three.
  Write notes only from what step 2-4 printed this session.
- **Patch-id says "unique" for squashed work.** Never conclude a branch is unmerged
  from `git cherry`, `git log trunk..branch` or patch-id triage alone; attribute
  commits to merged PRs first (step 3).
- **"Ahead of trunk" is not "needs a PR".** A branch can be ahead and fully landed
  (squash), or carry a remainder after a merged PR. Report the remainder, not the
  count.
- **A hook's or tool's error text is a measurement.** When a command is refused or
  behaves unexpectedly, read the message as evidence about the environment, and go
  back to step 5 before retrying with a workaround.
- **Measure from the vantage the claim is about.** Production state is measured
  read-only through the production interface (an MCP tool, a smoke endpoint), not
  inferred from tests. A fix that changes a check's semantics needs live records
  checked against the new rule before merge.
- **Keep the probe's output.** A saved probe output beside an older one is the
  cheapest drift detector there is. If the outputs differ, a note somewhere is now
  wrong.

## Anti-patterns

- **Re-reading memory to verify memory.** Two notes agreeing is not a measurement;
  in the founding session they agreed and both were wrong.
- **Measuring everything.** Step 1 bounds the work: measure the claims the next
  action rests on, not the whole machine.
- **Burying the correction.** If ground-truth contradicts what you or the user said
  earlier, lead with that. A quiet fix leaves the wrong belief in the conversation.
