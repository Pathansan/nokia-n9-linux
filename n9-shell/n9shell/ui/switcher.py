"""Multitasking switcher: one card per open window; tap to switch, swipe sideways or tap X to close."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from .gestures import SwipeArea


class Switcher(Gtk.Box):
    """`windows()` -> list of (id, title); callbacks: activate(id), close(id)."""
    def __init__(self, windows, activate, close, on_empty=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.windows, self.activate, self.close, self.on_empty = windows, activate, close, on_empty
        self.set_margin_start(16); self.set_margin_end(16); self.set_margin_top(12)
        self.inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.add(self.inner)
        self.pack_start(sw, True, True, 0)
        allb = Gtk.Button(label="Close all"); allb.connect("clicked", lambda *_: self.close_all())
        self.pack_end(allb, False, False, 8)
        self.rebuild()

    def rebuild(self):
        for c in self.inner.get_children():
            self.inner.remove(c)
        wins = self.windows()
        if not wins:
            l = Gtk.Label(label="No recent apps"); l.get_style_context().add_class("dim"); self.inner.pack_start(l, False, False, 40)
        for wid, title in wins:
            card = Gtk.Box(spacing=8); card.get_style_context().add_class("card"); card.set_size_request(-1, 96)
            name = Gtk.Label(label=title, xalign=0); name.get_style_context().add_class("title")
            x = Gtk.Button(label="✕"); x.set_size_request(56, 56); x.connect("clicked", lambda *_b, w=wid: self._close(w))
            card.pack_start(name, True, True, 8); card.pack_end(x, False, False, 4)
            ev = SwipeArea(lambda d, *_a, w=wid: self._close(w) if d in ("left", "right") else None, card)
            btn = Gtk.EventBox(); btn.add(ev)
            tap = Gtk.GestureMultiPress.new(btn); tap.connect("released", lambda g, n, x_, y_, w=wid: self.activate(w))
            btn._tap = tap
            self.inner.pack_start(btn, False, False, 0)
        self.inner.show_all()

    def _close(self, wid):
        self.close(wid); self.rebuild()
        if not self.windows() and self.on_empty:
            self.on_empty()

    def close_all(self):
        for wid, _ in self.windows():
            self.close(wid)
        self.rebuild()
        if self.on_empty: self.on_empty()
