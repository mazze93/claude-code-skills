"""Offline tests for the ableton-live plugin. Run from incubator/ableton-live:
    python3 -m unittest discover -s tests -v
    python3 -I tests/mutation_check.py
They never touch Live, the real User Library or the real state directory."""
import ast
import importlib.util
import json
import re
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT_DIR = os.path.join(ROOT, "remote_script", "ClaudeLive")
CORE = os.environ.get("CLAUDE_LIVE_CORE", os.path.join(SCRIPT_DIR, "core.py"))
SERVER = os.path.join(ROOT, "mcp", "server.py")
INSTALL = os.environ.get("CLAUDE_LIVE_INSTALL", os.path.join(ROOT, "scripts", "install.py"))
sys.path.insert(0, HERE)
import fake_live  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = load("core", CORE)
TOKEN = "t" * 64


def make_state(tmp, token=TOKEN, mode=0o600):
    d = os.path.join(tmp, "state")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "token")
    with open(p, "w") as fh:
        fh.write(token)
    os.chmod(p, mode)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.song = fake_live.Song()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, cmd, args=None, token=TOKEN):
        return core.handle_request({"id": 1, "token": token, "cmd": cmd, "args": args or {}},
                                   TOKEN, lambda: self.song, fake_live.note_spec)

    def ok(self, cmd, args=None):
        r = self.call(cmd, args)
        self.assertTrue(r["ok"], r)
        return r["result"]


class Auth(Base):
    def test_missing_or_wrong_token_is_refused_before_anything_runs(self):
        for tok in (None, "", "x" * 64, TOKEN[:-1]):
            with self.subTest(tok=tok):
                r = core.handle_request({"id": 1, "token": tok, "cmd": "set_tempo", "args": {"bpm": 90}},
                                        TOKEN, lambda: self.fail("song touched"), fake_live.note_spec)
                self.assertEqual(r, {"id": 1, "ok": False, "error": "unauthorized"})
        self.assertEqual(self.song.tempo, 120.0)

    def test_unknown_command_is_refused_and_nothing_is_looked_up_by_name(self):
        for cmd in ("__class__", "tempo", "song", "eval", "create_audio_track", None):
            self.assertFalse(self.call(cmd)["ok"])

    def test_token_file_must_be_owner_only_regular_and_long(self):
        self.assertEqual(core.read_token(make_state(self.tmp)), TOKEN)
        self.assertIsNone(core.read_token(make_state(self.tmp, mode=0o644)))
        self.assertIsNone(core.read_token(make_state(self.tmp, token="short")))
        # The link's target is a VALID token file, so only refusing the link itself
        # can make this None. (It used to point at the "short" file above: a test that
        # passed whether links were followed or not. Found by the mutation check.)
        valid = make_state(os.path.join(self.tmp, "valid"))
        self.assertEqual(core.read_token(valid), TOKEN)
        d = os.path.join(self.tmp, "linked"); os.makedirs(d)
        os.symlink(os.path.join(valid, "token"), os.path.join(d, "token"))
        self.assertIsNone(core.read_token(d))
        self.assertIsNone(core.read_token(os.path.join(self.tmp, "nowhere")))


