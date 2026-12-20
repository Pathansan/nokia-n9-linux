"""Volume through PulseAudio: `pactl subscribe` gives events; values are read only after an event."""
import re
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
from .base import Service


def parse_volume(text):
    m = re.search(r"(\d+)%", text)
    return int(m.group(1)) if m else None


class Audio(Service):
    volume = None
    muted = False

    def __init__(self):
        super().__init__()
        self.proc = None
        try:
            self.proc = Gio.Subprocess.new(["pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            self.stream = Gio.DataInputStream.new(self.proc.get_stdout_pipe())
            self._next_line()
        except GLib.Error:
            self.proc = None                      # no PulseAudio: volume stays unknown
        self.refresh_async()

    def _next_line(self):
        self.stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self._on_line)

    def _on_line(self, stream, res):
        try:
            line, _ = stream.read_line_finish_utf8(res)
        except GLib.Error:
            return
        if line is None:
            return
        if "sink" in line and "change" in line:
            self.refresh_async()
        self._next_line()

    def refresh_async(self):
        try:
            p = Gio.Subprocess.new(["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                                   Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            return
        p.communicate_utf8_async(None, None, self._vol_done)

    def _vol_done(self, p, res):
        try:
            ok, out, _ = p.communicate_utf8_finish(res)
        except GLib.Error:
            return
        v = parse_volume(out or "")
        if v is not None and v != self.volume:
            self.volume = v
            self.emit()

    def set_volume(self, percent):
        percent = max(0, min(100, int(percent)))
        try:
            Gio.Subprocess.new(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % percent], Gio.SubprocessFlags.NONE)
        except GLib.Error:
            pass
