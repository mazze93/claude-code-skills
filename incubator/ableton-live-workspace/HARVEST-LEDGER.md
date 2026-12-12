# Ableton harvest ledger (2026-12-12)

Four candidates, each quarantined at a pinned commit and inventoried with harvest-moon v0.3.
Records: `incubator/harvest-moon-workspace/harvests/<repo>@<sha12>/`. All four are MIT-licensed,
and no text or code is copied from any of them. Every idea below is re-authored.

## Verified findings (each read at the line, not taken from a count)

| Candidate | Commit | Finding | Where | Verdict |
|---|---|---|---|---|
| opendining/ableton-mcp-server | 1eb62878 | Remote Script `eval(code, scope)`, then `exec(code, scope)`, on code arriving over TCP | `ableton/__init__.py:153,164` | **Rejected as a design.** Any local process on port 16619 can run arbitrary Python inside Live |
| ideoforms/AbletonOSC | 0ca68214 | OSC server binds `0.0.0.0` by default | `abletonosc/osc_server.py:15` | Unauthenticated UDP control from the whole LAN. Counter-example for binding |
| ahujasid/ableton-mcp | b13266a7 | Binds `127.0.0.1` (env override `ABLETON_MCP_HOST`), no exec; 47 named commands; install via `uvx` | `AbletonMCP_Remote_Script/__init__.py:24-33, 931-1075` | Strong reference; the `uvx` install path is discarded |
| leolabs/ableton-js | 63bf873c | Binds `127.0.0.1`; no exec or subprocess; no worker threads | `midi-script/Config.py:6`, `AbletonJS.py:99-125` | Cleanest by the rules |

Rule correction from this harvest: code rules on a comment line are info. ahujasid's
`# Loopback, not 0.0.0.0` read as binding every interface. Test and mutant added (29/29).

## Idea ledger

| Idea | From | Lands in | Adaptation | Sources | Standing | Check | Status |
|---|---|---|---|---|---|---|---|
| **Live API only on Live's main thread.** Socket work is handed to the thread Live calls the script on | ahujasid `_drain_commands` asserts the thread; ableton-js polls its socket from `schedule_message` | `remote_script/ClaudeLive/claude_live.py` | No worker threads at all. A non-blocking socket is polled from `update_display`, with a per-tick command budget (ahujasid's `MAX_COMMANDS_PER_TICK`) | 2 | robust | Unit test: the server makes no threads, and every Live call happens inside `poll()` | proposed |
| **Loopback only** | ahujasid `HOST` default; ableton-js `WEBSOCKET_HOST`; AbletonOSC as the counter-example | `core.py` | Hard-coded `127.0.0.1`, with no env override | 2 (+1 counter-example) | robust | Test: the bound address is 127.0.0.1; a mutant that widens it is killed | proposed |
| **Commands from a named allowlist, never by evaluation** | ahujasid's explicit dispatch; opendining as the counter-example | `core.py` COMMANDS | Each command declares typed, range-checked arguments | 2 | robust | Test: unknown command refused; mutation check | proposed |
| **Token on every request** | ahujasid's own comment names the threat ("anything that can reach the port controls the DAW") but nothing closes it | `core.py`, installer | A 256-bit token in a 0600 file under `~/Library/Application Support/ClaudeLive/`; `hmac.compare_digest`; no token, no listener (fails closed) | 1 (the threat statement) | fragile | Test: a request without the token or with a wrong token is refused (measured run → 2) | proposed |
| **OS-chosen port written to a file** | ableton-js `port files` option | `core.py`, `mcp/server.py` | Bind port 0, write the port beside the token, and the client reads both | 1 | fragile | End-to-end test uses it | proposed |
| **Bounded everything** | ahujasid `MAX_PENDING_COMMANDS`; ableton-js lag warnings | `core.py` | Max line 256 KiB, max 4 clients, max 2048 notes per call, values clamped to the parameter's min/max | 2 | robust | Tests per bound | proposed |
| **Lag self-report** | ableton-js `tick()` warns when the main thread lags > 200 ms | `claude_live.py` | Logged to Live's log only; never sent anywhere | 1 | fragile | none | proposed |
| Load browser items / import files by absolute path | ahujasid `load_browser_item`, audio import | — | — | — | — | — | **withdrawn**: ahujasid's own comment lists path import as part of the exposure; not needed for v1 |
| Expose the whole Live Object Model by reflection | AbletonOSC `getattr(target, prop)` | — | — | — | — | — | **withdrawn**: breadth by reflection is what makes an allowlist meaningless |
| Never touch MIDI port, sync or control-surface preferences | Mazze's setup (KeyLab main out `Sync=true`) | everything | No command reads or writes MIDI preferences | 1 | fragile | grep test: no `preferences`/`midi_port` access in the script | proposed |

## Unit review

The novelty-ranked `HARVEST.md` unit reviews in each record are **not done**. For code integrations
the value was in the code paths read above, not in prose units. That makes it a second data point
against the novelty ranking, recorded here rather than hidden.
