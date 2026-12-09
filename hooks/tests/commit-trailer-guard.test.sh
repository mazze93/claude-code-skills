#!/usr/bin/env bash
# Fixture tests for hooks/commit-trailer-guard.sh.
# Run: bash hooks/tests/commit-trailer-guard.test.sh
# Expectations: DENY (permissionDecision deny) or silent.
# Builds throwaway git repos under mktemp -d; nothing outside them is touched.
set -uo pipefail

HOOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/commit-trailer-guard.sh"
fail=0; n=0

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
REAL='mazze@mazzeleczzare.com'
NOREPLY='225266999+mazze93@users.noreply.github.com'
SO="Signed-off-by: Mazze LeCzzare Frazer <$REAL>"
NR="GIT_AUTHOR_EMAIL=$NOREPLY GIT_COMMITTER_EMAIL=$NOREPLY"

# Isolate from the machine: no global/system git config, no inherited identity.
printf '[user]\n\tname = Mazze LeCzzare Frazer\n\temail = %s\n' "$REAL" > "$T/gitconfig"
export GIT_CONFIG_GLOBAL="$T/gitconfig" GIT_CONFIG_NOSYSTEM=1
unset GIT_AUTHOR_EMAIL GIT_COMMITTER_EMAIL GIT_AUTHOR_NAME GIT_COMMITTER_NAME

mkrepo() {  # mkrepo <dir> <local email or ""> <local name or ""> <HEAD message or "">
  git init -q "$1"
  [[ -n "$2" ]] && git -C "$1" config user.email "$2"
  [[ -n "$3" ]] && git -C "$1" config user.name "$3"
  if [[ -n "$4" ]]; then
    GIT_AUTHOR_EMAIL=$NOREPLY GIT_COMMITTER_EMAIL=$NOREPLY \
      git -C "$1" commit -q --allow-empty -m "$4"
  fi
}
mkrepo "$T/real"    ""        ""             "init"$'\n\n'"$SO"   # global: real email
mkrepo "$T/nr"      "$NOREPLY" ""            ""                   # local noreply
mkrepo "$T/unsign"  ""        ""             "init, no trailer"
mkrepo "$T/other"   ""        "Someone Else" ""
printf 'subject\n\n%s\n' "$SO" > "$T/real/msg-ok.txt"
mkrepo "$T/merge-bad" "" "" "init"$'\n\n'"$SO"     # signed HEAD, unsigned MERGE_MSG
printf 'Merge branch x\n' > "$T/merge-bad/.git/MERGE_MSG"
mkrepo "$T/merge-ok"  "" "" "init, no trailer"         # unsigned HEAD, signed MERGE_MSG
printf 'Merge branch x\n\n%s\n' "$SO" > "$T/merge-ok/.git/MERGE_MSG"
printf 'subject only\n' > "$T/real/msg-bad.txt"

check() {  # check <DENY|silent> <cwd> <command>
  local want="$1" cwd="$2" cmd="$3" out got
  out="$(jq -n --arg c "$cmd" --arg d "$cwd" '{tool_name:"Bash", cwd:$d, tool_input:{command:$c}}' | bash "$HOOK")"
  if   [[ "$out" == *'"deny"'* ]]; then got=DENY
  elif [[ -z "$out" ]]; then got=silent
  else got=OTHER; fi
  n=$((n+1))
  local shown="${cmd//$'\n'/⏎}"; shown="${shown//$T/\$T}"; shown="${shown//$NOREPLY/NOREPLY}"
  if [[ "$got" == "$want" ]]; then printf 'ok    %-6s %s\n' "$got" "$shown"
  else printf 'FAIL  want %s got %s  %s\n      %s\n' "$want" "$got" "$shown" "$out"; fail=$((fail+1)); fi
}
R="$T/real"

# ── not a commit: always silent ───────────────────────────────────────────────
check silent "$R" 'ls'
check silent "$R" 'git status'
check silent "$R" 'git log --grep commit'
check silent "$R" 'echo "git commit"'
check silent "$R" 'git commit-tree abc -m x'
check silent "$R" 'git show HEAD:hooks/commit-trailer-guard.sh'
check silent "$R" "cat > README.md <<'EOF'
Usage:
git commit -m \"message\"
EOF"
check silent "$R" "gh pr create --title t --body \"Steps:
git commit -m x
done\""
check silent "$R" "printf '%s\\n' 'first
git commit -m x'"

# ── compliant commits: silent ─────────────────────────────────────────────────
check silent "$R" "$NR git commit -m \"subject"$'\n\n'"$SO\""
check silent "$R" "$NR git commit -m \"\$(cat <<'EOF'
subject

body line

