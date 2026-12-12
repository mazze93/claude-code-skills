#!/usr/bin/env -S python3 -I
"""Probe for lead L-cross-protocol (opendining/ableton-mcp-server @1eb62878).

Question: if a server reads NDJSON line by line and keeps going after a line
that isn't JSON, does a browser-shaped HTTP POST deliver its body to it as a
separate, valid JSON line?

What runs: OUR stand-in only. It re-authors the loop read statically in the
specimen (`_Handler.handle` + `_dispatch`, ableton/__init__.py:46-127): readline,
try json.loads, answer errors and keep reading, and "dispatch" any object that
has a non-empty "code". It records what WOULD have been dispatched. It never
evaluates anything. No specimen code is imported or executed. It listens on
127.0.0.1 with an OS-chosen port and only for the length of the probe.

What this does NOT show: whether a real browser sends the request at all.
Chrome's Private Network Access and port blocking decide that. That is a
separate probe, still unrun.

    python3 -I cross_protocol_lines.py --evidence <file.json>
Exit 0 when the controls behave as expected (the result itself is in the evidence).
"""
import argparse
import json
import socket
import socketserver
import threading

SEEN = []


class StandIn(socketserver.StreamRequestHandler):
    def handle(self):
        while True:
            line = self.rfile.readline()
            if not line:
                break
            entry = {"line": line[:200].decode("latin-1"), "parsed": False, "would_dispatch": False}
            try:
                msg = json.loads(line)
                entry["parsed"] = True
                code = msg.get("code", "") if isinstance(msg, dict) else ""
                entry["would_dispatch"] = bool(code and code.strip())
                reply = {"status": "would-dispatch" if entry["would_dispatch"] else "error"}
            except (ValueError, UnicodeDecodeError):
                reply = {"status": "error", "error": "Malformed JSON"}
            SEEN.append(entry)
            try:
                self.wfile.write(json.dumps(reply).encode() + b"\n")
            except OSError:
                break


def http_post(port, body, close_write):
    """Byte-for-byte the shape of fetch(url, {method: "POST", mode: "no-cors",
    headers: {"Content-Type": "text/plain"}, body}): a CORS 'simple' request."""
    req = (f"POST / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUser-Agent: probe\r\nAccept: */*\r\n"
           f"Origin: https://example.invalid\r\nContent-Type: text/plain;charset=UTF-8\r\n"
           f"Content-Length: {len(body)}\r\n\r\n").encode() + body
    with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
        s.sendall(req)
        if close_write:
            s.shutdown(socket.SHUT_WR)
        try:
            while s.recv(4096):
                pass
        except socket.timeout:
            pass


def run_case(name, port, send):
    before = len(SEEN)
    send()
    lines = SEEN[before:]
    return {"case": name, "lines_seen": len(lines),
            "dispatched": [e["line"] for e in lines if e["would_dispatch"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    a = ap.parse_args()
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), StandIn)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def raw(data):
        def go():
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.sendall(data); s.shutdown(socket.SHUT_WR)
                try:
                    while s.recv(4096):
                        pass
                except socket.timeout:
                    pass
        return go

    results = [
        run_case("positive control: plain NDJSON line", port, raw(b'{"code": "probe"}\n')),
        run_case("negative control: HTTP POST, non-JSON body", port,
                 lambda: http_post(port, b"hello\n", close_write=True)),
        run_case("HTTP POST, JSON body with trailing newline", port,
                 lambda: http_post(port, b'{"code": "probe"}\n', close_write=True)),
        run_case("HTTP POST, JSON body without newline, client closes", port,
                 lambda: http_post(port, b'{"code": "probe"}', close_write=True)),
    ]
    srv.shutdown(); srv.server_close()
    pos, neg = results[0], results[1]
    controls_ok = bool(pos["dispatched"]) and not neg["dispatched"]
    evidence = {"probe": "cross_protocol_lines", "lead": "opendining/ableton-mcp-server@1eb62878 handler loop",
                "runs_specimen_code": False, "controls_ok": controls_ok, "results": results,
                "not_shown": "whether a real browser sends the request (Private Network Access, port blocking)"}
    with open(a.evidence, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2, sort_keys=True)
        fh.write("\n")
    for r in results:
        print(f"{r['case']:52} lines={r['lines_seen']} dispatched={len(r['dispatched'])}")
    print(f"controls: {'ok' if controls_ok else 'FAILED, so the result means nothing'}")
    return 0 if controls_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
