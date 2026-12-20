"""Status bar: clock, notification count, Wi-Fi, battery. Updates only on service events and once a minute."""
import time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("GdkX11", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkX11  # noqa: F401
from .common import BAR_TOP, set_strut


def battery_icon(percent, charging):
    lvl = min(100, (percent + 5) // 10 * 10)
    if charging and lvl == 100:
        return "battery-level-100-charged-symbolic"
    return "battery-level-%d%s-symbolic" % (lvl, "-charging" if charging else "")


def wifi_icon(connected, quality):
    if not connected:
        return "network-wireless-offline-symbolic"
    q = 50 if quality is None else quality
    return "network-wireless-signal-%s-symbolic" % ("excellent" if q > 55 else "good" if q > 40 else "ok" if q > 25 else "weak")


class StatusContent(Gtk.Box):
    def __init__(self, power, network, notifications):
        super().__init__(spacing=10)
        self.power, self.network, self.notifs = power, network, notifications
        self.set_margin_start(14); self.set_margin_end(14)
        self.clock = Gtk.Label(); self.dot = Gtk.Label(); self.dot.get_style_context().add_class("accent")
        self.wifi = Gtk.Image(); self.bat = Gtk.Image(); self.pct = Gtk.Label()
        for im in (self.wifi, self.bat):
            im.set_pixel_size(26)
        self.pack_start(self.clock, False, False, 0); self.pack_start(self.dot, False, False, 0)
        self.pack_end(self.pct, False, False, 0); self.pack_end(self.bat, False, False, 0); self.pack_end(self.wifi, False, False, 8)
        power.connect(lambda *_: self.update_power())
        network.connect(lambda *_: self.update_net())
        notifications.connect(lambda *_: self.update_notifs())
        self.update_all()
        # one timer per minute, aligned to the minute boundary (not a polling loop)
        GLib.timeout_add_seconds(60 - time.localtime().tm_sec, self._align)

    def _align(self):
        self.update_clock()
        GLib.timeout_add_seconds(60, lambda: (self.update_clock(), True)[1])
        return False

    def update_all(self):
        self.update_clock(); self.update_power(); self.update_net(); self.update_notifs()

    def update_clock(self):
        self.clock.set_text(time.strftime("%H:%M"))

    def update_power(self):
        if self.power.percent is not None:
            self.bat.set_from_icon_name(battery_icon(self.power.percent, self.power.charging), Gtk.IconSize.LARGE_TOOLBAR)
            self.pct.set_text("%d%%" % self.power.percent)

    def update_net(self):
        self.wifi.set_from_icon_name(wifi_icon(self.network.connected, self.network.quality()), Gtk.IconSize.LARGE_TOOLBAR)

    def update_notifs(self):
        n = len(self.notifs.items)
        self.dot.set_text("● %d" % n if n else "")


class StatusBar(Gtk.Window):
    def __init__(self, power, network, notifications, on_tap=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK); self.set_decorated(False)
        self.get_style_context().add_class("bar")
        ev = Gtk.EventBox(); ev.add(StatusContent(power, network, notifications))
        if on_tap:
            ev.connect("button-release-event", lambda *_: on_tap())
        self.add(ev)

    def place(self, w, h):
        self.resize(w, BAR_TOP); self.move(0, 0); set_strut(self, top=BAR_TOP, width=w)
