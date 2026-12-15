---
name: ableton-live
description: Control Ableton Live 12 on this Mac directly through the ableton-live MCP tools (tempo, transport, tracks, MIDI clips and notes, mixer, device parameters, scenes, undo) instead of clicking the screen. Use when asked to make, edit, play or inspect something in Live, or to set up or troubleshoot the ClaudeLive bridge.
---

# ableton-live

Claude talks to Live through **ClaudeLive**, a Remote Script running in one of Live's
control-surface slots. It listens only on `127.0.0.1`, needs a token on every request,
and accepts only the commands the `ableton-live` MCP server lists. It can't evaluate
code, load files by path or change MIDI settings.

## Before the first command

Call `ping`. If it says ClaudeLive isn't listening, check, in order:
1. Live is open.
2. In Live: Settings > Link, Tempo & MIDI > Control Surface. **ClaudeLive** is in a slot
   with Input and Output set to None.
3. `python3 -I scripts/install.py --check` (from the plugin directory) reports `check: ok`.

**Never change the other control-surface slots or any MIDI port's Track/Sync/Remote
setting.** On this Mac, slot 1 runs `KeyLab_Essential_mk3`, and Live sends MIDI clock to
the KeyLab's main output. The bridge has no command that touches them, and setup
instructions must not suggest it.

## Working in Live

- **Read before you write.** `get_song`, `list_tracks` and `get_track` give indexes. Indexes
  start at 0 and shift when tracks are added, so read again after `create_midi_track`.
- **Times are in beats**, not seconds or bars. At 4/4, bar 3 starts at beat 8.
- **Notes:** `create_clip` (length in beats, empty slot, MIDI track), then `add_notes` in
  batches of up to 2048. Pitch 60 = middle C. Velocity defaults to 100.
- **Values are clamped** to each control's range, and the reply shows the value Live
  actually took. Report that value, not the one you asked for.
- **Undo** is one Live undo step per call. After a run of changes, tell Mazze how many
  steps it would take to back out.
- **Live 12 Lite limits** (track and scene counts, the set of devices) surface as "Live
  refused: …" errors. Report them as they are; don't retry in a loop.

## Install and remove (Mazze runs these, or approves them)

```sh
python3 -I scripts/install.py --dry-run
```

```sh
python3 -I scripts/install.py
```

```sh
python3 -I scripts/install.py --uninstall --forget-token
```

The installer writes only `~/Music/Ableton/User Library/Remote Scripts/ClaudeLive/` and
`~/Library/Application Support/ClaudeLive/` (token 0600, directory 0700). It never edits
Live's preferences: picking the slot is a step you take in Live.

## Where this came from

Built with harvest-moon from four third-party integrations, each quarantined and read at
a pinned commit. Nothing was copied; the design was re-authored from what held up. See
the harvest ledger, kept private (security research on third-party code goes private first).
