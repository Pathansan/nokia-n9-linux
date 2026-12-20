"""Lock screen: clock, recent notifications, swipe up to reveal a PIN pad. PIN is stored salted+hashed (scrypt)."""
import hashlib, hmac, os, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from .gestures import SwipeArea

PIN_FILE = os.path.expanduser("~/.config/n9/pin")
MAX_TRIES, LOCKOUT_S = 5, 30


def _hash(pin, salt):
    return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 12, r=8, p=1).hex()


def set_pin(pin, path=None):
    path = path or PIN_FILE
    if not pin:
        try: os.remove(path)
        except OSError: pass
        return
    salt = os.urandom(16)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(salt.hex() + ":" + _hash(pin, salt))


def has_pin(path=None):
    return os.path.exists(path or PIN_FILE)


def check_pin(pin, path=None):
    try:
        salt, h = open(path or PIN_FILE).read().strip().split(":")
    except (OSError, ValueError):
        return True                      # no PIN configured
    return hmac.compare_digest(_hash(pin, bytes.fromhex(salt)), h)


class PinPad(Gtk.Box):
    def __init__(self, on_ok, path=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.on_ok, self.path, self.pin, self.fails, self.locked_until = on_ok, path, "", 0, 0
        self.dots = Gtk.Label(); self.dots.get_style_context().add_class("title"); self.pack_start(self.dots, False, False, 8)
        grid = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True, row_homogeneous=True)
        keys = "123456789⌫0✓"
        for i, k in enumerate(keys):
            b = Gtk.Button(label=k); b.set_size_request(-1, 64); b.set_can_focus(False)
            b.connect("clicked", lambda _b, k=k: self.key(k)); grid.attach(b, i % 3, i // 3, 1, 1)
        self.pack_start(grid, False, False, 0); self._draw()

    def _draw(self, msg=None):
        self.dots.set_text(msg or ("●" * len(self.pin) or "Enter PIN"))

    def key(self, k, now=None):
        now = now or time.time()
        if now < self.locked_until:
            self._draw("Try again in %ds" % int(self.locked_until - now)); return
        if k == "⌫": self.pin = self.pin[:-1]
        elif k == "✓": return self.submit(now)
        elif len(self.pin) < 8: self.pin += k
        self._draw()

    def submit(self, now):
        ok = check_pin(self.pin, self.path); self.pin = ""
        if ok:
            self.fails = 0; self._draw(); self.on_ok(); return True
        self.fails += 1
        if self.fails >= MAX_TRIES:
            self.fails = 0; self.locked_until = now + LOCKOUT_S
        self._draw("Wrong PIN"); return False


class LockScreen(Gtk.Stack):
    def __init__(self, notifications, on_unlock, path=None):
        super().__init__()
        self.notifs, self.on_unlock, self.path = notifications, on_unlock, path
        face = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); face.get_style_context().add_class("wall")
        self.clock = Gtk.Label(); self.clock.get_style_context().add_class("clock"); self.date = Gtk.Label()
        self.list = Gtk.Label(xalign=0, wrap=True)
        hint = Gtk.Label(label="Swipe up to unlock"); hint.get_style_context().add_class("dim")
        face.pack_start(self.clock, False, False, 40); face.pack_start(self.date, False, False, 0)
        face.pack_start(self.list, False, False, 30); face.pack_end(hint, False, False, 24)
        self.add_named(SwipeArea(self._swipe, face), "face")
        self.add_named(PinPad(self._unlock, path), "pad")
        notifications.connect(lambda *_: self.refresh()); self.refresh()

    def refresh(self):
        self.clock.set_text(time.strftime("%H:%M")); self.date.set_text(time.strftime("%A, %d %B"))
        self.list.set_text("\n".join("%s: %s" % (n["app"] or "", n["summary"]) for n in self.notifs.items[:3]))

    def lock(self):
        self.refresh(); self.set_visible_child_name("face")

    def _swipe(self, d, *_):
        if d == "up":
            if has_pin(self.path): self.set_visible_child_name("pad")
            else: self._unlock()

    def _unlock(self):
        self.on_unlock(); self.set_visible_child_name("face")
