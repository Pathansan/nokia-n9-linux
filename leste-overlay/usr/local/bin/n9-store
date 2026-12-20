#!/usr/bin/python3
"""n9-store: simple app store over apt for the N9 phone shell (GTK3)."""
import subprocess, threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = open("/usr/local/share/n9/theme.css", "rb").read()
FEATURED = [("vlc", "Video and music player"), ("firefox-esr", "Full web browser"),
            ("chromium", "Chromium web browser"), ("mgba-sdl", "Game Boy Advance emulator"),
            ("fceux", "NES emulator"), ("supertux", "2D platform game"),
            ("pingus", "Lemmings-style puzzle game"), ("frozen-bubble", "Bubble shooter game"),
            ("gnome-calculator", "Calculator"), ("evince", "PDF reader"),
            ("geany", "Text editor"), ("audacious", "Music player"),
            ("ristretto", "Image viewer"), ("gnome-mines", "Minesweeper"),
            ("gnome-sudoku", "Sudoku"), ("xchat", "IRC chat")]


def run(*a, t=60):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=t)
    except Exception:
        return subprocess.CompletedProcess(a, 1, "", "")


def ctl(*a, t=900):
    return run("sudo", "-n", "/usr/local/sbin/n9-ctl", *a, t=t)


def installed_set(pkgs):
    """One dpkg-query for all packages (spawning one per card froze the UI)."""
    out = run("dpkg-query", "-W", "-f=${Package} ${Status}\n", *pkgs, t=20).stdout
    return {l.split()[0] for l in out.splitlines() if " install ok installed" in l}


def label(t, cls=None):
    l = Gtk.Label(label=t, xalign=0.0)
    if cls:
        l.get_style_context().add_class(cls)
    l.set_line_wrap(True); l.set_ellipsize(3)
    return l


class Store(Gtk.Window):
    def __init__(self):
        super().__init__(title="Store")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        v.pack_start(label("Store", "title"), False, False, 0)
        self.entry = Gtk.Entry(); self.entry.set_placeholder_text("Search apps")
        self.entry.connect("activate", self.on_search)
        eb = Gtk.Box(); eb.set_border_width(10); eb.pack_start(self.entry, True, True, 0)
        v.pack_start(eb, False, False, 0)
        self.status = label("", "sub")
        v.pack_start(self.status, False, False, 8)
        self.lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.add(self.lst)
        v.pack_start(sw, True, True, 0)
        self.add(v)
        self.show_list([(p, d) for p, d in FEATURED], "Featured")

    def start(self):
        self.show_all()

    def on_back(self):
        if self.entry.get_text():
            self.entry.set_text(""); self.show_list(FEATURED, "Featured")
        else:
            self.destroy()
        return True

    def clear(self):
        for c in self.lst.get_children():
            self.lst.remove(c)

    def show_list(self, items, heading):
        self.clear(); self.status.set_text(heading)
        self.buttons = {}
        for pkg, desc in items:
            self.lst.pack_start(self.card(pkg, desc), False, False, 0)
        self.lst.show_all()
        names = [p for p, _ in items]

        def work():
            have = installed_set(names)
            GLib.idle_add(lambda: (self.apply_state(have), False)[1])
        threading.Thread(target=work, daemon=True).start()

    def apply_state(self, have):
        for pkg, b in self.buttons.items():
            self.paint(b, pkg in have)

    def card(self, pkg, desc):
        h = Gtk.Box(spacing=10); h.set_border_width(12)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        v.pack_start(label(pkg), False, False, 0); v.pack_start(label(desc, "sub"), False, False, 0)
        h.pack_start(v, True, True, 0)
        b = Gtk.Button(label="Install"); b.get_style_context().add_class("pill")
        h.pack_end(b, False, False, 0)
        self.buttons[pkg] = b
        b.connect("clicked", lambda *_: self.act(b, pkg))
        return h

    def paint(self, b, inst):
        b.set_label("Remove" if inst else "Install")
        ctx = b.get_style_context()
        (ctx.add_class if inst else ctx.remove_class)("dim")
        b.set_sensitive(True)

    def set_button(self, b, pkg):
        threading.Thread(target=lambda: GLib.idle_add(self.paint, b, pkg in installed_set([pkg])), daemon=True).start()

    def act(self, b, pkg):
        rem = b.get_label() == "Remove"
        b.set_label("Removing…" if rem else "Installing…"); b.set_sensitive(False)

        def work():
            r = ctl("apt-remove" if rem else "apt-install", pkg)
            GLib.idle_add(lambda: (self.set_button(b, pkg), self.status.set_text(
                ("Done: " if r.returncode == 0 else "Failed: ") + pkg), False)[2])
        threading.Thread(target=work, daemon=True).start()

    def on_search(self, e):
        q = e.get_text().strip()
        if not q:
            return self.show_list(FEATURED, "Featured")
        self.status.set_text("Searching…")

        def work():
            out = run("apt-cache", "search", "--names-only", q, t=30).stdout.splitlines()[:40]
            items = [tuple(l.split(" - ", 1)) if " - " in l else (l, "") for l in out]
            GLib.idle_add(lambda: (self.show_list(items, "%d results" % len(items)), False)[1])
        threading.Thread(target=work, daemon=True).start()


def main():
    css = Gtk.CssProvider(); css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w = Store(); w.start(); w.connect("destroy", Gtk.main_quit); Gtk.main()


if __name__ == "__main__":
    main()
