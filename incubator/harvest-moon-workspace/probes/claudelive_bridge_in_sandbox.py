"""Dogfood probe: run ClaudeLive's real Bridge (our own code, /specimen) inside
the harvest-moon sandbox, and send it what a hostile web page could send.

    sandbox.py run incubator/ableton-live --probe <this file> --evidence <new dir>

Cases, all over the container's own loopback (it has no other network):
  browser-post   an HTTP POST whose JSON body is its own line, no token -> refused
  wrong-token    a well-formed request with a wrong token               -> refused
  ping           a well-formed request with the right token (control)   -> ok

Writes /evidence/result.json. Exit 0 only if every case behaved and the control
was answered: a control that fails means the probe proves nothing.
"""
import importlib.util
import json
import os
import socket
import sys
import time

SPEC = "/specimen"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, path
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = load("core", f"{SPEC}/remote_script/ClaudeLive/core.py")
fake = load("fake_live", f"{SPEC}/tests/fake_live.py")

TOKEN = "t" * 64
state = "/tmp/state"
os.makedirs(state, mode=0o700)
with open(f"{state}/token", "w") as fh:
    fh.write(TOKEN)
os.chmod(f"{state}/token", 0o600)

song = fake.Song()
bridge = core.Bridge(lambda: song, fake.note_spec, state, log=lambda m: None)
bridge.start()


def exchange(payload, want_lines, timeout=3.0):
    """Every reply line, not just the first: the dangerous line in a
    cross-protocol request is the body, which comes last (found dogfooding
    run 1, which judged only the HTTP request line)."""
    c = socket.create_connection(("127.0.0.1", bridge.port), timeout=timeout)
    c.setblocking(False)
    c.sendall(payload)
    buf, end = b"", time.monotonic() + timeout
    while time.monotonic() < end and buf.count(b"\n") < want_lines:
        bridge.poll()
        try:
            chunk = c.recv(65536)
            if not chunk:
                break
            buf += chunk
        except BlockingIOError:
            time.sleep(0.005)
    c.close()
    out = []
    for line in buf.split(b"\n"):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"raw": line.decode("utf-8", "replace")[:200]})
    return out


def req(token, cmd="ping"):
    return (json.dumps({"id": 1, "token": token, "cmd": cmd, "args": {}}) + "\n").encode()


body = req("not-the-token")
browser = (b"POST / HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: text/plain\r\n"
           b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)

# One reply per line the server reads, the blank "\r\n" too: request line, 3
# headers, blank, body = 6. Counting only non-empty lines stopped one short of
# the body's reply (Bugbot PR #51); r2 got it by timing luck.
lines_sent = browser.count(b"\n")
results = {
    "browser-post": exchange(browser, lines_sent),
    "wrong-token": exchange(req("x" * 64), 1),
    "ping": exchange(req(TOKEN), 1),
}
bp = results["browser-post"]
verdict = {
    "browser-post: no line accepted": bool(bp) and not any(r.get("ok") is True for r in bp),
    "browser-post: one reply per line": len(bp) == lines_sent,
    "browser-post: body (last line) refused for the token": bool(bp) and bp[-1].get("error") == "unauthorized",
    "wrong-token refused": [r.get("error") for r in results["wrong-token"]] == ["unauthorized"],
    "control ping answered": [r.get("ok") for r in results["ping"]] == [True],
}
out = {"probe": "claudelive_bridge_in_sandbox", "core_version": core.VERSION,
       "results": results, "verdict": verdict, "ok": all(verdict.values())}
with open("/evidence/result.json", "w") as fh:
    json.dump(out, fh, indent=2, sort_keys=True)
print(json.dumps(verdict, sort_keys=True))
sys.exit(0 if out["ok"] else 1)
