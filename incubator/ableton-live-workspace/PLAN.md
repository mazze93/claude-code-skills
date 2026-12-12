# ableton-live: plan (2026-12-12)

**Ask, restated.** A Claude Code plugin that lets Claude control Ableton Live 12 Lite on this
Mac directly (not by screen clicks). Candidates are found by search, then quarantined,
inventoried and harvested with harvest-moon. Only what holds up gets re-authored into
Mazze's own plugin. Draft PR in claude-code-skills, house gates throughout.

**Facts checked on disk (2026-12-12).**
- Live 12 Lite 12.4.16, running. Embedded Python **3.11** (pyc magic 3495).
- Lite has **7 control-surface slots**. Slot 1 = `KeyLab_Essential_mk3` on `KL Essential 49 mk3 (MIDI)`;
  slots 2–7 are free.
- `KL Essential 49 mk3 (MIDI)` output has **Sync=true** (MIDI clock). The plugin must never touch
  MIDI port or sync settings.
- User Library: `~/Music/Ableton/User Library`. No `Remote Scripts/` folder yet.
- Lite has no Max for Live, which rules out every M4L-based integration.

**Candidates** (HEAD commits pinned 2026-12-12):
| Repo | Commit | Transport |
|---|---|---|
| ahujasid/ableton-mcp | b13266a7 | TCP socket in Live + MCP server |
| ideoforms/AbletonOSC | 0ca68214 | OSC over UDP 11000/11001, LOM-wide |
| leolabs/ableton-js | 63bf873c | JSON over UDP, Node client |
| opendining/ableton-mcp-server | 1eb62878 | TCP :16619, "runs Python code sent from Claude" (risk exemplar) |

## Phases
0. Facts + candidates + intent row. ✓
1. harvest-moon v0.3: code-risk rules (exec/eval, all-interface binds, subprocess, network listen),
   each with a test and a mutant. Inventory isn't trusted until this exists.
2. Quarantine + inventory all four; verify every high finding by reading; harvest.
3. Design from the ledger: Remote Script (Python 3.11, localhost only, allowlisted commands, no
   exec) + stdlib stdio MCP server (no uvx/npx) + skill.
4. Build + offline tests against a fake Live object model; mutation check.
5. **GATE (Mazze):** install into User Library and enable slot 2. Not done without a yes.
6. Draft PR (base: skills/harvest-moon until #46 merges).
