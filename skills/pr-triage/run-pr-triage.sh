#!/usr/bin/env zsh
# run-pr-triage.sh — Discover all mazze93 repos with open PRs, then run triage.
#
# Usage:
#   ./run-pr-triage.sh                     # terminal output
#   ./run-pr-triage.sh --render slack      # Slack JSON (pipe to webhook)
#   ./run-pr-triage.sh --render github     # GitHub Markdown
#   ./run-pr-triage.sh --output report.md  # Write to file
#
# Requirements: gh CLI installed + authenticated (gh auth login)

set -euo pipefail

SCRIPT_DIR="${0:A:h}"
CONFIG_FILE="${SCRIPT_DIR}/.claude/pr-triage.json"

# ── Preflight ────────────────────────────────────────────────────────────────

if ! command -v gh &>/dev/null; then
  print -u2 "[pr-triage] gh CLI not found. Install: brew install gh"
  exit 1
fi

if ! gh auth status &>/dev/null; then
  print -u2 "[pr-triage] Not authenticated. Run: gh auth login"
  exit 1
fi

if ! command -v python3 &>/dev/null; then
  print -u2 "[pr-triage] python3 not found. Install: brew install python"
  exit 1
fi

# ── Discover repos with open PRs ────────────────────────────────────────────

print -u2 "[pr-triage] Discovering mazze93 repos with open PRs..."

# One search instead of a call per repo. A failed search stops here (set -e)
# rather than passing for "no open PRs". Archived repos are read-only: skipped.
FOUND=$(gh search prs --owner mazze93 --state open --archived=false --limit 1000 \
  --json repository --jq '[.[].repository.nameWithOwner] | unique | .[] | @json')

if [[ -z "$FOUND" ]]; then
  print -u2 "[pr-triage] No open PRs found across any mazze93 repos."
  exit 0
fi

REPOS_WITH_PRS=("${(@f)FOUND}")
print -u2 "[pr-triage] ${#REPOS_WITH_PRS[@]} repo(s) have open PRs."

# ── Build temp config ────────────────────────────────────────────────────────

REPO_JSON=$(IFS=,; echo "${REPOS_WITH_PRS[*]}")
TEMP_CONFIG=$(mktemp /tmp/pr-triage-XXXXXX.json)
trap "rm -f ${TEMP_CONFIG}" EXIT

cat > "$TEMP_CONFIG" <<EOF
{
  "repos": [${REPO_JSON}],
  "reviewer_response_hours": 48,
  "abandon_days": 5,
  "staleness_warning_days": 3,
  "render": "terminal"
}
EOF

# ── Run triage ───────────────────────────────────────────────────────────────

PYTHONPATH="${SCRIPT_DIR}${PYTHONPATH:+:${PYTHONPATH}}" python3 "${SCRIPT_DIR}/pr_triage.py" --config "$TEMP_CONFIG" "$@"
