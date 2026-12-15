"""ClaudeLive bridge core: a loopback, token-gated, allowlisted command server.

This module never imports Live, so it runs (and is tested) outside Ableton.
`claude_live.py` supplies the song and the MIDI-note constructor at runtime.
Python 3.11-compatible: Live 12 embeds 3.11.

Design (harvest ledger kept private: claude-plugins-private research/ableton-live-workspace/):
  - No threads. `poll()` is called on Live's main thread (from update_display),
    so every Live API call happens on the only thread allowed to make it.
  - Loopback only. The address is hard-coded; there is no override.
  - A token on every request, read from an owner-only file. No token file, no
    listener: the bridge fails closed.
  - Commands come from COMMANDS, each with a JSON schema that is checked before
    the command runs. Nothing is evaluated, imported or looked up by name on a
    Live object.
  - Everything is bounded: line size, clients, commands per poll, notes per call.
  - Nothing here reads or writes MIDI port, sync or control-surface settings.
"""
import hmac
import json
import os
import socket
import stat

VERSION = "0.1.0"
HOST = "127.0.0.1"
MAX_LINE = 256 * 1024
MAX_CLIENTS = 4
MAX_COMMANDS_PER_POLL = 8
MAX_NOTES = 2048
MAX_NAME = 128
MIN_TOKEN_LEN = 32
MAX_NOTE_START = 16384  # schema ceiling; add_notes also requires start < clip.length
MAX_NOTE_DURATION = 1024


def default_state_dir():
    return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "ClaudeLive")