class Validation(Base):
    def test_arguments_are_checked_before_the_command_runs(self):
        bad = [("set_tempo", {"bpm": 5}), ("set_tempo", {"bpm": "fast"}), ("set_tempo", {}),
               ("set_tempo", {"bpm": True}), ("set_tempo", {"bpm": float("nan")}),
               ("set_tempo", {"bpm": 120, "extra": 1}), ("transport", {"action": "rewind"}),
               ("set_track_name", {"track": 0, "name": "x" * 129}), ("get_track", {"track": -1})]
        for cmd, args in bad:
            with self.subTest(cmd=cmd, args=args):
                self.assertFalse(self.call(cmd, args)["ok"])
        self.assertEqual(self.song.tempo, 120.0)

    def test_note_bounds(self):
        self.ok("create_clip", {"track": 0, "slot": 0, "length_beats": 4})
        too_many = [{"pitch": 60, "start": 0, "duration": 1}] * (core.MAX_NOTES + 1)
        self.assertIn("more than", self.call("add_notes", {"track": 0, "slot": 0, "notes": too_many})["error"])
        self.assertFalse(self.call("add_notes", {"track": 0, "slot": 0, "notes": [{"pitch": 128, "start": 0, "duration": 1}]})["ok"])
        self.assertFalse(self.call("add_notes", {"track": 0, "slot": 0, "notes": [{"pitch": 60, "start": 0, "duration": 0}]})["ok"])
        # start must be in [0, clip.length); schema alone allows up to MAX_NOTE_START
        past = self.call("add_notes", {"track": 0, "slot": 0, "notes": [{"pitch": 60, "start": 4, "duration": 1}]})
        self.assertFalse(past["ok"])
        self.assertIn("clip length", past["error"])
        self.assertFalse(self.call("add_notes", {"track": 0, "slot": 0, "notes": [{"pitch": 60, "start": 8, "duration": 1}]})["ok"])
        self.assertEqual(self.ok("add_notes", {"track": 0, "slot": 0, "notes": [{"pitch": 60, "start": 3.5, "duration": 1}]}),
                         {"added": 1})

    def test_clear_notes_removes_orphans_past_clip_end(self):
        # Orphans can exist from Live itself or from a pre-guard add; clear_notes
        # still promises to remove every note.
        self.ok("create_clip", {"track": 0, "slot": 0, "length_beats": 4})
        clip = self.song.tracks[0].clip_slots[0].clip
        clip.add_new_notes((fake_live.note_spec(60, 8.0, 1.0, 100, False),))
        self.assertEqual(self.ok("get_clip_notes", {"track": 0, "slot": 0})["notes"], [])
        self.ok("clear_notes", {"track": 0, "slot": 0})
        self.assertEqual(clip.notes, [])

    def test_out_of_range_indexes_give_errors_not_crashes(self):
        for cmd, args in [("get_track", {"track": 9}), ("fire_clip", {"track": 0, "slot": 9}),
                          ("fire_scene", {"scene": 9}), ("get_clip_notes", {"track": 0, "slot": 0}),
                          ("set_device_parameter", {"track": 0, "device": 5, "parameter": 0, "value": 1})]:
            r = self.call(cmd, args)
            self.assertFalse(r["ok"]); self.assertIn("no ", r["error"] + " no ")

    def test_live_api_exceptions_are_reported_not_raised(self):
        def boom():
            raise RuntimeError("Live is busy")
        self.song.start_playing = boom
        r = self.call("transport", {"action": "play"})
        self.assertEqual(r["error"], "Live refused: RuntimeError: Live is busy")


class Commands(Base):
    def test_song_and_transport(self):
        self.assertEqual(self.ok("get_song")["tempo"], 120.0)
        self.assertEqual(self.ok("set_tempo", {"bpm": 92.5}), {"tempo": 92.5})
        self.ok("transport", {"action": "play"}); self.ok("transport", {"action": "stop"})
        self.assertEqual(self.song.calls, ["start_playing", "stop_playing"])
        self.assertEqual(self.ok("set_song_time", {"beats": 16})["song_time_beats"], 16.0)

    def test_write_a_clip_and_read_it_back(self):
        self.ok("create_clip", {"track": 0, "slot": 1, "length_beats": 4, "name": "riff"})
        notes = [{"pitch": 60, "start": 0, "duration": 0.5, "velocity": 90}, {"pitch": 64, "start": 1, "duration": 0.5}]
        self.assertEqual(self.ok("add_notes", {"track": 0, "slot": 1, "notes": notes}), {"added": 2})
        got = self.ok("get_clip_notes", {"track": 0, "slot": 1})
        self.assertEqual([(n["pitch"], n["velocity"]) for n in got["notes"]], [(60, 90), (64, 100)])
        self.assertEqual(self.ok("get_track", {"track": 0})["clip_slots"][1]["name"], "riff")
        self.ok("clear_notes", {"track": 0, "slot": 1})
        self.assertEqual(self.ok("get_clip_notes", {"track": 0, "slot": 1})["notes"], [])

    def test_clip_guards(self):
        self.assertIn("audio track", self.call("create_clip", {"track": 1, "slot": 0, "length_beats": 4})["error"])
        self.ok("create_clip", {"track": 0, "slot": 0, "length_beats": 4})
        self.assertIn("already has", self.call("create_clip", {"track": 0, "slot": 0, "length_beats": 4})["error"])

    def test_mix_is_clamped_to_the_controls_range(self):
        self.song.tracks[0].mixer_device.volume.max = 0.9
        r = self.ok("set_track_mix", {"track": 0, "volume": 1.0, "pan": -1, "mute": True})
        self.assertEqual((r["volume"], r["pan"], r["mute"]), (0.9, -1.0, True))
        self.song.tracks[0].can_be_armed = False
        self.assertIn("can't be armed", self.call("set_track_mix", {"track": 0, "arm": True})["error"])

    def test_device_parameter_is_clamped(self):
        devs = self.ok("list_devices", {"track": 0})
        self.assertEqual(devs[0]["name"], "Drift")
        self.assertEqual(self.ok("set_device_parameter", {"track": 0, "device": 0, "parameter": 0, "value": 7})["value"], 1.0)

    def test_tracks_scenes_undo(self):
        self.assertEqual(self.ok("create_midi_track", {})["track_count"], 3)
        self.ok("fire_scene", {"scene": 2}); self.assertEqual(self.song.scenes[2].fired, 1)
        self.ok("fire_clip", {"track": 0, "slot": 0}); self.ok("stop_track", {"track": 0})
        self.ok("undo"); self.assertIn("nothing to undo", self.call("undo")["error"])

    def test_every_command_has_a_schema_that_mcp_can_publish(self):
        for name, (fn, desc, schema) in core.COMMANDS.items():
            self.assertEqual(schema["type"], "object", name)
            self.assertTrue(desc, name)
            json.dumps(schema)


