#!/usr/bin/env bash
# Adversarial probes for hooks/commit-trailer-guard.sh: the 5 Cursor Bugbot
# findings left unresolved on PR #29 (all raised on 35deac2), re-run against
# the hook as merged.
#
# Run:  bash hooks/tests/commit-trailer-guard.bugbot-probes.sh [path/to/hook]
#       (default: the hook beside this directory)
# Exit: 0 when every probe holds, 1 otherwise.
#
# Provenance: written 2026-11-28 to verify the PR #29 threads before they were
# resolved. The run on 45e87f6 (v1) passed 18/19. The failure, an escaped quote
# inside -m text, was fixed in PR #31 (v1.1, 809c096), which also added the
# regression cases to commit-trailer-guard.test.sh. Evidence of both runs:
# hooks/tests/evidence/commit-trailer-guard-bugbot-probes-*.txt
#
# Each case is the scenario Bugbot described plus nearby variants, with
# controls that must stay silent. The sandbox HEAD carries the sign-off, so a
# check that wrongly reuses HEAD's message shows up as silent rather than deny.
# Builds a throwaway repo under mktemp -d; nothing outside it is touched.
set -uo pipefail

HOOK="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/commit-trailer-guard.sh}"
HOOK="$(cd "$(dirname "$HOOK")" && pwd)/$(basename "$HOOK")"
SO='Signed-off-by: Mazze LeCzzare Frazer'

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
# Isolate from the machine. user.name is deliberately NOT mazze's, so -s never
# satisfies the check here and only real sign-off text can.
printf '[user]\n\tname = probe\n\temail = probe@example.invalid\n' > "$T/gitconfig"
export GIT_CONFIG_GLOBAL="$T/gitconfig" GIT_CONFIG_NOSYSTEM=1
unset GIT_AUTHOR_EMAIL GIT_COMMITTER_EMAIL GIT_AUTHOR_NAME GIT_COMMITTER_NAME

SB="$T/sandbox"; mkdir -p "$SB"; cd "$SB" || exit 1
git init -q .
git commit -q --allow-empty -m "init" -m "$SO <mazze@mazzeleczzare.com>"
printf 'msg\n\n%s\n' "$SO" > signed.txt

pass=0; fail=0
run() {  # run <deny|silent> <label> <command>
  local out verdict
  out="$(jq -cn --arg c "$3" --arg d "$SB" '{tool_input:{command:$c},cwd:$d}' | bash "$HOOK")"
  [[ "$out" == *'"deny"'* ]] && verdict=deny || verdict=silent
  if [[ "$verdict" == "$1" ]]; then pass=$((pass+1)); echo "ok    $1  $2"
  else fail=$((fail+1)); echo "FAIL  want $1 got $verdict  $2"; fi
}
NL=$'\n'

# ── F1 (High) heredoc piped to a shell runs its body ──────────────────────────
run deny   "F1 cat <<EOF | bash"            "cat <<EOF | bash${NL}git commit -m x${NL}EOF"
run deny   "F1 cat <<EOF | sudo sh"         "cat <<EOF | sudo sh${NL}git commit -m x${NL}EOF"
run deny   "F1 cat <<EOF | /bin/zsh"        "cat <<EOF | /bin/zsh${NL}git commit -m x${NL}EOF"

# ── F2 (High) a path ending in sh/bash is not a shell ─────────────────────────
run silent "F2 cat > run.sh <<EOF"          "cat > run.sh <<EOF${NL}git commit -m x${NL}EOF"
run silent "F2 cat > docs/bash.md <<'EOF'"  "cat > docs/bash.md <<'EOF'${NL}git commit -m x${NL}EOF"
run silent "F2 tee x-bash <<EOF"            "tee x-bash <<EOF${NL}git commit -m x${NL}EOF"

# ── F3 (High) --no-edit must not always reuse HEAD ────────────────────────────
run deny   "F3 --no-edit -m unsigned"            "git commit --no-edit -m unsigned"
run deny   "F3 merge finish, MERGE_MSG unsigned" "git commit --no-edit"
run silent "F3 --amend --no-edit, HEAD signed"   "git commit --amend --no-edit"
printf 'Merge x\n\n%s\n' "$SO" > .git/MERGE_MSG
run silent "F3 merge finish, MERGE_MSG signed"   "git commit --no-edit"
rm -f .git/MERGE_MSG

# ── F4 (Medium) flags quoted inside the message are text ──────────────────────
run deny   "F4 -m \"see -C HEAD\""                   'git commit -m "see -C HEAD"'
run deny   "F4 -m 'use -F signed.txt'"               "git commit -m 'use -F signed.txt'"
run deny   "F4 --message=\"-c HEAD\""                'git commit --message="-c HEAD"'
run deny   "F4 -am \"--reuse-message=HEAD\""         'git commit -am "--reuse-message=HEAD"'
run deny   "F4 escaped quote: -m \"a \\\" -C HEAD\"" 'git commit -m "a \" -C HEAD"'
run silent "F4 control: real -C HEAD"                "git commit -C HEAD"
run silent "F4 control: real -F signed.txt"          "git commit -F signed.txt"

# ── F5 (Low) backticks start a command ────────────────────────────────────────
run deny   "F5 echo \`git commit -m x\`"    'echo `git commit -m x`'
run deny   "F5 x=\`git commit -m x\`"       'x=`git commit -m x`'

echo; echo "$pass passed, $fail failed"
[[ $fail -eq 0 ]]
