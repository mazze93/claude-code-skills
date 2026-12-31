---
name: git-forensics
description: Use when git repos show "fatal: unable to read <hash>", when investigating unauthorized git index modifications, when detecting staged file replacements across repos, when correlating cross-repo git damage from a potential intrusion, or when a bot or GitHub App force-pushed, merged or pushed to your remote branches (a local branch is suddenly "ahead N, behind M" and you did not rewrite it). Distinct from normal git debugging — this skill is for adversarial git manipulation scenarios.
---

# Git Forensics — Index Corruption, Staged Replacement and Remote Ref Rewrites

## Overview

Git index corruption from adversarial sources leaves specific artifacts. The
index file can be replaced or modified without touching committed history —
making it invisible to `git log` while still poisoning what would be committed
next. This skill covers reading those artifacts without destroying them,
identifying attack patterns, and safe repair after forensics are complete.

**Core principle:** The index is evidence. Read it before repairing it.

## When to Use

- `git status` or `git diff` fails with `fatal: unable to read <hash>`
- Committed history looks clean but working state is wrong
- Suspicion of unauthorized process access to `~/Code/` or equivalent
- Multiple repos showing the same failure pattern simultaneously
- Staged content doesn't match what you expect to have staged
- A branch reads "ahead N, behind M" and nobody on this machine rewrote it
- A bot or GitHub App you no longer use still has write access

## Quick Reference

```bash
# 0. Evidence goes somewhere durable and private, never /tmp or a public repo.
#    Use an absolute path, and set it again in every new shell.
EVIDENCE=~/path/to/private/case-$(date +%F); mkdir -p "$EVIDENCE"

# 1. Detect corruption across multiple repos
for repo in /path/to/repo1 /path/to/repo2; do
  result=$(cd "$repo" && git status --short 2>&1 | head -1)
  echo "$(basename $repo): $result"
done

# 2. Read raw index WITHOUT failing on missing blobs
#    (outputs: mode hash stage filename — hash may be unreadable, entry is still visible)
cd /affected/repo && git ls-files --stage 2>/dev/null

# 3. Compare staged index vs HEAD tree to detect replacements
cd /affected/repo
git ls-files --stage 2>/dev/null | awk '{print $2, $4}' | sort > "${EVIDENCE:?set it first, see step 0}/staged.txt"
git ls-tree -r HEAD 2>/dev/null | awk '{print $3, $4}' | sort > "${EVIDENCE:?set it first, see step 0}/head.txt"
diff "${EVIDENCE:?}/staged.txt" "${EVIDENCE:?}/head.txt"
# Lines with < are staged but not in HEAD (additions/replacements)
# Lines with > are in HEAD but not staged (deletions)

# 4. Read a blob's content from any repo that has it
#    (blobs are content-addressed — same content = same hash across all repos)
cd /repo/that/might/have/it && git cat-file -t "$BLOB_HASH" 2>/dev/null && git cat-file -p "$BLOB_HASH"

# 5. Check if a .DS_Store contaminated .git/refs
git fsck --no-dangling 2>&1 | grep -i "badRefName\|DS_Store"
find .git/refs -name ".DS_Store"  # remove these — they break ref parsing

# 6. Repair index, only after "Evidence Preservation" below printed PRESERVED for this repo
git read-tree HEAD  # rebuilds index from HEAD tree; does NOT touch working tree files
```

## Attack Pattern: Staged Repository Replacement

The highest-severity pattern: an adversarial process replaces the entire `.git/index` with a
different project's file tree. From git's perspective, every file in the repo appears deleted
and every file from the injected project appears added.

**Detection:**

```bash
git ls-files --stage 2>/dev/null | head -20
# If filenames don't match this repo's structure → replacement attack
```

**Confirmation:** Compare staged filenames against known project files. If staged content is
from a completely different project, the index was replaced wholesale.

**Why it works:** The `.git/index` is a plain binary file. Any process with filesystem write
access can replace it. The replacement doesn't appear in `git log`. It only fires when
`git status` or `git diff` is run — or when an unsuspecting `git commit` is executed.

## Cross-Repo Correlation

When multiple repos share the **same missing blob hash**, the writes were coordinated:

