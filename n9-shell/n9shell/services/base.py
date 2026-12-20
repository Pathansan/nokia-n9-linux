"""Tiny signal helper so services work without a GTK main window (tests, headless)."""
from gi.repository import GLib


class Service:
    def __init__(self):
        self._subs = []
        self._pending = None

    def connect(self, fn):
        self._subs.append(fn)
        return fn

    def emit(self):
        for fn in list(self._subs):
            try:
                fn(self)
            except Exception as e:              # a broken listener must not kill the others
                print("listener error:", e, flush=True)

    def emit_soon(self, ms=150):
        """Coalesce bursts of kernel/D-Bus events into a single `changed`."""
        if self._pending is None:
            self._pending = GLib.timeout_add(ms, self._fire)

    def _fire(self):
        self._pending = None
        self.emit()
        return False
