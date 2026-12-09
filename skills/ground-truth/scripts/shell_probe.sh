# shell_probe.sh: measure what commands MEAN in the shell you are running in.
#
# SOURCE it, don't execute it:   source skills/ground-truth/scripts/shell_probe.sh
# Aliases, functions and shell options exist only in the calling shell (an agent's
# tool shell replays a snapshot of the user's rc files). A child process would
# measure a clean shell instead and report the wrong answer.
#
# Read-only: no writes, no network. Prints KEY  VALUE lines, stable order, so two
# runs (or two machines, or yesterday's saved output) can be diffed directly.
# Adapted from a 2026-11-25 shell-divergence audit that found an agent shell, a
# human's interactive shell and a clean shell disagreeing on 9 of 12 probes.

_gt() { printf '%-15s %s\n' "$1" "$2"; }
_gt shell        "${ZSH_VERSION:+zsh $ZSH_VERSION}${BASH_VERSION:+bash $BASH_VERSION}"
_gt agent-env    "CLAUDECODE=${CLAUDECODE:-<unset>} AI_AGENT=${AI_AGENT:-<unset>}"
for _c in rm ls cat cp mv grep sed find echo; do
  _gt "$_c" "$(type "$_c" 2>&1 | head -1)"
done
for _c in python3 node git gh; do
  _p="$(command -v "$_c" 2>/dev/null)"
  _v="$("$_c" --version 2>&1 | head -1)"
  _gt "$_c" "${_p:-<none>}${_p:+ | $_v}"
done
_gt sed-flavor   "$(sed --version >/dev/null 2>&1 && echo GNU || echo BSD)"
_gt timeout      "$(command -v timeout 2>/dev/null || command -v gtimeout 2>/dev/null || echo '<none>')"
_gt LC_ALL       "${LC_ALL:-<unset>}"
_gt noclobber    "$( (set -o | grep -E '^noclobber') 2>/dev/null | tr -s ' ' || echo n/a)"
_gt glob-nomatch "$(eval 'echo https://example.invalid/a?b=1' 2>&1)"
_gt caret-glob   "$(eval 'echo ^x' 2>&1)"
_gt hash-glob    "$(eval 'echo id=1#frag' 2>&1)"
_gt echo-escape  "$(echo 'A\x42\nC' | od -c | head -1 | cut -c9- | tr -s ' ')"
unset -f _gt 2>/dev/null; unset _c _p _v