```text
praxis-aegis:  fatal: unable to read b6651396...  ← same
context-synapse: fatal: unable to read b6651396...  ← same
secure-pride:  fatal: unable to read b6651396...  ← same
```

A shared hash means a single blob object was being written simultaneously into multiple repos'
object stores when the process was killed. The write never completed; the index entries pointing
to it remain as evidence of the intended operation.

Different hashes across repos indicate different write stages — the process was further along in
some repos than others, revealing write ordering and priority.

## CLAUDE.md Semantic Attack Vector

If the staged index contains a CLAUDE.md blob, read it:

```bash
# Get the staged CLAUDE.md hash
CLAUDE_BLOB=$(git ls-files --stage 2>/dev/null | grep "CLAUDE.md" | awk '{print $2}')
# Try to read it (may exist in a sibling repo's object store)
cd /sibling/repo && git cat-file -p "$CLAUDE_BLOB" 2>/dev/null
# Compare hash to HEAD
git ls-tree HEAD CLAUDE.md
```

A staged CLAUDE.md from a different project would cause future AI sessions in the repo to
operate under the wrong project context — a semantic attack on AI governance rather than
a code attack. Check: does the staged CLAUDE.md match HEAD? Does it match another project's
CLAUDE.md? Does the content differ from what you expect?

## Variant: Remote Refs Rewritten by a Bot or App

Everything above reads the local index. A GitHub App with write access never touches it: it
rewrites the branch on GitHub, and the only local symptom is "ahead N, behind M". Local commits
that were already pushed then look unpushed. **Do not push or force-push to "fix" it** until you
know which side holds the content.

**1. Who moved the ref.** `git log` cannot say. The committer name is a claim; GitHub's activity
log records the authenticated actor and the before/after commits:

```bash
gh api "repos/OWNER/REPO/activity?ref=refs/heads/BRANCH" \
  --jq '.[] | "\(.timestamp) \(.activity_type) \(.actor.login) \(.before[0:7])->\(.after[0:7])"'
git reflog show --date=iso origin/BRANCH   # when this clone learned of it: "forced-update"
```

**2. Whether content was lost.** List the local commits the remote no longer has:

```bash
git fetch origin && git cherry -v origin/BRANCH BRANCH
git log --oneline --merges origin/BRANCH..BRANCH
```

`+` means no equivalent patch is upstream: stop and read that commit. `-` means an equivalent patch
appears in upstream *history*, which is weaker than it looks: it may have been reverted since. And
`git cherry` skips merge commits, so conflict resolutions never show up; the second command lists them.

So all `-` does not make a reset safe. This block checks the content itself: it merges the local
branch into the remote one in memory (git 2.38+) and continues only if that adds nothing. It also
requires `BRANCH` to be the branch you have checked out, because `git reset` moves whichever branch
that is, and it keeps a backup branch:

```bash
(
  set -eu
  BRANCH=your-branch
  local_ref="refs/heads/$BRANCH"; remote_ref="refs/remotes/origin/$BRANCH"
  stop() { echo "STOP: $1. Nothing was moved." >&2; exit 1; }
  [ "$(git symbolic-ref -q HEAD)" = "$local_ref" ] || stop "$BRANCH is not checked out here"
  changes=$(git status --porcelain) || stop "git status failed"
  [ -z "$changes" ] || stop "the working tree is not clean"
  git fetch origin || stop "fetch failed"
  want=$(git rev-parse --verify "$remote_ref^{tree}") || stop "no origin/$BRANCH"
  merged=$(git merge-tree --write-tree "$remote_ref" "$local_ref") || stop "conflict, or merge-tree failed"
  [ "$merged" = "$want" ] || stop "$BRANCH holds content origin/$BRANCH lacks"
  git branch "backup/$BRANCH-$(date +%Y%m%d-%H%M%S)" "$local_ref"
  git reset --keep "$remote_ref"
)
```

On `STOP`, read the commits listed above and `git diff origin/BRANCH BRANCH` before moving anything.

