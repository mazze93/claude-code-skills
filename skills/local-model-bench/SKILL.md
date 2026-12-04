---
name: local-model-bench
description: Measure whether a local model (Ollama, llama.cpp, any Anthropic- or OpenAI-compatible local server) can actually serve as an agent backend such as Claude Code pointed at localhost — whether long prompts reach it whole, tool-call reliability at real prompt sizes, decode speed, and memory headroom — with a rerunnable harness instead of one-off probes. Use when choosing a default local model, when a local agent "works" but behaves as if it forgot its instructions, before trusting a benchmark's "passed" on a long-prompt test, when setting up a local model server's context length, or when the user asks "which model can I run comfortably".
---

# local-model-bench

The failure this exists for: a local agent setup "worked" for weeks while the
server cut every ~20,000-token Claude Code prompt to ~2,000 tokens. Short
questions were answered; the system prompt, tool definitions and project
instructions were gone. Nothing errored. The client's `usage.input_tokens` said
2,050, and nobody compared it with what was sent.

So the first question is never "which model is best". It is **"does the prompt
arrive?"**, and every later number is meaningless until that is proven per model.

## 1. Prove the prompt arrives — with a positive control

Run `verify_context.py` (beside this file) against the server and each candidate:

```zsh
python3 -I verify_context.py --model <model> --ctx 32768 \
  --url http://127.0.0.1:11434 --log <server-log-file>
```

It sends a control far over the context (which **must** be cut, proving the
truncation signal is visible for this model), then a test at about half of it with a
fact planted at token 0 (which must arrive and be recalled). Exit 0 = verified.

Why each piece is there — each was a real false pass:

| Trap | What happened | Defence |
|---|---|---|
| Server default context | Ollama's default `n_ctx` is 4096; an overflowing prompt is silently cut to about half of that | Measure tokens received, not sent |
| Client can't set context | The Anthropic-compatible `/v1/messages` route has no `num_ctx`; only the server env (`OLLAMA_CONTEXT_LENGTH`) sets it | Fix at the server, then verify per model |
| Prompt cache | On a cache hit `input_tokens` counts only the uncached tail: 20,410 → 13 → 14 across three identical requests | A unique haystack per request |
| Tokenizer | A fixed "≥ 18,000 tokens" pass line failed a model whose tokenizer counted the same text as 17,688 — nothing was cut | Judge by the server's own signal, not a token threshold |
| Loose log grep | `grep truncat` also matched llama.cpp's `truncated = 0` stats lines | Match the exact message |
| Engine without the signal | One engine (Ollama's own, not llama-server) reported a 32k context yet took a 45,822-token prompt whole and logged nothing | The control decides which branch applies; report it, don't explain it away |
| Empty vs empty | A "same value" check compared two empty strings | Assert inputs are non-empty before comparing |

## 2. Fix context at the server, not the client

For Ollama run as a user service, set it in the service environment and
nothing else:

- `OLLAMA_CONTEXT_LENGTH=32768`, `OLLAMA_NUM_PARALLEL=1` (parallel slots
  multiply KV-cache memory), `OLLAMA_HOST=127.0.0.1:<port>`.
- macOS: a LaunchAgent rendered from a template with absolute paths, loaded
  with `launchctl bootstrap gui/$UID`. Point it at the stable binary path
  (`/opt/homebrew/bin/ollama`), never a resolved Cellar path that breaks on
  upgrade. Refuse to install if `brew services` already runs a second copy.
- A `status` check must assert the **running process's** environment carries
  the setting, not just that the plist file says so.
- Under `set -o pipefail` / `err_return`, `launchctl print` and `lsof` exit
  non-zero when nothing is there. Wrap "absent is fine" probes in
  `{ cmd || true }` or the installer aborts on a clean machine.

Then rerun step 1 for every model you intend to use. A server setting is
a claim; the control is the proof.

## 3. The harness shape

Write the benchmark as one rerunnable script, not a sequence of probes:

- **A private server per context setting** on its own port (e.g. 11435) with
  `NUM_PARALLEL=1` and `MAX_LOADED_MODELS=1`, so the user's own server and its
  loaded models never contaminate a cell. Capture its log — that is the
  truncation evidence.
- **A grid of cells**: models × context settings (`default`, `32768`, `65536`).
  Include a small control model with a known native context; exempt it from
  "skip if native context < setting" so it proves the truncation signal.
- **Per cell record**: decode and prefill tok/s, resident size and GPU share
  (`/api/ps`), tokens received for the long prompt, needle recall at short
  and long length, tool-call success over N short **and** N long prompts
  (a tool test at a truncated context is vacuous — gate it on tokens received),
  free-memory baseline **and** minimum during the cell, swap-outs delta.
- **Declared comfort rule** printed into the results file before the run,
  so the verdict cannot be fitted after the fact.
- **Output**: `results/<UTC-stamp>/results.json` plus the server log, with the
  harness's own sha256 recorded, so a rerun can show what code produced what.

## 4. Guards the run needs

- **Disk before `--pull`.** Pulling five candidates was ~52 GB. Refuse to pull
  when free space would drop below a reserve (e.g. 25 GB); print the
  `ollama rm` list for models the run pulled, at the end **and** on interrupt.
- **Memory abort.** A 24B model at 32k context on a memory-tight machine went to
  5% free and 8.5 of 10 GB swap before it was stopped by hand. Poll free memory
  during a cell and abort the cell (record why, keep finished cells) below a floor.
- **Don't gate on system-wide swap.** System-wide swap-outs include everything
  else on the machine; a comfort rule keyed on them failed every cell. Record
  them as context, and gate on minimum free memory during the cell instead.
- **Write a `STOP.txt`** with the probe values when a run is stopped, so the
  write-up can cite them rather than recall them.

## 5. Choosing the default

Rank only cells that passed step 1 at the context the agent will use. Then,
in order: tool-call success on long prompts (an agent that cannot call tools at
real prompt size is not an agent), minimum free memory against the declared
floor, decode speed. Say "provisionally" until the harness defects are fixed
and the run is complete, and say what was never measured — usually code
quality, which none of the above touches.

## Perimeter

- Measures delivery, speed, memory and tool-call *mechanics*. It does not
  measure whether the model writes correct code.
- `verify_context.py` sizes prompts with a rough tokens-per-sentence constant;
  sizing is approximate by design, judging is not.
- The "engine does not truncate" branch was observed, not explained; treat it
  as a property of that engine and version, and recheck after upgrades.