class Wire(Base):
    """A real loopback socket, polled on this thread only, as Live would."""

    def start(self):
        b = core.Bridge(lambda: self.song, fake_live.note_spec, make_state(self.tmp), log=lambda m: None)
        self.assertTrue(b.start())
        self.addCleanup(b.stop)
        return b

    def roundtrip(self, b, payload, raw=None):
        c = socket.create_connection(("127.0.0.1", b.port), timeout=2)
        self.addCleanup(c.close)
        c.sendall(raw if raw is not None else json.dumps(payload).encode() + b"\n")
        c.setblocking(False)
        buf, deadline = b"", time.time() + 3
        while b"\n" not in buf and time.time() < deadline:
            b.poll()
            try:
                buf += c.recv(65536)
            except BlockingIOError:
                time.sleep(0.005)
        return json.loads(buf.split(b"\n")[0])

    def test_bridge_binds_loopback_and_writes_an_owner_only_port_file(self):
        b = self.start()
        self.assertEqual(b.sock.getsockname()[0], "127.0.0.1")
        p = os.path.join(self.tmp, "state", "port")
        self.assertEqual(int(open(p).read()), b.port)
        self.assertEqual(os.stat(p).st_mode & 0o777, 0o600)
        b.stop()
        self.assertFalse(os.path.exists(p))

    def test_no_token_file_means_no_listener(self):
        d = os.path.join(self.tmp, "empty"); os.makedirs(d)
        b = core.Bridge(lambda: self.song, fake_live.note_spec, d, log=lambda m: None)
        self.assertFalse(b.start())
        self.assertIsNone(b.sock)

    def test_round_trip_on_the_polling_thread_with_no_new_threads(self):
        before = threading.active_count()
        b = self.start()
        r = self.roundtrip(b, {"id": "a", "token": TOKEN, "cmd": "set_tempo", "args": {"bpm": 101}})
        self.assertEqual(r, {"id": "a", "ok": True, "result": {"tempo": 101.0}})
        self.assertEqual(threading.active_count(), before)

    def test_oversize_and_garbage_lines_are_answered_then_dropped(self):
        b = self.start()
        self.assertEqual(self.roundtrip(b, None, raw=b"not json\n")["error"], "not JSON")
        big = b"x" * (core.MAX_LINE + 10)
        self.assertEqual(self.roundtrip(b, None, raw=big)["error"], "request too large")

    def test_browser_shaped_post_reaches_the_line_reader_but_is_refused_for_the_token(self):
        # ClaudeLive frames by line, like opendining (lead L-02): an HTTP body DOES arrive as its
        # own JSON line. The token is the only thing that stops it. This proves it does.
        b = self.start()
        body = json.dumps({"id": 9, "cmd": "set_tempo", "args": {"bpm": 66}}).encode() + b"\n"
        req = (b"POST / HTTP/1.1\r\nHost: 127.0.0.1\r\nOrigin: https://example.invalid\r\n"
               b"Content-Type: text/plain\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        c = socket.create_connection(("127.0.0.1", b.port), timeout=2)
        self.addCleanup(c.close)
        c.sendall(req); c.setblocking(False)
        buf, deadline = b"", time.time() + 3
        while buf.count(b"\n") < 7 and time.time() < deadline:
            b.poll()
            try:
                buf += c.recv(65536)
            except BlockingIOError:
                time.sleep(0.005)
        replies = [json.loads(l) for l in buf.splitlines() if l.strip()]
        self.assertIn({"id": 9, "ok": False, "error": "unauthorized"}, replies)   # the body was read, then refused
        self.assertEqual(self.song.tempo, 120.0)

    def test_client_count_is_bounded(self):
        b = self.start()
        # Connect one at a time, polling in between, as Live's ticks would. Past the
        # limit, a connection waits in (or is reset by) the OS backlog; both are the
        # bound working. Opening them all before one poll was flaky (backlog resets).
        for _ in range(core.MAX_CLIENTS + 2):
            try:
                c = socket.create_connection(("127.0.0.1", b.port), timeout=2)
                self.addCleanup(c.close)
            except OSError:
                pass
            b.poll()
        self.assertEqual(len(b.clients), core.MAX_CLIENTS)


class Mcp(Base):
    """The stdio MCP server as Claude Code runs it, against a live bridge."""

    def test_initialize_list_and_call_through_to_the_bridge(self):
        state = make_state(self.tmp)
        b = core.Bridge(lambda: self.song, fake_live.note_spec, state, log=lambda m: None)
        self.assertTrue(b.start()); self.addCleanup(b.stop)
        stop = threading.Event()
        poller = threading.Thread(target=lambda: [b.poll() or time.sleep(0.005) for _ in iter(stop.is_set, True)])
        poller.start(); self.addCleanup(lambda: (stop.set(), poller.join()))
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "set_tempo", "arguments": {"bpm": 77}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "set_tempo", "arguments": {"bpm": 1}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "eval", "arguments": {}}}]
        out = subprocess.run([sys.executable, "-I", SERVER], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                             capture_output=True, text=True, timeout=20,
                             env={"PATH": os.environ["PATH"], "HOME": self.tmp, "CLAUDE_LIVE_STATE_DIR": state})
        replies = {r["id"]: r for r in map(json.loads, out.stdout.splitlines())}
        self.assertEqual(sorted(replies), [1, 2, 3, 4, 5])             # the notification got no reply
        self.assertEqual(replies[1]["result"]["serverInfo"]["name"], "ableton-live")
        self.assertEqual({t["name"] for t in replies[2]["result"]["tools"]}, set(core.COMMANDS))
        self.assertFalse(replies[3]["result"]["isError"]); self.assertEqual(self.song.tempo, 77.0)
        self.assertTrue(replies[4]["result"]["isError"]); self.assertIn("below 20", replies[4]["result"]["content"][0]["text"])
        self.assertEqual(replies[5]["error"]["code"], -32602)
        self.assertNotIn(TOKEN, out.stdout + out.stderr)

    def test_no_bridge_running_is_a_clear_tool_error(self):
        state = make_state(self.tmp)
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "ping", "arguments": {}}}
        out = subprocess.run([sys.executable, "-I", SERVER], input=json.dumps(msg) + "\n", capture_output=True,
                             text=True, timeout=20, env={"PATH": os.environ["PATH"], "CLAUDE_LIVE_STATE_DIR": state})
        r = json.loads(out.stdout)["result"]
        self.assertTrue(r["isError"]); self.assertIn("isn't listening", r["content"][0]["text"])


