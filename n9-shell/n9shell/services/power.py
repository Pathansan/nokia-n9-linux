"""Battery / charger state. UPower over D-Bus when it is running, kernel power_supply uevents otherwise."""
import glob, os
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
from .base import Service
from .uevent import UeventWatch

UPOWER = ("org.freedesktop.UPower", "/org/freedesktop/UPower/devices/DisplayDevice",
          "org.freedesktop.UPower.Device")
STATES = {0: "Unknown", 1: "Charging", 2: "Discharging", 3: "Empty", 4: "Full", 5: "Charging", 6: "Discharging"}


def _rd(p, d=""):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return d


def read_sysfs(root="/sys/class/power_supply"):
    for p in sorted(glob.glob(root + "/*")):
        if _rd(p + "/type") == "Battery" and _rd(p + "/capacity").isdigit():
            return int(_rd(p + "/capacity")), _rd(p + "/status") or "Unknown"
    return None, "Unknown"


class Power(Service):
    percent = None
    state = "Unknown"

    def __init__(self, sysfs_root="/sys/class/power_supply", use_upower=True):
        super().__init__()
        self.root = sysfs_root
        self.proxy = None
        if use_upower:
            try:
                self.proxy = Gio.DBusProxy.new_for_bus_sync(
                    Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None, *UPOWER, None)
                if self.proxy.get_name_owner() is None:
                    self.proxy = None
            except GLib.Error:
                self.proxy = None
        if self.proxy is not None:
            self.proxy.connect("g-properties-changed", lambda *_: (self.refresh(), self.emit_soon()))
            self.backend = "upower"
        else:
            self.watch = UeventWatch(["power_supply"], lambda ev: (self.refresh(), self.emit_soon()))
            self.backend = "uevent"
        self.refresh()

    def refresh(self):
        if self.proxy is not None:
            p = self.proxy.get_cached_property("Percentage")
            s = self.proxy.get_cached_property("State")
            if p is not None:
                self.percent = int(round(p.get_double()))
                self.state = STATES.get(s.get_uint32() if s else 0, "Unknown")
                return
        self.percent, self.state = read_sysfs(self.root)

    @property
    def charging(self):
        return self.state in ("Charging", "Full")
