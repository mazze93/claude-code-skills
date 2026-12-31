"""A small stand-in for Live's object model: only the attributes and methods
core.py uses, with names checked against real use in the harvested candidates
(AbletonOSC clip.py, ahujasid __init__.py). It records calls so tests can assert
what reached Live."""


class Param:
    def __init__(self, name, value, lo=0.0, hi=1.0):
        self.name, self.value, self.min, self.max = name, value, lo, hi


class Mixer:
    def __init__(self):
        self.volume = Param("Volume", 0.85)
        self.panning = Param("Pan", 0.0, -1.0, 1.0)


class Note:
    def __init__(self, pitch, start_time, duration, velocity, mute):
        self.pitch, self.start_time, self.duration, self.velocity, self.mute = pitch, start_time, duration, velocity, mute


def note_spec(pitch, start_time, duration, velocity, mute):
    return Note(pitch, start_time, duration, velocity, mute)


class Clip:
    def __init__(self, length, midi=True, name=""):
        self.length, self.is_midi_clip, self.name, self.notes = length, midi, name, []

    def get_notes_extended(self, from_pitch, pitch_span, from_time, time_span):
        return tuple(n for n in self.notes if from_pitch <= n.pitch < from_pitch + pitch_span
                     and from_time <= n.start_time < from_time + time_span)

    def add_new_notes(self, specs):
        assert isinstance(specs, tuple)
        self.notes.extend(specs)

    def remove_notes_extended(self, from_pitch, pitch_span, from_time, time_span):
        keep = set(map(id, self.get_notes_extended(from_pitch, pitch_span, from_time, time_span)))
        self.notes = [n for n in self.notes if id(n) not in keep]


class ClipSlot:
    def __init__(self, clip=None):
        self.clip, self.fired = clip, 0

    @property
    def has_clip(self):
        return self.clip is not None

    def create_clip(self, length):
        assert self.clip is None
        self.clip = Clip(length)

    def fire(self):
        self.fired += 1


class Device:
    def __init__(self, name, params):
        self.name, self.parameters = name, params


class Track:
    def __init__(self, name, midi=True, slots=4, armable=True):
        self.name, self.has_midi_input, self.can_be_armed = name, midi, armable
        self.mute = self.solo = self.arm = False
        self.mixer_device = Mixer()
        self.clip_slots = [ClipSlot() for _ in range(slots)]
        self.devices = [Device("Drift", [Param("Filter Freq", 0.5), Param("Volume", 0.7, 0.0, 1.0)])]
        self.stopped = 0

    def stop_all_clips(self):
        self.stopped += 1


class Scene:
    def __init__(self):
        self.fired = 0

    def fire(self):
        self.fired += 1


class Song:
    def __init__(self):
        self.tempo, self.signature_numerator, self.signature_denominator = 120.0, 4, 4
        self.is_playing, self.current_song_time, self.can_undo = False, 0.0, False
        self.tracks = [Track("1-MIDI"), Track("2-Audio", midi=False)]
        self.scenes = [Scene() for _ in range(4)]
        self.calls = []

    def start_playing(self):
        self.is_playing = True; self.calls.append("start_playing")

    def stop_playing(self):
        self.is_playing = False; self.calls.append("stop_playing")

    def continue_playing(self):
        self.is_playing = True; self.calls.append("continue_playing")

    def create_midi_track(self, index):
        t = Track(f"{len(self.tracks) + 1}-MIDI")
        self.tracks.insert(len(self.tracks) if index == -1 else index, t)
        self.can_undo = True

    def undo(self):
        self.calls.append("undo"); self.can_undo = False
