"""ClaudeLive control surface: the thin shell Live loads. Everything testable
lives in core.py. This file is the only one that imports Live.

It takes a free control-surface slot with Input and Output set to None. It sends
and receives no MIDI, and it leaves the other slots and every MIDI port's
Track/Sync/Remote setting untouched (the KeyLab's clock output included).
"""
import time

import Live
from _Framework.ControlSurface import ControlSurface

from .core import Bridge, default_state_dir

LAG_WARN_MS = 100


def _note_spec(pitch, start_time, duration, velocity, mute):
    return Live.Clip.MidiNoteSpecification(pitch=pitch, start_time=start_time, duration=duration,
                                           velocity=velocity, mute=mute)


class ClaudeLive(ControlSurface):
    def __init__(self, c_instance):
        ControlSurface.__init__(self, c_instance)
        self._bridge = Bridge(song_fn=self.song, note_spec=_note_spec,
                              state_dir=default_state_dir(), log=self.log_message)
        if self._bridge.start():
            self.show_message("ClaudeLive: ready on 127.0.0.1:%d" % self._bridge.port)
        else:
            self.show_message("ClaudeLive: no token file. Run the plugin's install script.")

    def update_display(self):
        # Live calls this on its main thread, about ten times a second. The bridge
        # does all of its socket and Live API work here and nowhere else.
        ControlSurface.update_display(self)
        started = time.time()
        self._bridge.poll()
        spent = (time.time() - started) * 1000
        if spent > LAG_WARN_MS:
            self.log_message("ClaudeLive: poll took %d ms" % spent)

    def disconnect(self):
        self._bridge.stop()
        ControlSurface.disconnect(self)
