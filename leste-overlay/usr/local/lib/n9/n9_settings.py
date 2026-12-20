#!/usr/bin/python3
"""n9-settings: Settings app for the N9 phone shell (GTK3, Cheip-like style)."""
import glob, os, shutil, subprocess, threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = open("/usr/local/share/n9/theme.css", "rb").read()


def run(*a, t=8):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ""


def rd(p, d=""):
    try:
        return open(p).read().strip()
    except OSError:
        return d


def ctl(*a, t=20):
    return run("sudo", "-n", "/usr/local/sbin/n9-ctl", *a, t=t)


def bg(fn, done=None):
    def w():
        r = fn()
        if done:
            GLib.idle_add(lambda: (done(r), False)[1])
    threading.Thread(target=w, daemon=True).start()


def label(text, cls=None, xalign=0.0, wrap=False):
    l = Gtk.Label(label=text, xalign=xalign)
    if cls:
        l.get_style_context().add_class(cls)
    l.set_line_wrap(wrap)
    return l


def row(title, sub=None, cb=None, widget=None):
    b = Gtk.Button(); b.get_style_context().add_class("row"); b.set_relief(Gtk.ReliefStyle.NONE)
    h = Gtk.Box(spacing=10)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    v.pack_start(label(title), False, False, 0)
    if sub:
        v.pack_start(label(sub, "sub"), False, False, 0)
    h.pack_start(v, True, True, 0)
    if widget:
        h.pack_end(widget, False, False, 0)
    elif cb:
        h.pack_end(label("›", "sub"), False, False, 0)
    b.add(h)
    if cb:
        b.connect("clicked", lambda *_: cb())
    return b


