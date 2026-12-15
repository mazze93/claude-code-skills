#!/usr/bin/env -S python3 -I
"""ableton-live MCP server: stdio JSON-RPC to the ClaudeLive bridge in Live.

Stdlib only; run with `python3 -I`. Tool definitions come from the bridge's own
COMMANDS schemas (remote_script/ClaudeLive/core.py), so the tool list and the
checks inside Live cannot drift apart.

The token and port are read on each call from the state directory
(~/Library/Application Support/ClaudeLive, or $CLAUDE_LIVE_STATE_DIR), so the
server survives Live restarting on a new port. The token never appears in a
tool result or a log line.
"""
import importlib.util
import json
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(os.path.dirname(HERE), "remote_script", "ClaudeLive", "core.py")
_spec = importlib.util.spec_from_file_location("claudelive_core", CORE)
core = importlib.util.module_from_spec(_spec)          # type: ignore[arg-type]
_spec.loader.exec_module(core)                         # type: ignore[union-attr]

PROTOCOL = "2025-06-18"
TIMEOUT = 5.0


def state_dir():
    return os.environ.get("CLAUDE_LIVE_STATE_DIR") or core.default_state_dir()


def call_bridge(cmd, args, rid):
    token = core.read_token(state_dir())
    if not token:
        raise RuntimeError("no usable token file; run the ableton-live install script")
    try:
        with open(os.path.join(state_dir(), "port"), encoding="ascii") as fh:
            port = int(fh.read().strip())
    except (OSError, ValueError):
        raise RuntimeError("ClaudeLive isn't listening. Is Live open, with ClaudeLive in a control-surface slot?")
    with socket.create_connection((core.HOST, port), timeout=TIMEOUT) as s:
        s.sendall(json.dumps({"id": rid, "token": token, "cmd": cmd, "args": args}).encode() + b"\n")
        buf = b""
        while b"\n" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                raise RuntimeError("ClaudeLive closed the connection")
            buf += chunk
            if len(buf) > 16 * core.MAX_LINE:
                raise RuntimeError("response too large")
    return json.loads(buf.split(b"\n", 1)[0])


def tools():
    return [{"name": name, "description": desc, "inputSchema": schema}
            for name, (_, desc, schema) in core.COMMANDS.items()]


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                                   # a notification: no reply
        return None
    if method == "initialize":
        result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "ableton-live", "version": core.VERSION}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tools()}
    elif method == "tools/call":
        params = msg.get("params", {})
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in core.COMMANDS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name!r}"}}
        try:
            resp = call_bridge(name, args, mid)
            ok, payload = resp.get("ok"), resp.get("result") if resp.get("ok") else resp.get("error")
        except (OSError, RuntimeError, ValueError) as exc:
            ok, payload = False, str(exc)
        result = {"content": [{"type": "text", "text": json.dumps(payload) if ok else str(payload)}],
                  "isError": not ok}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(msg) if isinstance(msg, dict) else {
                "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