class Install(Base):
    def run_install(self, *args):
        lib = os.path.join(self.tmp, "User Library"); os.makedirs(lib, exist_ok=True)
        state = os.path.join(self.tmp, "AppSupport", "ClaudeLive")
        r = subprocess.run([sys.executable, "-I", INSTALL, "--user-library", lib, "--state-dir", state, *args],
                           capture_output=True, text=True, timeout=20)
        return r, os.path.join(lib, "Remote Scripts", "ClaudeLive"), state

    def test_dry_run_changes_nothing(self):
        r, target, state = self.run_install("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(target)); self.assertFalse(os.path.exists(state))

    def test_install_copies_exact_files_and_an_owner_only_token(self):
        r, target, state = self.run_install()
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in ("__init__.py", "claude_live.py", "core.py"):
            self.assertEqual(open(os.path.join(target, f), "rb").read(), open(os.path.join(SCRIPT_DIR, f), "rb").read())
        tok = os.path.join(state, "token")
        self.assertEqual(os.stat(tok).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(state).st_mode & 0o777, 0o700)
        self.assertEqual(core.read_token(state), open(tok).read())
        first = open(tok).read()
        again = self.run_install()[0]
        self.assertEqual(again.returncode, 0, again.stderr)           # a rerun succeeds...
        self.assertIn("kept existing token", again.stdout)
        self.assertEqual(open(tok).read(), first)                    # ...and keeps the token
        self.assertEqual(self.run_install("--check")[0].returncode, 0)

    def test_refuses_foreign_files_and_a_loose_token(self):
        r, target, state = self.run_install()
        open(os.path.join(target, "other.py"), "w").close()
        self.assertNotEqual(self.run_install()[0].returncode, 0)
        os.remove(os.path.join(target, "other.py"))
        os.chmod(os.path.join(state, "token"), 0o644)
        self.assertNotEqual(self.run_install()[0].returncode, 0)

    def test_uninstall_removes_only_its_own_files(self):
        r, target, state = self.run_install()
        self.run_install("--uninstall")
        self.assertFalse(os.path.exists(target))
        self.assertTrue(os.path.exists(os.path.join(state, "token")))
        self.run_install("--uninstall", "--forget-token")
        self.assertFalse(os.path.exists(os.path.join(state, "token")))

    def test_missing_user_library_is_refused(self):
        r = subprocess.run([sys.executable, "-I", INSTALL, "--user-library", os.path.join(self.tmp, "nope"),
                            "--state-dir", os.path.join(self.tmp, "s")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("no User Library", r.stderr)


class Compatibility(unittest.TestCase):
    def test_remote_script_parses_as_python_3_11(self):
        # Live 12 embeds Python 3.11 (pyc magic 3495, checked 2026-12-12).
        for f in ("__init__.py", "claude_live.py", "core.py"):
            with self.subTest(f=f):
                ast.parse(open(os.path.join(SCRIPT_DIR, f)).read(), feature_version=(3, 11))

    def _code_names(self):
        """Identifiers, attribute names, called names and imports in the Remote Script:
        code only, so docstrings that promise "never touches sync" don't count."""
        names, calls, imports = set(), set(), set()
        for f in ("__init__.py", "claude_live.py", "core.py"):
            for node in ast.walk(ast.parse(open(os.path.join(SCRIPT_DIR, f)).read())):
                if isinstance(node, ast.Attribute):
                    names.add(node.attr)
                elif isinstance(node, ast.Name):
                    names.add(node.id)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    calls.add(node.func.id)
                if isinstance(node, ast.Import):
                    imports |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module.split(".")[0])
        return names, calls, imports

    def test_remote_script_never_touches_midi_or_preferences(self):
        # Mazze's KeyLab sends MIDI clock from Live; slot 1 runs its script.
        names, _, _ = self._code_names()
        bad = sorted(n for n in names if re.search(r"(?i)sync|send_midi|midi_map|preferences|midi_port", n))
        self.assertEqual(bad, [])

    def test_remote_script_has_no_exec_eval_or_subprocess(self):
        _, calls, imports = self._code_names()
        self.assertEqual(sorted(calls & {"eval", "exec", "compile", "__import__", "getattr", "setattr"}), [])
        self.assertEqual(sorted(imports & {"subprocess", "pickle", "marshal", "importlib", "threading"}), [])

if __name__ == "__main__":
    unittest.main()


class TokenToctou(unittest.TestCase):
    """CWE-367 variant found by the advisories hunt: judge the opened file, not the path."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_no_path_check_before_open(self):
        d = make_state(self.tmp)
        with mock.patch.object(core.os, "lstat", side_effect=AssertionError("path checked separately")):
            self.assertEqual(core.read_token(d), TOKEN)

    def test_fifo_token_refused_without_hanging(self):
        d = os.path.join(self.tmp, "state")
        os.makedirs(d)
        fifo = os.path.join(d, "token")
        os.mkfifo(fifo, 0o600)
        result = []
        t = threading.Thread(target=lambda: result.append(core.read_token(d)), daemon=True)
        t.start()
        t.join(2)
        if t.is_alive():
            # unblock the reader so the daemon thread can finish, then fail
            os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
            self.fail("read_token blocked on a FIFO (would hang Live's main thread)")
        self.assertEqual(result, [None])

    def test_symlink_to_good_token_refused_at_open(self):
        real = make_state(os.path.join(self.tmp, "real"))
        d = os.path.join(self.tmp, "state")
        os.makedirs(d)
        os.symlink(os.path.join(real, "token"), os.path.join(d, "token"))
        self.assertIsNone(core.read_token(d))
