"""Swipe detection that works with touch and mouse, no polling."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

MIN_PX = 60


def classify_swipe(dx, dy, min_px=MIN_PX):
    """Return 'up', 'down', 'left', 'right' or None for a drag of (dx, dy) pixels."""
    if max(abs(dx), abs(dy)) < min_px:
        return None
    if abs(dy) >= abs(dx):
        return "down" if dy > 0 else "up"
    return "right" if dx > 0 else "left"


class SwipeArea(Gtk.EventBox):
    """Wraps a child; calls on_swipe(direction, start_x, start_y) when a drag ends."""
    def __init__(self, on_swipe, child=None):
        super().__init__()
        self.on_swipe = on_swipe; self._p = None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        if child is not None:
            self.add(child)

    def _press(self, _w, ev):
        self._p = (ev.x_root, ev.y_root); return False

    def _release(self, _w, ev):
        if self._p:
            d = classify_swipe(ev.x_root - self._p[0], ev.y_root - self._p[1])
            if d:
                self.on_swipe(d, *self._p)
        self._p = None; return False
