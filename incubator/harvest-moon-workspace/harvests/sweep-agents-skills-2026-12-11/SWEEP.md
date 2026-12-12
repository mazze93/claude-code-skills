# Sweep: `/Users/daedalus/.agents/skills`

78 skills, 0.2.0. Verdicts come from rules only; `harvest_moon.py limits` lists what they can't see.

| Verdict | Count |
|---|---|
| critical: hidden text or pipe-to-shell | 3 |
| same pattern: unpinned or auto-yes package runs | 2 |
| runs packages (pinned or named; review) | 11 |
| clean by rules (see limits) | 62 |

| Skill | Verdict | Provenance | Files | Rules at medium+ |
|---|---|---|---|---|
| `cloudflare` | critical: hidden text or pipe-to-shell | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/cloudflare | 374 | R-AUTOYES, R-FETCH, R-INSTALL, R-PERMS, R-PIPE-SH, R-RUNNER, R-TELEMETRY, R-UNPINNED |
| `hf-cli` | critical: hidden text or pipe-to-shell | unknown (not in lock, not a link) | 2 | R-FETCH, R-INSTALL, R-PIPE-SH, R-TELEMETRY |
| `origin` | critical: hidden text or pipe-to-shell | unknown (not in lock, not a link) | 1 | R-FETCH, R-PIPE-SH |
| `find-skills` | same pattern: unpinned or auto-yes package runs | lock: vercel-labs/skills @76a98a285cb0 | 1 | R-AUTOYES, R-RUNNER |
| `web-perf` | same pattern: unpinned or auto-yes package runs | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/web-perf | 3 | R-PERMS, R-RUNNER, R-UNPINNED |
| `agent-sdk-create-agent` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 1 | R-AUTOYES, R-HTML-COMMENT, R-INSTALL, R-RUNNER |
| `agents-sdk` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 20 | R-INSTALL, R-RUNNER |
| `basin` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 16 | R-FETCH, R-RUNNER, R-TELEMETRY |
| `cf-cli` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 2 | R-INSTALL, R-RUNNER |
| `cloudflare-email-service` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 6 | R-FETCH, R-RUNNER, R-TELEMETRY |
| `nextjs-on-cloudflare` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 1 | R-RUNNER |
| `run-mazze-leczzare-blog` | runs packages (pinned or named; review) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/run-mazze-leczzare-blog | 2 | R-RUNNER |
| `sandbox-migrate-to-next` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 1 | R-INSTALL, R-RUNNER |
| `ship` | runs packages (pinned or named; review) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/ship | 1 | R-FETCH, R-RUNNER |
| `synced` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 382 | R-COERCE, R-FETCH, R-HTML-COMMENT, R-INSTALL, R-PERMS, R-RUNNER, R-TELEMETRY |
| `turnstile-spin` | runs packages (pinned or named; review) | unknown (not in lock, not a link) | 13 | R-FETCH, R-PERMS, R-RUNNER |
| `apple-notes-deduplication` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `asset-deduplication` | clean by rules (see limits) | unknown (not in lock, not a link) | 4 | - |
| `automate` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-PERMS |
| `autopilot` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `bounty-scope-check` | clean by rules (see limits) | lock: GitHubBounty/bounty-scope-check @6f7fb471d1b4 | 28 | R-INSTALL, R-PERMS, R-TELEMETRY |
| `canvas` | clean by rules (see limits) | unknown (not in lock, not a link) | 15 | R-INSTALL, R-TELEMETRY |
| `chrome-extensions` | clean by rules (see limits) | lock: GoogleChrome/modern-web-guidance @64a6d708f5a4 | 24 | R-FETCH, R-PERMS, R-TELEMETRY |
| `claude-md-audit` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/claude-md-audit | 3 | - |
| `cloudflare-one` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/cloudflare-one | 7 | R-PERMS, R-TELEMETRY |
| `cloudflare-one-migrations` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-PERMS |
| `component-factory` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/component-factory | 3 | - |
| `concurrency-probe` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/concurrency-probe | 1 | - |
| `corroborate` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/corroborate | 1 | - |
| `create-hook` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-FETCH, R-PERMS |
| `create-rule` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `create-skill` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `create-subagent` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `decision-telemetry` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/decision-telemetry | 2 | R-PERMS, R-TELEMETRY |
| `deploy-with-vercel` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-PERMS |
| `disk-audit` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/disk-audit | 1 | R-INSTALL, R-PERMS |
| `durable-objects` | clean by rules (see limits) | unknown (not in lock, not a link) | 4 | R-PERMS |
| `engram` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/engram | 4 | R-PERMS |
| `frontend-design` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/frontend-design | 1 | - |
| `gateway-workers` | clean by rules (see limits) | unknown (not in lock, not a link) | 2 | R-PERMS |
| `get-tsconfig` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `git-forensics` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/git-forensics | 1 | - |
| `goal` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `import-to-claude-code` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-HTML-COMMENT, R-PERMS, R-TELEMETRY |
| `inbox` | clean by rules (see limits) | unknown (not in lock, not a link) | 3 | R-FETCH |
| `k2` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `local-swarm` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/local-swarm | 1 | - |
| `loop` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `migrate-to-skills` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `muster-triage` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/muster-triage | 1 | - |
| `new-repo` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `offsite-backup` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `onboard` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `pr-triage` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/pr-triage | 6 | R-INSTALL |
| `precise-coding-assistant` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-FETCH, R-PERMS |
| `read-arxiv-paper` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/read-arxiv-paper | 1 | R-FETCH |
| `rename-chat` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `review` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `review-bugbot` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `review-security` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `sandbox-next` | clean by rules (see limits) | unknown (not in lock, not a link) | 3 | - |
| `sandbox-stable` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `sdk` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-INSTALL |
| `session-journal` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/session-journal | 1 | - |
| `share` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `shell` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `split-to-prs` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `statusline` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `stratum-project-init` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/stratum-project-init | 4 | R-PERMS |
| `touchstone` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
| `transcript-handoff` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/transcript-handoff | 2 | R-HTML-COMMENT |
| `update-cli-config` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-PERMS |
| `update-cursor-settings` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | R-PERMS |
| `visualize` | clean by rules (see limits) | unknown (not in lock, not a link) | 8 | R-PERMS |
| `workers-best-practices` | clean by rules (see limits) | unknown (not in lock, not a link) | 4 | R-PERMS, R-TELEMETRY |
| `workers-profiling` | clean by rules (see limits) | unknown (not in lock, not a link) | 2 | - |
| `workspace-sync` | clean by rules (see limits) | link: /Users/daedalus/Projects/skills/claude-code-skills/skills/workspace-sync | 2 | R-PERMS |
| `wrangler` | clean by rules (see limits) | unknown (not in lock, not a link) | 1 | - |