**3. Everything else that account did.** `collector/remote-refs.mjs` reads one actor's writes across
your repos with GET requests only, and uploads nothing. **This plugin does not ship it**: clone
[git-forensics-agent](https://github.com/mazze93/git-forensics-agent) outside the repo under
investigation and give its absolute path, so a same-named file in that repo is never what runs:

```bash
AGENT=/absolute/path/to/git-forensics-agent
EVIDENCE=/absolute/path/to/private/case-$(date +%F)
node "${AGENT:?}/collector/remote-refs.mjs" collect --actor 'some-app[bot]' --owned --case "${EVIDENCE:?}/github"
node "${AGENT:?}/collector/remote-refs.mjs" analyze --case "${EVIDENCE:?}/github"
```

| Verdict | Meaning |
|---|---|
| `EQUIVALENT_REWRITE` | Force-push kept every commit's changes; only the IDs moved |
| `CONTENT_LOST_OR_CHANGED` | A dropped commit has no match. Recover it from a clone or reflog first |
| `CONTENT_INTRODUCED` | Commits appeared that are not on the default branch. Read them |
| `MATCHES_PR` / `MERGE_DIFFERS_FROM_PR` | Whether the merge commit equals the PR that was reviewed |
| `INCONCLUSIVE` | Could not compare. Not clean |

**4. Revoke, in this order.** Collect evidence, then uninstall the App
(`github.com/settings/installations`), then revoke its OAuth grant (`github.com/settings/applications`).
Removing the desktop app does neither. Activity dated after a "containment" step means that step
missed the credential that was in use.

**What this cannot show:** who prompted the bot, or what it read. An approval on a PR may also be
the bot's own: check the reviewer and the commit it approved before trusting `APPROVED`.

## Evidence Preservation

Before repairing any index:

1. Record the missing blob hash(es) — they are the evidence
2. From inside each repo, save the raw index, its listing and the fsck output. Set `EVIDENCE` here
   even if you set it earlier; the block stops if anything could not be saved:

```bash
EVIDENCE=/absolute/path/to/private/case-$(date +%F)
(
  set -eu
  mkdir -p "${EVIDENCE:?set it to a private case directory}"
  cd "$(git rev-parse --show-toplevel)"
  out="$EVIDENCE/forensic-index-$(basename "$PWD")"
  [ ! -e "$out.index" ] && [ ! -e "$out.txt" ] || { echo "STOP: $out exists" >&2; exit 1; }
  index=$(git rev-parse --git-path index)
  cp "$index" "$out.index"
  cmp "$index" "$out.index"
  { git ls-files --stage 2>&1 || echo "ls-files exit $?"; } > "$out.txt"
  { git fsck --no-dangling 2>&1 || echo "fsck exit $?"; } >> "$out.txt"
  echo "PRESERVED: $out.index and $out.txt"
)
```

3. Note shared hashes across repos and the correspondence between hash and filename

**No `PRESERVED` line means no repair.** `git read-tree HEAD` discards the staged state for good.

After preservation, repair with `git read-tree HEAD`. The missing objects remain missing
(they were never written) — repair only replaces the corrupted index pointers.

## What `git read-tree HEAD` Does and Does NOT Do

- **Does**: Rebuilds `.git/index` from HEAD's committed tree. Working tree files untouched.
- **Does NOT**: Modify any committed objects, blob content, or working tree files.
- **Does NOT**: Delete the missing objects (they were never written; they stay missing in fsck).
- Safe to run on a repo with missing blob objects — it bypasses the corrupted index entirely.

## Common Mistakes

| Mistake | Consequence |
|---------|-------------|
| Running `git reset HEAD` before reading index | May fail with same missing-blob error; also loses index state |
| Removing `.DS_Store` from `.git/refs/` without checking fsck first | Fix the symptom; may miss deeper corruption |
| Assuming clean `git log` means clean repo | Index and working tree are separate from commit history |
| Repairing index before recording staged content | Loses the only artifact showing what was staged |
| Force-pushing a branch that is "ahead N, behind M" | Overwrites the remote side before you know what it holds |
| Uninstalling the desktop app and calling it contained | The GitHub App keeps its write access |
| Checking only the affected repo | Cross-repo correlation requires checking all repos in the workspace |

## Origin: Validated Against 2026-05-20 Incident

This skill was written after hands-on forensics of a coordinated 7-repo git index
replacement by the OpenAI Codex VS Code extension. The `git ls-files --stage` approach,
cross-repo blob correlation, and CLAUDE.md semantic attack pattern were all identified
during that investigation. The RED phase is documented in:
`~/.claude/projects/-Users-daedalus/memory/incident-20260520.md`
