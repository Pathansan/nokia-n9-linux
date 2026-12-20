"""Entry point: wires services and windows together. Run: python3 -m n9shell.app"""
import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gio, GLib
from .services.power import Power
from .services.network import Network
from .services.audio import Audio
from .services.backlight import Backlight
from .services.notifications import Notifications
from .ui import common
from .ui.statusbar import StatusBar
from .ui.navbar import NavBar
from .ui.launcher import Launcher
from .ui.shade import ShadeContent
from .ui.lock import LockScreen
from .ui.switcher import Switcher
from .ui.gestures import SwipeArea


def wm_windows():
    out = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True).stdout.splitlines()
    res = []
    for l in out:
        p = l.split(None, 3)
        if len(p) == 4 and not p[1] == "-1" and not p[3].startswith("n9-shell"):
            res.append((p[0], p[3]))
    return res


class Shell:
    def __init__(self):
        w, h = common.screen_size(); self.w, self.h = w, h
        common.load_css()
        self.power, self.net, self.audio, self.bl, self.notifs = Power(), Network(), Audio(), Backlight(), Notifications()
        self.status = StatusBar(self.power, self.net, self.notifs, on_tap=lambda: self.show("shade"))
        self.nav = NavBar(lambda: self.back(), lambda: self.show("home"), lambda: self.show("recents"))
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.stack.set_transition_duration(120)
        self.launcher = Launcher(self.launch)
        self.stack.add_named(self.launcher, "home")
        self.stack.add_named(ShadeContent(self.notifs, self.bl, self.audio, self.net), "shade")
        self.switcher_holder = Gtk.Box(); self.stack.add_named(self.switcher_holder, "recents")
        self.lock = LockScreen(self.notifs, lambda: self.show("home"))
        self.stack.add_named(self.lock, "lock")
        self.win = Gtk.Window(); self.win.set_title("n9-shell"); self.win.set_decorated(False)
        self.win.add(SwipeArea(self._swipe, self.stack))

    def _swipe(self, d, x, y):
        cur = self.stack.get_visible_child_name()
        if d == "down" and y < 100 and cur == "home": self.show("shade")
        elif d == "up" and cur == "shade": self.show("home")

    def show(self, name):
        if name == "recents":
            for c in self.switcher_holder.get_children(): self.switcher_holder.remove(c)
            sw = Switcher(wm_windows, lambda i: (subprocess.Popen(["wmctrl", "-i", "-a", i]), self.show("home")),
                          lambda i: subprocess.Popen(["wmctrl", "-i", "-c", i]), lambda: self.show("home"))
            self.switcher_holder.pack_start(sw, True, True, 0); sw.show_all()
        self.stack.set_visible_child_name(name)

    def back(self):
        subprocess.Popen(["xdotool", "key", "alt+Left"])

    def launch(self, app):
        app.launch([], None)

    def run(self):
        self.status.show_all(); self.nav.show_all(); self.win.show_all()
        self.status.place(self.w, self.h); self.nav.place(self.w, self.h)
        self.win.move(0, common.BAR_TOP); self.win.resize(self.w, self.h - common.BAR_TOP - common.BAR_BOT)
        Gtk.main()


def main():
    Shell().run()


if __name__ == "__main__":
    main()
