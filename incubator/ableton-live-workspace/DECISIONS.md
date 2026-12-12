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
