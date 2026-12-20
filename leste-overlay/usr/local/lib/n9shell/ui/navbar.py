"""Bottom navigation bar: back, home, recents. 48 dp+ targets (the bar is 72 px tall)."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
from .common import BAR_BOT, set_strut


class NavContent(Gtk.Box):
    def __init__(self, on_back, on_home, on_recents):
        super().__init__(homogeneous=True)
        for label, cb in (("◀", on_back), ("●", on_home), ("▣", on_recents)):
            b = Gtk.Button(label=label); b.set_can_focus(False)
            b.get_style_context().add_class("navbtn")
            b.connect("clicked", lambda _b, f=cb: f())
            self.pack_start(b, True, True, 0)


class NavBar(Gtk.Window):
    def __init__(self, on_back, on_home, on_recents):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK); self.set_decorated(False)
        self.get_style_context().add_class("bar")
        self.add(NavContent(on_back, on_home, on_recents))

    def place(self, w, h):
        self.resize(w, BAR_BOT); self.move(0, h - BAR_BOT); set_strut(self, bottom=BAR_BOT, width=w)