$SO
Co-Authored-By: Claude <noreply@anthropic.com>
EOF
)\""
check silent "$R" "git add -A && $NR git commit -m \"x $SO\""
check silent "$R" "export $NR; git commit -m \"x $SO\""
check silent "$R" "env $NR git commit -m \"x $SO\""
check silent "$T/nr" "git commit -m \"x $SO\""
check silent "$R" "cd $T/nr && git commit -m \"x $SO\""
check silent "$R" "git -C $T/nr commit -m \"x $SO\""
check silent "$R" "git -c user.email=$NOREPLY commit -m \"x $SO\""
check silent "$R" "$NR git commit -s -m x"
check silent "$R" "$NR git commit -sm x"
check silent "$R" "$NR git commit --signoff -m x"
check silent "$R" "$NR git commit -F msg-ok.txt"
check silent "$R" "$NR git commit --file=$R/msg-ok.txt"
check silent "$R" "$NR git commit --amend --no-edit"
check silent "$R" "$NR git commit -C HEAD"
check silent "$R" "GIT_COMMITTER_EMAIL=$NOREPLY git commit --author=\"Mazze <$NOREPLY>\" -m \"x $SO\""

# ── missing Signed-off-by: DENY ───────────────────────────────────────────────
check DENY "$R" "$NR git commit -m x"
check DENY "$R" "bash <<'EOF'
$NR git commit -m unsigned
EOF"
check DENY "$R" "zsh -s <<EOF
cd $T/real && git commit -m unsigned
EOF"
check silent "$R" "git commit -m \"x $SO\""
check silent "$T/nr" "cd $R && git commit -m \"x $SO\""
check DENY "$R" "cat > notes.md <<'EOF'
git commit -m doc-line
EOF
$NR git commit -m real-unsigned"
check DENY "$R" "ls && $NR git commit -m \"fix: thing\""
check DENY "$R" "$NR git commit -m \"Co-Authored-By: Claude <noreply@anthropic.com>\""
check DENY "$R" "$NR git commit -F msg-bad.txt"
check DENY "$R" "$NR git commit -F missing.txt"
check DENY "$T/unsign" "$NR git commit --amend --no-edit"
check DENY "$T/other" "$NR git commit -s -m x"
check DENY "$R" "$NR git commit"
check DENY "$R" "$NR git commit -m \"Signed-off-by: Someone Else <a@b.c>\""

# ── PR #29 review findings (cursor[bot]): one regression fixture each ───────
# 1 option injection: a dashed rev must never reach git log (it wrote files)
check DENY "$R" "git commit -C --output=$T/injected.out"
n=$((n+1)); if [[ -e "$T/injected.out" ]]; then echo "FAIL  hook wrote $T/injected.out via git log --output"; fail=$((fail+1)); else echo "ok    nofile <-C --output=... wrote nothing>"; fi
check DENY "$R" "git commit --reuse-message=--output=$T/injected2.out"
# 2 heredoc piped into a shell runs its body
check DENY "$R" "cat <<'EOF' | bash
git commit -m unsigned
EOF"
check DENY "$R" "cat <<EOF | /bin/sh
git commit -m unsigned
EOF"
# 3 a file path ending in .sh / named bash.* is not a shell
check silent "$R" "cat > x.sh <<'EOF'
git commit -m doc-line
EOF"
check silent "$R" "cat > docs/bash.md <<'EOF'
git commit -m doc-line
EOF"
# 4 --no-edit only reuses HEAD with --amend and no new message; merges use MERGE_MSG
check DENY "$R" "git commit --no-edit -m unsigned"
check DENY "$R" "git commit --amend --no-edit -m unsigned"
check DENY "$T/merge-bad" "git commit --no-edit"
check silent "$T/merge-ok" "git commit --no-edit"
# 5 flags quoted inside the message are text
check DENY "$R" "git commit -m \"see -C HEAD\""
check DENY "$R" "git commit -am \"uses -F msg-ok.txt\""
check DENY "$R" "git commit --message=\"-C HEAD\""
check silent "$R" "git commit --reuse-message=HEAD"
# 5b an escaped quote inside the message must not end it (v1.1)
check DENY "$R" "git commit -m \"a \\\" -C HEAD\""
check DENY "$R" "git commit -m \"a \\\" -s b\""
check DENY "$R" "git commit -m \"a \\\" -F msg-ok.txt\""
check silent "$R" "git commit -m \"a \\\" b $SO\""
# 6 backticks start a command
check DENY "$R" "echo \`git commit -m unsigned\`"

# ── fail-closed on unreadable input only when it mentions git commit ──────────
out="$(printf 'not json git commit -m x' | bash "$HOOK")"; n=$((n+1))
[[ "$out" == *'"deny"'* ]] && echo "ok    DENY   <unparseable input mentioning git commit>" \
  || { echo "FAIL  want DENY  <unparseable input mentioning git commit>"; fail=$((fail+1)); }
out="$(printf 'not json at all' | bash "$HOOK")"; n=$((n+1))
[[ -z "$out" ]] && echo "ok    silent <unparseable input, no commit>" \
  || { echo "FAIL  want silent  <unparseable input, no commit>"; fail=$((fail+1)); }

echo
echo "$((n-fail))/$n passed"
[[ $fail -eq 0 ]]
