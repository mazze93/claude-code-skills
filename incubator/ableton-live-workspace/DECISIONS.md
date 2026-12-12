# ableton-live: decisions

## 2026-12-12 · Assumption checked: Lite can host our Remote Script
- **Assumption:** Live 12 Lite loads custom control-surface scripts.
- **Checked:** Log.txt lists MidiRemoteScript slots 1–7, and slot 1 already runs `KeyLab_Essential_mk3`
  from the bundled scripts. Live loads `User Library/Remote Scripts/` (the folder doesn't exist yet).
  It has not been tested end to end: that's gate 5.
- Nothing Ableton-related exists in the workspace (WORKSPACE.md, creative/, tools/).

## 2026-12-12 · Stack on skills/harvest-moon
- **Why:** the inventory needs code-risk rules harvest-moon doesn't have yet (its own `limits` says so).
  The draft PR targets `skills/harvest-moon`; retarget it to main when #46 merges.

## 2026-12-12 · Install into Live is a separate gate
- **Why:** it runs our code inside Live beside the KeyLab script and its clock output. Everything
  before it is offline. Reversible (delete the folder, set the slot to None), but Mazze's call.

## 2026-12-12 · No uvx / npx / pip in the plugin
- **Why:** the harvest-moon decision (2026-12-11). The MCP server is stdlib Python, run with `python3 -I`.

## 2026-12-12 · Mutation checks need a control run
- **What happened:** the plugin's first mutation check reported 22/22 killed. A control run (the unmutated
  copy must be green) showed a flaky test, `test_client_count_is_bounded`: 6 connects before one poll
  overflowed the OS backlog. With it fixed, **two mutants survived**: the symlinked-token test pointed at a
  token that was already invalid, and the installer rerun test never checked the exit code. Both are fixed,
  so 22/22 is now real. The same control was added to harvest-moon's checker (29/29).
- **Why it matters:** a red suite kills every mutant. Without a control, "all killed" can mean "all broken".

## 2026-12-12 · Incubator, not a shipped plugin
- `incubator/ableton-live/` has the full plugin layout (`.claude-plugin/plugin.json`, `.mcp.json`,
  `skills/`), but it is not in skill-map.json. It ships only after gate 5 proves it inside Live.
