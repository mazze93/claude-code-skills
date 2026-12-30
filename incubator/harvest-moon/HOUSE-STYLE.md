# House style: scripted stages, not sessions

**Status: adopted by Mazze, 2026-12-12**, after harvest-moon paid on a second subject (the
Ableton Live plugin). Applies to tooling, ops, audits, harvests and security work. It does not
apply to creative or voice work, where the CREATIVE posture rules.

## The problem it replaces

The usual way of working is one ad-hoc shell call after another until the thing works. Every
step costs tokens. Nothing survives the session. Each new session re-derives the same steps.
A failure is something you recover from, not something the tool learns from.

## The method

1. **Stages, each a command.** One script, one subcommand per stage, one `STAGE <name>: …`
   line out. Each stage writes files; the next stage reads them. A dropped session loses
   at most one stage.
2. **The script knows itself.** A `limits` command says what it is strong at and what it is
   blind to, in plain words. A `self-test` command checks its own rules on canned input.
   Mazze can run either for zero tokens.
3. **Untrusted input stays data.** Fetched or third-party material is held inert: no exec
   bits, no links, no hooks, nothing sourced or imported. Run the interpreter with `-I`.
4. **Deterministic output.** Same input, same bytes. Two versions of anything can then
   be compared by `diff`, which costs nothing.
5. **Every rule earns its place twice.** A test shows it fires on what it should and not on
   what it shouldn't. A mutant (the rule disabled on its own) shows the test is really
   testing it. A rule with a surviving mutant is decoration. The unmutated copy runs first
   as a control: if it is red, every "killed" mutant is meaningless (this caught a flaky
   test and two tests that guarded nothing).
6. **Live runs feed the rules.** A false positive found on real input becomes a test case,
   a narrowed rule and a mutant, in that order, with a comment naming the run that found it.
   The first harvest and sweep found eight such classes this way.
7. **Claims are counted, not asserted** (from the IF-Guide replication). Robust = 2+
   independent sources, fragile = 1, gone = 0. An unrun check counts for nothing. Withdrawn
   claims stay in the ledger with the reason.
8. **Every selection has a control.** If a step ranks or picks, a seeded random pick sits
   beside it, judged blind. If the control does as well, the selection isn't doing the work.
9. **Handoff specs for cheaper models.** Mechanical judgement steps get a written spec small
   enough for Haiku or a local model. The strong model or Mazze keeps the decisions.
10. **Honest verdicts.** INCONCLUSIVE is a result. So is "left for a blind judge because I
    had seen the key".
11. **One ask, one intent.** Each ask gets its INTENTS row before contact. A new ask that
    arrives mid-session gets its own row. Finishing the ask, including the
    fixes its findings call for, is in scope unless the ask was report-only; unrelated new
    work is offered in one line.
    Of the first 14 closed rows, 10 diverged, mostly by growth absorbed into one row; a
    divergence is still recorded honestly, never relabelled after the fact.
12. **Close the loop every session.** Start with `ws streams`. Take the top Claude-owned
    step, and let the probes say whether it moved. A stream unchanged for 3 runs is
    re-planned or abandoned, not carried. A diverged row gets a stream or is settled.
13. **Rejections and advisories are leads.** What a harvest rejects, and every Dependabot or
    GHSA advisory on our dependencies, is a confirmed bug primitive. Triage whether it is
    reachable, then hunt its variants in our own code. First catch: GHSA-r3h5 (Astro,
    case-variant path) found the same class in the sandbox's home guard (2d27c31).
14. **Reap what you sow: dogfood the working copy.** Tests prove a tool against fixtures;
    using it proves it against us. Point each tool at our own live state before calling it
    done: the real `ws` you'd type, the sandbox's `run` on our own code, harvest-moon on
    our own plugin. The first dogfood pass found five things no test had: a probe that read
    only the first reply line, a false positive on "no npx/uvx", a stopped daemon reported
    as a missing image, OrbStack not staying up, and a merged command absent from the
    checkout Mazze actually runs.
15. **Private first.** Security research on anyone else's code (harvests, leads, probes,
    advisories) is written to a private repo first, enforced by the tools, not by memory.
    It reaches a public repo only after Mazze signs off and disclosure is settled. Learned
    the hard way: on 2026-12-12 our notes on a third party's unauthenticated exec endpoint
    were merged into this public repo before its maintainer had been told.
16. **The harness proves itself first.** A red or green check is evidence about the product
    only after the harness has vouched for the run. Until then the verdict is INCONCLUSIVE.
    - **Stamp it.** The build carries a run ID and a hash of its sources, and prints both.
      A log whose stamp doesn't match this run is not read.
    - **Isolate it.** Each run gets a fresh directory. No shared output file, no state from an
      earlier run, no environment variable assumed to have arrived: echo the setting back.
    - **Control it.** The unmodified subject passes through the same path first, and a planted
      bug must turn the matching check red.
    - **Name what can interfere.** Focus, another process, a person at the keyboard, missing
      events, a timeout. Check each one during the run. If it happened, say INCONCLUSIVE.
    - **Don't fix the product on an unvouched red.** A failure that arrives with a harness
      change, or in several checks that share nothing, points at the harness first.
    Learned in one Quire session, recorded 2026-12-30. A trial app that wasn't frontmost sent undo
    to nobody and reported 7 product failures. Keystrokes sent without real events merged their
    undo groups, and a replacement undo system was written, then deleted, to fix that. Three
    variants ran with a setting that never reached the app, so all three were the same run.
    `noclobber` kept an old log, which was read as the new result.

## Not the size that matters

IF-Guide's finding was that a small proxy model, picking about 2% of tokens, did most of the
work. Its replication's own lesson was that, at small scale, the selection can be diffuse,
so the control has to be there. Here, that means: harvest a few high-influence ideas, prove
each one, and keep the control that would show if we were fooling ourselves.
