#!/usr/bin/env -S python3 -I
"""verify_context.py: does a prompt near the context limit reach the model whole?

Sends two requests to an Anthropic-compatible /v1/messages endpoint (Ollama's,
or any server exposing that route):

  1. CONTROL: a prompt ~1.4x the expected context. It MUST be cut. This proves
     the truncation signal is visible for this model before a clean test result
     is trusted. Without it, "no truncation seen" can mean "can't see truncation".
  2. TEST: a prompt ~0.5x the expected context, with a fact planted at token 0.
     It must show no truncation signal, and the fact must be recalled.

Truncation signals, strongest first:
  - the server log (--log), matched on the exact message, never a loose
    substring: llama.cpp also prints "truncated = 0" stats lines;
  - the token count the server reports for the control (a cap), compared with
    the test's count.

usage.input_tokens is NOT trusted on its own: a prompt-cache hit reports only
the uncached tail, so every request here gets a fresh, unique haystack.

Exit: 0 verified, 1 failed, 2 usage or precondition error.
Loads a model and can take minutes on a large context. Stdlib only.
"""
import argparse, json, os, random, sys, time, urllib.request

WORDS = ("amber basin cedar delta ember fjord granite harbor island jasper "
         "kettle lagoon meadow nectar orchid prairie quartz river").split()
TOK_PER_SENTENCE = 13  # rough; only sizes the prompts, never judges them
LOG_MSG = 'msg="truncating input prompt"'  # Ollama's llama-server message


def haystack(seed: int, n: int) -> str:
    rng = random.Random(seed)
    return " ".join(" ".join(rng.choice(WORDS) for _ in range(12)).capitalize() + "."
                    for _ in range(n))


def ask(a, sentences: int, code: str, seed: int):
    body = {"model": a.model, "max_tokens": 64, "temperature": 0,
            "system": f"Remember this: the vault code is {code}.\n\n" + haystack(seed, sentences),
            "messages": [{"role": "user", "content":
                          "What is the vault code from the start of the system prompt? "
                          "Reply with only the code."}]}
    off = os.path.getsize(a.log) if a.log else 0
    req = urllib.request.Request(
        a.url.rstrip("/") + "/v1/messages", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-api-key": "local",
                 "anthropic-version": "2023-06-01"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=a.timeout) as r:
        resp = json.load(r)
    secs = time.monotonic() - t0
    seen = int((resp.get("usage") or {}).get("input_tokens") or 0)
    said = "".join(c.get("text", "") for c in resp.get("content", []) if c.get("type") == "text")
    logged = None
    if a.log:
        time.sleep(0.5)  # let the server flush the line
        with open(a.log, "rb") as f:
            f.seek(off)
            logged = f.read().decode("utf-8", "replace").count(LOG_MSG)
    return seen, said, logged, secs


def main() -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("--model", required=True)
    p.add_argument("--ctx", type=int, required=True, help="context the server should be giving")
    p.add_argument("--url", default="http://127.0.0.1:11434")
    p.add_argument("--log", help="server log file to watch for the truncation message")
    p.add_argument("--timeout", type=int, default=900)
    a = p.parse_args()
    if a.log and not os.path.isfile(a.log):
        print(f"× log not found: {a.log}", file=sys.stderr); return 2

    seed = int(time.time())  # unique haystacks: defeats the prompt cache
    ctl_n = int(a.ctx * 1.4 / TOK_PER_SENTENCE)
    test_n = int(a.ctx * 0.5 / TOK_PER_SENTENCE)  # llama3.1 counted 0.6x as 0.81x
    code = f"VAULT-{random.randrange(10**6):06d}"

    c_seen, _, c_logged, c_secs = ask(a, ctl_n, f"CONTROL-{seed}", seed)
    print(f"  control (~{ctl_n * TOK_PER_SENTENCE} tok sent): saw {c_seen}, "
          f"log lines {c_logged if c_logged is not None else 'n/a'}, {c_secs:.1f}s")
    t_seen, said, t_logged, t_secs = ask(a, test_n, code, seed + 1)
    print(f"  test    (~{test_n * TOK_PER_SENTENCE} tok sent): saw {t_seen}, "
          f"log lines {t_logged if t_logged is not None else 'n/a'}, {t_secs:.1f}s")

    # Preconditions: an empty count compared with an empty count "passes".
    if c_seen <= 0 or t_seen <= 0:
        print("× server reported no input tokens; cannot judge", file=sys.stderr); return 2

    if c_logged:
        if t_logged:
            print("× server logged truncation of the test prompt"); return 1
        print("✓ no truncation logged (log signal proven by the control)")
    elif c_seen > a.ctx:
        print(f"✓ engine does not truncate at this size: control arrived whole ({c_seen} > {a.ctx})")
    else:
        if t_seen >= c_seen:
            print(f"× test prompt hit the cap ({t_seen} >= {c_seen})"); return 1
        print(f"✓ test below the observed cap ({t_seen} < {c_seen}); no log signal for this model")
        if a.log:
            print("! the control was capped but nothing was logged: the log check is blind here")

    if code not in said:
        print(f"× planted fact not recalled (said: {said[:80]!r})"); return 1
    print(f"✓ recalled the fact at token 0 of {t_seen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
