"""Run with: make test   (uses a private session bus; reads real sysfs / system services read-only)."""
import os, sys, unittest, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
from n9shell.services import uevent, power, network, audio, backlight, notifications


def spin(ms, cond=lambda: False):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    GLib.timeout_add(20, lambda: (loop.quit() if cond() else None, True)[1])
    loop.run()


class T(unittest.TestCase):
    def test_uevent_parse(self):
        ev = uevent.parse_uevent(b"change@/devices/x\0ACTION=change\0SUBSYSTEM=power_supply\0POWER_SUPPLY_NAME=bq27521\0")
        self.assertEqual(ev["SUBSYSTEM"], "power_supply"); self.assertEqual(ev["ACTION"], "change")

    def test_power_sysfs(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/bat")
            for n, v in (("type", "Battery"), ("capacity", "87"), ("status", "Charging")):
                open(d + "/bat/" + n, "w").write(v + "\n")
            p = power.Power(sysfs_root=d, use_upower=False)
            self.assertEqual((p.percent, p.state, p.charging, p.backend), (87, "Charging", True, "uevent"))

    def test_signal_quality(self):
        with tempfile.NamedTemporaryFile("w", suffix=".w", delete=False) as f:
            f.write("Inter-| sta\n face | tus\n wlan0: 0000   54.  -56.  -256        0      0      0      0      0        0\n")
        self.assertEqual(network.signal_quality(f.name), 54); os.unlink(f.name)
        self.assertIsNone(network.signal_quality("/nonexistent"))

    def test_volume_parse(self):
        self.assertEqual(audio.parse_volume("Volume: front-left: 32768 /  50% / -18.06 dB"), 50)
        self.assertIsNone(audio.parse_volume("nothing"))

    def test_backlight(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/bl"); open(d + "/bl/brightness", "w").write("120"); open(d + "/bl/max_brightness", "w").write("255")
            b = backlight.Backlight(d); self.assertEqual((b.value, b.max), (120, 255))

    def test_notifications_roundtrip(self):
        n = notifications.Notifications()
        spin(1500, lambda: n.owned)
        self.assertTrue(n.owned, "name not acquired (run via dbus-run-session)")
        got = []; n.connect(lambda s: got.append(s.new))
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        out = []
        bus.call("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                 "org.freedesktop.Notifications", "Notify",
                 GLib.Variant("(susssasa{sv}i)", ("Messages", 0, "", "Marco", "hello", [], {}, 3000)),
                 GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, 3000, None,
                 lambda c, r: out.append(c.call_finish(r)))   # async: the server runs in this same main loop
        spin(3000, lambda: out)
        self.assertTrue(out, "no reply")
        nid = out[0].unpack()[0]
        self.assertEqual(n.items[0]["summary"], "Marco"); self.assertEqual(n.items[0]["id"], nid)
        n.remove(nid); self.assertEqual(n.items, [])


class IconNames(unittest.TestCase):
    def test_icons(self):
        from n9shell.ui.statusbar import battery_icon, wifi_icon
        self.assertEqual(battery_icon(73, True), "battery-level-70-charging-symbolic")
        self.assertEqual(battery_icon(100, True), "battery-level-100-charged-symbolic")
        self.assertEqual(battery_icon(3, False), "battery-level-0-symbolic")
        self.assertEqual(wifi_icon(False, 80), "network-wireless-offline-symbolic")
        self.assertEqual(wifi_icon(True, 60), "network-wireless-signal-excellent-symbolic")


class LauncherLogic(unittest.TestCase):
    class A:
        def __init__(s, i, n, d=""): s.i, s.n, s.d = i, n, d
        def get_id(s): return s.i
        def get_display_name(s): return s.n
        def get_description(s): return s.d
    def test_filter_and_dock(self):
        from n9shell.ui.launcher import filter_apps, pick_dock
        A = self.A
        apps = [A("a.desktop", "Calculator"), A("b.desktop", "Web Browser"), A("c.desktop", "Camera"), A("d.desktop", "Notes", "write text")]
        self.assertEqual([a.n for a in filter_apps(apps, "ca")], ["Calculator", "Camera"])
        self.assertEqual([a.n for a in filter_apps(apps, "write")], ["Notes"])
        self.assertEqual(len(filter_apps(apps, "")), 4)
        d = pick_dock(apps)
        self.assertEqual(len(d), 4); self.assertEqual(d[0].n, "Web Browser")


class Gestures(unittest.TestCase):
    def test_swipe_and_ago(self):
        from n9shell.ui.gestures import classify_swipe
        from n9shell.ui.shade import ago
        self.assertIsNone(classify_swipe(10, 20))
        self.assertEqual(classify_swipe(5, 120), "down"); self.assertEqual(classify_swipe(5, -120), "up")
        self.assertEqual(classify_swipe(-90, 10), "left"); self.assertEqual(classify_swipe(90, 10), "right")
        self.assertEqual(ago(100, 130), "now"); self.assertEqual(ago(0, 7200), "2 h")


class Lock(unittest.TestCase):
    def test_pin(self):
        import tempfile, os
        from n9shell.ui import lock
        d = tempfile.mkdtemp(); p = os.path.join(d, "pin")
        self.assertTrue(lock.check_pin("x", p))          # none set -> open
        lock.set_pin("2468", p)
        self.assertEqual(oct(os.stat(p).st_mode & 0o777), "0o600")
        self.assertNotIn("2468", open(p).read())
        self.assertTrue(lock.check_pin("2468", p)); self.assertFalse(lock.check_pin("1111", p))
    def test_lockout(self):
        import tempfile, os
        from n9shell.ui import lock
        p = os.path.join(tempfile.mkdtemp(), "pin"); lock.set_pin("1234", p)
        ok = []; pad = lock.PinPad(lambda: ok.append(1), p)
        for _ in range(5):
            for k in "0000": pad.key(k, 100)
            pad.key("✓", 100)
        self.assertEqual(pad.locked_until, 130)
        for k in "1234": pad.key(k, 110)
        pad.key("✓", 110); self.assertFalse(ok)            # still locked out
        for k in "1234": pad.key(k, 140)
        pad.key("✓", 140); self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
