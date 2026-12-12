# House style proposal: scripted stages, not sessions

**Status: proposed, not adopted.** It should become the default only after harvest-moon pays
on a second subject. Until then, this records what the method was and what it caught.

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
   testing it. A rule with a surviving mutant is decoration.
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

## Not the size that matters

IF-Guide's finding was that a small proxy model, picking about 2% of tokens, did most of the
work. Its replication's own lesson was that, at small scale, the selection can be diffuse,
so the control has to be there. Here, that means: harvest a few high-influence ideas, prove
each one, and keep the control that would show if we were fooling ourselves.