class Settings(Gtk.Window):
    def __init__(self):
        super().__init__(title="Settings")
        self.set_name("n9-settings")
        self.stack = Gtk.Stack(); self.history = ["main"]
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.head = Gtk.Box(spacing=6)
        self.back = Gtk.Button(label="‹"); self.back.get_style_context().add_class("navbtn")
        self.back.connect("clicked", lambda *_: self.go_back())
        self.title = label("Settings", "title")
        self.head.pack_start(self.back, False, False, 4); self.head.pack_start(self.title, True, True, 0)
        box.pack_start(self.head, False, False, 0); box.pack_start(self.stack, True, True, 0)
        self.add(box)
        self.pages = {}
        self.build_main()

    def start(self):
        self.show_all(); self.back.hide()

    # -- navigation
    def page(self, name, title, content):
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(content); sw.show_all()
        old = self.stack.get_child_by_name(name)
        if old:
            self.stack.remove(old)
        self.stack.add_named(sw, name); self.pages[name] = title

    def goto(self, name, push=True):
        if push and name != self.history[-1]:
            self.history.append(name)
        self.stack.set_visible_child_name(name)
        self.title.set_text(self.pages.get(name, "Settings"))
        self.back.set_visible(name != "main")

    def on_back(self):
        """Shell nav-bar back: step back a page, or close from the top page."""
        if len(self.history) > 1:
            self.go_back()
        else:
            self.destroy()
        return True

    def go_back(self):
        if len(self.history) > 1:
            self.history.pop()
        self.goto(self.history[-1], push=False)

    def vbox(self):
        return Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

    # -- main
    def build_main(self):
        v = self.vbox()
        ssid = run("iwgetid", "-r").strip()
        bat = rd(glob.glob("/sys/class/power_supply/*/capacity")[0]) if glob.glob("/sys/class/power_supply/*/capacity") else "?"
        items = [("Wi-Fi", ssid or "Not connected", self.open_wifi),
                 ("Display", "Brightness, rotation", self.open_display),
                 ("Wallpaper", self.wall_name(), self.open_wallpaper),
                 ("Sound", "Volume", self.open_sound),
                 ("Battery", bat + "%", self.open_battery),
                 ("Storage and memory", self.mem_summary(), self.open_storage),
                 ("Apps", "Installed apps", self.open_apps),
                 ("About phone", "Nokia N9 · Linux " + os.uname().release, self.open_about)]
        for t, s, cb in items:
            v.pack_start(row(t, s, cb), False, False, 0)
        self.page("main", "Settings", v)
        self.goto("main", push=False)

    def mem_summary(self):
        m = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if ":" in l}
        used = (m["MemTotal"] - m["MemAvailable"]) // 1024
        return "%d / %d MB RAM" % (used, m["MemTotal"] // 1024)

    # -- wifi
    def open_wifi(self):
        self.wifi_box = self.vbox()
        self.page("wifi", "Wi-Fi", self.wifi_box)
        self.goto("wifi")
        self.wifi_refresh()

    def wifi_refresh(self):
        for c in self.wifi_box.get_children():
            self.wifi_box.remove(c)
        cur = run("iwgetid", "-r").strip()
        sw = Gtk.Switch(); sw.set_active(bool(cur) or rd("/sys/class/net/wlan0/operstate") != "down")
        sw.connect("state-set", lambda s, st: (ctl("wifi", "on" if st else "off"), False)[1])
        self.wifi_box.pack_start(row("Wi-Fi", "On" if sw.get_active() else "Off", widget=sw), False, False, 0)
        self.wifi_box.pack_start(label("Scanning…", "sub"), False, False, 14)
        self.wifi_box.show_all()
        # show the last scan at once, then refresh in the background
        self.wifi_list(ctl("wifi-results"))
        bg(lambda: ctl("wifi-scan", t=25), self.wifi_list)

    def wifi_list(self, out):
        for c in self.wifi_box.get_children()[1:]:
            self.wifi_box.remove(c)
        cur = run("iwgetid", "-r").strip()
        seen = {}
        for ln in out.splitlines():
            p = ln.split("\t")
            if len(p) >= 5 and p[4]:
                sig = int(p[2]); 
                if p[4] not in seen or sig > seen[p[4]][0]:
                    seen[p[4]] = (sig, "WPA" in p[3] or "WEP" in p[3])
        for name, (sig, sec) in sorted(seen.items(), key=lambda kv: -kv[1][0]):
            sub = ("Connected · " if name == cur else "") + ("Secured" if sec else "Open")
            self.wifi_box.pack_start(row(name, sub, lambda n=name, s=sec: self.wifi_connect(n, s)), False, False, 0)
        if not seen:
            self.wifi_box.pack_start(label("No networks found", "sub"), False, False, 14)
        known = Gtk.Button(label="Rescan"); known.get_style_context().add_class("pill"); known.get_style_context().add_class("dim")
        known.connect("clicked", lambda *_: self.wifi_refresh())
        self.wifi_box.pack_start(known, False, False, 14)
        self.wifi_box.show_all()

    def wifi_connect(self, name, secured):
        d = Gtk.Dialog(title=name, transient_for=self, modal=True)
        a = d.get_content_area(); a.set_spacing(10); a.set_border_width(14)
        a.add(label("Connect to " + name, "title"))
        e = Gtk.Entry(); e.set_visibility(False); e.set_placeholder_text("Password")
        if secured:
            a.add(e)
        d.add_button("Cancel", 0); d.add_button("Connect", 1); a.show_all()
        if d.run() == 1:
            ctl("wifi-connect", name, e.get_text() if secured else "")
            GLib.timeout_add_seconds(6, lambda: (self.wifi_refresh(), False)[1])
        d.destroy()

    # -- display
    def open_display(self):
        v = self.vbox()
        bl = (glob.glob("/sys/class/backlight/*") or [None])[0]
        cur = int(rd(bl + "/brightness", "128")) if bl else 128
        v.pack_start(label("Brightness", None), False, False, 14)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 255, 1); sc.set_value(max(cur, 5)); sc.set_draw_value(False)
        self._t = None

        def ch(s):
            if self._t:
                GLib.source_remove(self._t)
            self._t = GLib.timeout_add(200, lambda: (bg(lambda: ctl("brightness", str(int(s.get_value())))), False)[1])
        sc.connect("value-changed", ch)
        v.pack_start(sc, False, False, 6)
        sw = Gtk.Switch(); sw.set_active(not os.path.exists("/var/lib/n9/rotation-lock"))
        sw.connect("state-set", lambda s, st: (bg(lambda: ctl("rotlock", "off" if st else "on")), False)[1])
        v.pack_start(row("Auto-rotate", "Turn the screen with the phone", widget=sw), False, False, 10)
        self.page("display", "Display", v); self.goto("display")

    # -- wallpaper
    def wall_name(self):
        try:
            import sys
            sys.path.insert(0, "/usr/local/lib/n9")
            import n9_theme
            return n9_theme.current()
        except Exception:
            return "Midnight"

    def open_wallpaper(self):
        import sys
        sys.path.insert(0, "/usr/local/lib/n9")
        import n9_theme
        v = self.vbox()
        cur = n9_theme.current()
        for name in n9_theme.WALLS:
            b = Gtk.Button(); b.get_style_context().add_class("row"); b.set_relief(Gtk.ReliefStyle.NONE)
            h = Gtk.Box(spacing=12)
            sw = Gtk.Box(); sw.set_size_request(48, 72)
            sw.get_style_context().add_class("swatch-" + name.split()[0].lower())
            h.pack_start(sw, False, False, 0)
            h.pack_start(label(name + ("  ✓" if name == cur else "")), True, True, 0)
            b.add(h)
            b.connect("clicked", lambda _b, n=name: (n9_theme.apply(n, save=True), self.build_main(), self.open_wallpaper()))
            v.pack_start(b, False, False, 0)
        self.page("wallpaper", "Wallpaper", v); self.goto("wallpaper")

    # -- sound
    def open_sound(self):
        v = self.vbox()
        v.pack_start(label("Volume"), False, False, 14)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); sc.set_draw_value(False)
        out = run("pactl", "get-sink-volume", "@DEFAULT_SINK@")
        try:
            sc.set_value(int(out.split("/")[1].strip().rstrip("%")))
        except Exception:
            sc.set_value(50)
        self._tv = None

        def ch(s):
            if self._tv:
                GLib.source_remove(self._tv)
            self._tv = GLib.timeout_add(150, lambda: (bg(lambda: run("pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % s.get_value())), False)[1])
        sc.connect("value-changed", ch)
        v.pack_start(sc, False, False, 6)
        self.page("sound", "Sound", v); self.goto("sound")

    # -- battery
    def open_battery(self):
        v = self.vbox()
        for p in glob.glob("/sys/class/power_supply/*"):
            if rd(p + "/type") == "Battery":
                v.pack_start(row("Charge", rd(p + "/capacity") + "% · " + rd(p + "/status")), False, False, 0)
                mv = rd(p + "/voltage_now")
                if mv.isdigit():
                    v.pack_start(row("Voltage", "%.2f V" % (int(mv) / 1e6)), False, False, 0)
                t = rd(p + "/temp")
                if t.lstrip("-").isdigit():
                    v.pack_start(row("Temperature", "%.1f °C" % (int(t) / 10)), False, False, 0)
        self.page("battery", "Battery", v); self.goto("battery")

    # -- storage
    def open_storage(self):
        v = self.vbox()
        for path, name in (("/", "System"), ("/mnt/mydocs", "MyDocs")):
            if os.path.exists(path):
                u = shutil.disk_usage(path)
                pb = Gtk.ProgressBar(); pb.set_fraction(u.used / u.total)
                v.pack_start(row(name, "%.1f GB free of %.1f GB" % (u.free / 1e9, u.total / 1e9)), False, False, 0)
                v.pack_start(pb, False, False, 8)
        v.pack_start(row("Memory", self.mem_summary()), False, False, 0)
        self.page("storage", "Storage and memory", v); self.goto("storage")

    # -- apps
    def open_apps(self):
        v = self.vbox()
        v.pack_start(label("Loading…", "sub"), False, False, 14)
        self.page("apps", "Apps", v); self.goto("apps")

        def load():
            return sorted(l.split("\t")[0] for l in run("dpkg-query", "-W", "-f=${Package}\t${Installed-Size}\n", t=20).splitlines())

        def show(pk):
            for c in v.get_children():
                v.remove(c)
            v.pack_start(label("%d packages installed" % len(pk), "sub"), False, False, 14)
            v.pack_start(label("Use Store to add or remove apps.", "sub"), False, False, 0)
            v.show_all()
        bg(load, show)

    # -- about
    def open_about(self):
        v = self.vbox()
        u = os.uname()
        for t, s in (("Device", "Nokia N9 (RM-696)"), ("Kernel", u.release),
                     ("OS", "Leste Linux (Devuan)"), ("CPU", "OMAP3630 Cortex-A8"),
                     ("GPU", "PowerVR SGX530"), ("Hostname", u.nodename)):
            v.pack_start(row(t, s), False, False, 0)
        self.page("about", "About phone", v); self.goto("about")


def main():
    css = Gtk.CssProvider(); css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w = Settings(); w.start(); w.connect("destroy", Gtk.main_quit); Gtk.main()


if __name__ == "__main__":
    main()
