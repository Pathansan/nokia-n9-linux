"""Quick-settings shade: toggle tiles, brightness/volume sliders, notification list."""
import subprocess, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


def ago(t, now=None):
    s = int((now or time.time()) - t)
    if s < 60: return "now"
    if s < 3600: return "%d min" % (s // 60)
    if s < 86400: return "%d h" % (s // 3600)
    return "%d d" % (s // 86400)


def ctl(*args):
    subprocess.Popen(["sudo", "-n", "/usr/local/sbin/n9-ctl", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Tile(Gtk.ToggleButton):
    def __init__(self, label, icon, on_toggle):
        super().__init__(); self.get_style_context().add_class("tile"); self.set_can_focus(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR); img.set_pixel_size(28)
        box.pack_start(img, False, False, 0); box.pack_start(Gtk.Label(label=label), False, False, 0)
        self.add(box); self.set_size_request(-1, 76)
        self._cb = on_toggle
        self.connect("toggled", lambda b: self._cb(b.get_active()))


class Debounced:
    """Collapse slider drags into one call per `ms`."""
    def __init__(self, fn, ms=150):
        self.fn, self.ms, self._id, self._v = fn, ms, 0, None

    def __call__(self, v):
        self._v = v
        if not self._id:
            self._id = GLib.timeout_add(self.ms, self._fire)

    def _fire(self):
        self._id = 0; self.fn(self._v); return False


class ShadeContent(Gtk.Box):
    def __init__(self, notifications, backlight, audio, network, on_close=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.notifs, self.bl, self.audio = notifications, backlight, audio
        self.set_margin_start(12); self.set_margin_end(12); self.set_margin_top(10)
        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        self.wifi = Tile("Wi-Fi", "network-wireless-symbolic", lambda on: ctl("wifi", "on" if on else "off"))
        self.wifi.set_active(bool(network.connected))
        self.rot = Tile("Rotate", "object-rotate-right-symbolic", lambda on: ctl("rotlock", "off" if on else "on"))
        self.rot.set_active(True)
        self.dnd = Tile("Quiet", "notifications-disabled-symbolic", lambda on: setattr(self, "quiet", on))
        self.quiet = False
        for i, t in enumerate((self.wifi, self.rot, self.dnd)):
            grid.attach(t, i, 0, 1, 1)
        self.pack_start(grid, False, False, 0)
        self.br = self._slider("display-brightness-symbolic", 5, 255, backlight.value, Debounced(backlight.set))
        self.vol = self._slider("audio-volume-high-symbolic", 0, 100, audio.volume or 50, Debounced(audio.set_volume))
        audio.connect(lambda *_: self._sync_vol())
        head = Gtk.Box(); t = Gtk.Label(label="Notifications"); t.get_style_context().add_class("title")
        clear = Gtk.Button(label="Clear"); clear.connect("clicked", lambda *_: notifications.clear())
        head.pack_start(t, False, False, 0); head.pack_end(clear, False, False, 0)
        self.pack_start(head, False, False, 0)
        self.listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.add(self.listbox)
        self.pack_start(sw, True, True, 0)
        notifications.connect(lambda *_: self.rebuild())
        self.rebuild()

    def _slider(self, icon, lo, hi, val, cb):
        row = Gtk.Box(spacing=10)
        row.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1); s.set_draw_value(False); s.set_value(val)
        s.set_size_request(-1, 48); s.connect("value-changed", lambda w: cb(w.get_value()))
        row.pack_start(s, True, True, 0); self.pack_start(row, False, False, 0)
        return s

    def _sync_vol(self):
        if self.audio.volume is not None and abs(self.vol.get_value() - self.audio.volume) > 1:
            self.vol.set_value(self.audio.volume)

    def rebuild(self):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        if not self.notifs.items:
            l = Gtk.Label(label="No notifications"); l.get_style_context().add_class("dim"); self.listbox.pack_start(l, False, False, 20)
        for n in self.notifs.items:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); card.get_style_context().add_class("card")
            top = Gtk.Label(label="%s · %s" % (n["app"] or "System", ago(n["t"])), xalign=0)
            top.get_style_context().add_class("dim")
            s = Gtk.Label(label=n["summary"], xalign=0); s.get_style_context().add_class("title")
            b = Gtk.Label(label=n["body"], xalign=0, wrap=True)
            for w in (top, s, b): card.pack_start(w, False, False, 0)
            ev = Gtk.EventBox(); ev.add(card)
            ev.connect("button-release-event", lambda _w, _e, i=n["id"]: self.notifs.remove(i))   # tap dismisses
            self.listbox.pack_start(ev, False, False, 0)
        self.listbox.show_all()