def read_token(state_dir):
    """The token, or None. Refuses a symlink, a non-regular file, a file anyone
    but the owner can read or write, and a token shorter than MIN_TOKEN_LEN."""
    path = os.path.join(state_dir, "token")
    # Open once and judge the open file (fstat), not the path: an lstat-then-open
    # pair can be raced by swapping the file in between (CWE-367, found by the
    # harvest-moon advisories hunt, 2026-12-12). O_NOFOLLOW refuses a symlink at
    # open; O_NONBLOCK keeps a FIFO from hanging Live's main thread.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK   # both exist on macOS, Live's only host
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as fh:
        st = os.fstat(fh.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
            return None
        token = fh.read(4096).decode("ascii", "replace").strip()
    return token if len(token) >= MIN_TOKEN_LEN else None


class CommandError(Exception):
    pass


# -- argument schemas ------------------------------------------------------------
# A small JSON Schema subset, enough for MCP tool definitions and for checking.

def _check(value, schema, where):
    t = schema.get("type")
    if t == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise CommandError(f"{where}: expected an integer")
    elif t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            raise CommandError(f"{where}: expected a number")
    elif t == "boolean":
        if not isinstance(value, bool):
            raise CommandError(f"{where}: expected true or false")
    elif t == "string":
        if not isinstance(value, str):
            raise CommandError(f"{where}: expected a string")
        if len(value) > schema.get("maxLength", MAX_NAME):
            raise CommandError(f"{where}: longer than {schema.get('maxLength', MAX_NAME)} characters")
    elif t == "array":
        if not isinstance(value, list):
            raise CommandError(f"{where}: expected a list")
        if len(value) > schema.get("maxItems", 0):
            raise CommandError(f"{where}: more than {schema.get('maxItems', 0)} items")
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{where}[{i}]")
        return
    elif t == "object":
        _check_object(value, schema, where)
        return
    if "enum" in schema and value not in schema["enum"]:
        raise CommandError(f"{where}: must be one of {schema['enum']}")
    if "minimum" in schema and value < schema["minimum"]:
        raise CommandError(f"{where}: below {schema['minimum']}")
    if "maximum" in schema and value > schema["maximum"]:
        raise CommandError(f"{where}: above {schema['maximum']}")
    if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
        raise CommandError(f"{where}: must be above {schema['exclusiveMinimum']}")


def _check_object(value, schema, where):
    if not isinstance(value, dict):
        raise CommandError(f"{where}: expected an object")
    props = schema.get("properties", {})
    for key in value:
        if key not in props:
            raise CommandError(f"{where}: unknown argument {key!r}")
    for key in schema.get("required", []):
        if key not in value:
            raise CommandError(f"{where}: missing {key!r}")
    for key, sub in props.items():
        if key in value:
            _check(value[key], sub, f"{where}.{key}")


def _obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


TRACK = {"type": "integer", "minimum": 0, "maximum": 999, "description": "Track index, from 0"}
SLOT = {"type": "integer", "minimum": 0, "maximum": 999, "description": "Clip slot (scene) index, from 0"}
NAME = {"type": "string", "maxLength": MAX_NAME}
NOTE = _obj({
    "pitch": {"type": "integer", "minimum": 0, "maximum": 127},
    "start": {"type": "number", "minimum": 0, "maximum": MAX_NOTE_START,
              "description": "Beats from clip start; must be strictly inside the clip ([0, length))"},
    "duration": {"type": "number", "exclusiveMinimum": 0, "maximum": MAX_NOTE_DURATION, "description": "Beats"},
    "velocity": {"type": "integer", "minimum": 1, "maximum": 127},
    "mute": {"type": "boolean"},
}, required=("pitch", "start", "duration"))


# -- Live object access (every lookup range-checked) -------------------------------

def _track(song, i):
    tracks = list(song.tracks)
    if i >= len(tracks):
        raise CommandError(f"no track {i}; there are {len(tracks)}")
    return tracks[i]


def _slot(song, t, s):
    slots = list(_track(song, t).clip_slots)
    if s >= len(slots):
        raise CommandError(f"no clip slot {s} on track {t}; there are {len(slots)}")
    return slots[s]


def _clip(song, t, s):
    slot = _slot(song, t, s)
    if not slot.has_clip:
        raise CommandError(f"clip slot {s} on track {t} is empty")
    return slot.clip


def _midi_clip(song, t, s):
    clip = _clip(song, t, s)
    if not clip.is_midi_clip:
        raise CommandError(f"the clip at track {t}, slot {s} is an audio clip")
    return clip


def _clamp_param(param, value):
    return max(param.min, min(param.max, value))


def _track_summary(i, tr):
    mixer = tr.mixer_device
    return {
        "index": i, "name": tr.name, "is_midi": bool(tr.has_midi_input),
        "mute": bool(tr.mute), "solo": bool(tr.solo),
        "arm": bool(tr.arm) if tr.can_be_armed else None,
        "volume": round(float(mixer.volume.value), 4), "pan": round(float(mixer.panning.value), 4),
    }


# -- commands -------------------------------------------------------------------------

def c_ping(song, a, ctx):
    return {"pong": True, "version": VERSION}


def c_get_song(song, a, ctx):
    return {
        "tempo": float(song.tempo), "time_signature": [int(song.signature_numerator), int(song.signature_denominator)],
        "is_playing": bool(song.is_playing), "song_time_beats": float(song.current_song_time),
        "track_count": len(list(song.tracks)), "scene_count": len(list(song.scenes)), "can_undo": bool(song.can_undo),
    }


def c_list_tracks(song, a, ctx):
    return [_track_summary(i, tr) for i, tr in enumerate(song.tracks)]


def c_get_track(song, a, ctx):
    tr = _track(song, a["track"])
    out = _track_summary(a["track"], tr)
    out["clip_slots"] = []
    for i, slot in enumerate(tr.clip_slots):
        row = {"index": i, "has_clip": bool(slot.has_clip)}
        if slot.has_clip:
            c = slot.clip
            row.update(name=c.name, length_beats=float(c.length), is_midi=bool(c.is_midi_clip))
        out["clip_slots"].append(row)
    out["devices"] = [d.name for d in tr.devices]
    return out


def c_get_clip_notes(song, a, ctx):
    clip = _midi_clip(song, a["track"], a["slot"])
    notes = clip.get_notes_extended(0, 128, 0.0, float(clip.length))
    out = [{"pitch": int(n.pitch), "start": float(n.start_time), "duration": float(n.duration),
            "velocity": int(round(n.velocity)), "mute": bool(n.mute)} for n in list(notes)[:MAX_NOTES]]
    return {"notes": out, "truncated": len(notes) > MAX_NOTES}


def c_set_tempo(song, a, ctx):
    song.tempo = float(a["bpm"])
    return {"tempo": float(song.tempo)}


def c_transport(song, a, ctx):
    {"play": song.start_playing, "stop": song.stop_playing, "continue": song.continue_playing}[a["action"]]()
    return {"action": a["action"]}


def c_set_song_time(song, a, ctx):
    song.current_song_time = float(a["beats"])
    return {"song_time_beats": float(song.current_song_time)}


def c_create_midi_track(song, a, ctx):
    n = len(list(song.tracks))
    index = a.get("index", -1)
    if index > n:
        raise CommandError(f"index {index} is past the end; there are {n} tracks")
    song.create_midi_track(index)
    return {"index": n if index == -1 else index, "track_count": len(list(song.tracks))}


def c_set_track_name(song, a, ctx):
    _track(song, a["track"]).name = a["name"]
    return {"ok": True}


def c_set_track_mix(song, a, ctx):
    tr = _track(song, a["track"])
    if "volume" in a:
        tr.mixer_device.volume.value = _clamp_param(tr.mixer_device.volume, float(a["volume"]))
    if "pan" in a:
        tr.mixer_device.panning.value = _clamp_param(tr.mixer_device.panning, float(a["pan"]))
    if "mute" in a:
        tr.mute = a["mute"]
    if "solo" in a:
        tr.solo = a["solo"]
    if "arm" in a:
        if not tr.can_be_armed:
            raise CommandError(f"track {a['track']} can't be armed")
        tr.arm = a["arm"]
    return _track_summary(a["track"], tr)


def c_create_clip(song, a, ctx):
    tr = _track(song, a["track"])
    if not tr.has_midi_input:
        raise CommandError(f"track {a['track']} is an audio track; MIDI clips need a MIDI track")
    slot = _slot(song, a["track"], a["slot"])
    if slot.has_clip:
        raise CommandError(f"clip slot {a['slot']} on track {a['track']} already has a clip")
    slot.create_clip(float(a["length_beats"]))
    if "name" in a:
        slot.clip.name = a["name"]
    return {"ok": True}


def c_add_notes(song, a, ctx):
    clip = _midi_clip(song, a["track"], a["slot"])
    length = float(clip.length)
    for i, n in enumerate(a["notes"]):
        start = float(n["start"])
        if start >= length:
            raise CommandError(
                f"notes[{i}].start {start} is at or past clip length {length}; "
                "get_clip_notes and clear_notes only cover [0, length)"
            )
    specs = tuple(ctx["note_spec"](n["pitch"], float(n["start"]), float(n["duration"]),
                                   n.get("velocity", 100), n.get("mute", False)) for n in a["notes"])
    clip.add_new_notes(specs)
    return {"added": len(specs)}


def c_clear_notes(song, a, ctx):
    clip = _midi_clip(song, a["track"], a["slot"])
    # Cover the clip and any orphan past the end (schema allows starts up to
    # MAX_NOTE_START; remove filters by start_time, so +1 includes that bound).
    span = max(float(clip.length), float(MAX_NOTE_START) + 1.0)
    clip.remove_notes_extended(0, 128, 0.0, span)
    return {"ok": True}


def c_set_clip_name(song, a, ctx):
    _clip(song, a["track"], a["slot"]).name = a["name"]
    return {"ok": True}


def c_fire_clip(song, a, ctx):
    _slot(song, a["track"], a["slot"]).fire()
    return {"ok": True}


def c_stop_track(song, a, ctx):
    _track(song, a["track"]).stop_all_clips()
    return {"ok": True}


def c_fire_scene(song, a, ctx):
    scenes = list(song.scenes)
    if a["scene"] >= len(scenes):
        raise CommandError(f"no scene {a['scene']}; there are {len(scenes)}")
    scenes[a["scene"]].fire()
    return {"ok": True}


def c_list_devices(song, a, ctx):
    tr = _track(song, a["track"])
    return [{"index": i, "name": d.name,
             "parameters": [{"index": j, "name": p.name, "value": float(p.value), "min": float(p.min), "max": float(p.max)}
                            for j, p in enumerate(list(d.parameters)[:256])]}
            for i, d in enumerate(tr.devices)]


def c_set_device_parameter(song, a, ctx):
    devices = list(_track(song, a["track"]).devices)
    if a["device"] >= len(devices):
        raise CommandError(f"no device {a['device']} on track {a['track']}")
    params = list(devices[a["device"]].parameters)
    if a["parameter"] >= len(params):
        raise CommandError(f"no parameter {a['parameter']} on that device")
    p = params[a["parameter"]]
    p.value = _clamp_param(p, float(a["value"]))
    return {"name": p.name, "value": float(p.value)}


def c_undo(song, a, ctx):
    if not song.can_undo:
        raise CommandError("nothing to undo")
    song.undo()
    return {"ok": True}


COMMANDS = {
    "ping": (c_ping, "Check the bridge is up.", _obj({})),
    "get_song": (c_get_song, "Tempo, time signature, transport state, song position, and track and scene counts.", _obj({})),
    "list_tracks": (c_list_tracks, "Every track: name, MIDI or audio, mute, solo, arm, volume, pan.", _obj({})),
    "get_track": (c_get_track, "One track, with its clip slots and device names.", _obj({"track": TRACK}, ("track",))),
    "get_clip_notes": (c_get_clip_notes, "Notes in a MIDI clip (at most 2048).", _obj({"track": TRACK, "slot": SLOT}, ("track", "slot"))),
    "set_tempo": (c_set_tempo, "Set the song tempo.", _obj({"bpm": {"type": "number", "minimum": 20, "maximum": 999}}, ("bpm",))),
    "transport": (c_transport, "Start, stop or continue playback.", _obj({"action": {"type": "string", "enum": ["play", "stop", "continue"]}}, ("action",))),
    "set_song_time": (c_set_song_time, "Move the playhead, in beats.", _obj({"beats": {"type": "number", "minimum": 0, "maximum": 1000000}}, ("beats",))),
    "create_midi_track": (c_create_midi_track, "Add a MIDI track (index -1 = at the end).", _obj({"index": {"type": "integer", "minimum": -1, "maximum": 999}})),
    "set_track_name": (c_set_track_name, "Rename a track.", _obj({"track": TRACK, "name": NAME}, ("track", "name"))),
    "set_track_mix": (c_set_track_mix, "Set volume (0-1), pan (-1 to 1), mute, solo or arm. Values are clamped to the control's range.",
                      _obj({"track": TRACK, "volume": {"type": "number", "minimum": 0, "maximum": 1},
                            "pan": {"type": "number", "minimum": -1, "maximum": 1}, "mute": {"type": "boolean"},
                            "solo": {"type": "boolean"}, "arm": {"type": "boolean"}}, ("track",))),
    "create_clip": (c_create_clip, "Create an empty MIDI clip in an empty slot on a MIDI track.",
                    _obj({"track": TRACK, "slot": SLOT, "length_beats": {"type": "number", "minimum": 0.25, "maximum": 1024},
                          "name": NAME}, ("track", "slot", "length_beats"))),
    "add_notes": (c_add_notes, "Add notes to a MIDI clip (at most 2048 per call). Each note's start must be in [0, clip.length).",
                  _obj({"track": TRACK, "slot": SLOT, "notes": {"type": "array", "maxItems": MAX_NOTES, "items": NOTE}},
                       ("track", "slot", "notes"))),
    "clear_notes": (c_clear_notes, "Remove every note from a MIDI clip (including any past the clip end).",
                    _obj({"track": TRACK, "slot": SLOT}, ("track", "slot"))),
    "set_clip_name": (c_set_clip_name, "Rename a clip.", _obj({"track": TRACK, "slot": SLOT, "name": NAME}, ("track", "slot", "name"))),
    "fire_clip": (c_fire_clip, "Launch a clip slot.", _obj({"track": TRACK, "slot": SLOT}, ("track", "slot"))),
    "stop_track": (c_stop_track, "Stop every clip on a track.", _obj({"track": TRACK}, ("track",))),
    "fire_scene": (c_fire_scene, "Launch a scene.", _obj({"scene": {"type": "integer", "minimum": 0, "maximum": 999}}, ("scene",))),
    "list_devices": (c_list_devices, "Devices on a track, with their parameters and ranges.", _obj({"track": TRACK}, ("track",))),
    "set_device_parameter": (c_set_device_parameter, "Set a device parameter; the value is clamped to its range.",
                             _obj({"track": TRACK, "device": {"type": "integer", "minimum": 0, "maximum": 999},
                                   "parameter": {"type": "integer", "minimum": 0, "maximum": 999}, "value": {"type": "number"}},
                                  ("track", "device", "parameter", "value"))),
    "undo": (c_undo, "Undo the last change in Live.", _obj({})),
}


def handle_request(req, token, song_fn, note_spec):
    """One decoded request -> one response dict. The token is checked before
    anything else, including the command name."""
    rid = req.get("id") if isinstance(req, dict) else None
    if not isinstance(rid, (str, int)) or isinstance(rid, bool):
        rid = None

    def err(msg):
        return {"id": rid, "ok": False, "error": msg}

    if not isinstance(req, dict):
        return err("request must be a JSON object")
    given = req.get("token")
    if not isinstance(given, str) or not hmac.compare_digest(given.encode(), token.encode()):
        return err("unauthorized")
    cmd = req.get("cmd")
    if cmd not in COMMANDS:
        return err(f"unknown command {cmd!r}")
    fn, _, schema = COMMANDS[cmd]
    args = req.get("args", {})
    try:
        _check_object(args, schema, cmd)
        return {"id": rid, "ok": True, "result": fn(song_fn(), args, {"note_spec": note_spec})}
    except CommandError as exc:
        return err(str(exc))
    except Exception as exc:                 # a Live API error: report it, never crash Live's thread
        return err(f"Live refused: {type(exc).__name__}: {exc}")


class _Client:
    def __init__(self, sock):
        self.sock, self.inbuf, self.outbuf, self.closing = sock, b"", b"", False


class Bridge:
    """Polled, single-threaded TCP server. Call start() once, poll() from Live's
    main thread, stop() on disconnect."""

    def __init__(self, song_fn, note_spec, state_dir, log=print):
        self.song_fn, self.note_spec, self.state_dir, self.log = song_fn, note_spec, state_dir, log
        self.sock, self.token, self.port, self.clients = None, None, None, []

    def start(self):
        self.token = read_token(self.state_dir)
        if not self.token:
            self.log("ClaudeLive: no usable token file (owner-only, 32+ chars); not listening")
            return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((HOST, 0))
        s.listen(MAX_CLIENTS)
        s.setblocking(False)
        self.sock, self.port = s, s.getsockname()[1]
        port_path = os.path.join(self.state_dir, "port")
        tmp = port_path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(str(self.port))
        os.replace(tmp, port_path)
        self.log(f"ClaudeLive {VERSION}: listening on {HOST}:{self.port}")
        return True

    def poll(self):
        if self.sock is None:
            return
        while len(self.clients) < MAX_CLIENTS:
            try:
                conn, _ = self.sock.accept()
            except (BlockingIOError, InterruptedError):
                break
            conn.setblocking(False)
            self.clients.append(_Client(conn))
        budget = MAX_COMMANDS_PER_POLL
        for c in list(self.clients):
            budget = self._serve(c, budget)
        self.clients = [c for c in self.clients if not c.closing or c.outbuf]

    def _serve(self, c, budget):
        try:
            while True:
                chunk = c.sock.recv(65536)
                if not chunk:
                    c.closing = True
                    break
                c.inbuf += chunk
                if len(c.inbuf) > MAX_LINE and b"\n" not in c.inbuf[:MAX_LINE]:
                    c.outbuf += json.dumps({"id": None, "ok": False, "error": "request too large"}).encode() + b"\n"
                    c.inbuf, c.closing = b"", True
                    break
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            c.closing = True
        while budget > 0 and b"\n" in c.inbuf:
            line, c.inbuf = c.inbuf.split(b"\n", 1)
            if len(line) > MAX_LINE:
                resp = {"id": None, "ok": False, "error": "request too large"}
            else:
                try:
                    req = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    req = None
                resp = (handle_request(req, self.token, self.song_fn, self.note_spec) if req is not None
                        else {"id": None, "ok": False, "error": "not JSON"})
            c.outbuf += json.dumps(resp).encode() + b"\n"
            budget -= 1
        if c.outbuf:
            try:
                sent = c.sock.send(c.outbuf)
                c.outbuf = c.outbuf[sent:]
            except (BlockingIOError, InterruptedError):
                pass
            except OSError:
                c.outbuf, c.closing = b"", True
        if c.closing and not c.outbuf:
            try:
                c.sock.close()
            except OSError:
                pass
        return budget

    def stop(self):
        for c in self.clients:
            try:
                c.sock.close()
            except OSError:
                pass
        self.clients = []
        if self.sock is not None:
            self.sock.close()
            self.sock = None
        try:
            os.remove(os.path.join(self.state_dir, "port"))
        except OSError:
            pass
