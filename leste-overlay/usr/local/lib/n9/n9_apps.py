"""Small first-party apps for the N9 shell (GTK3). Each class is a Gtk.Window with start()/on_back()."""
import os, subprocess, time, glob, mimetypes, json
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf


def label(t, cls=None, x=0.0):
    l = Gtk.Label(label=t, xalign=x)
    if cls:
        l.get_style_context().add_class(cls)
    return l


class AppWin(Gtk.Window):
    """Common frame: header with title, scrollable body."""
    TITLE = "App"

    def __init__(self):
        super().__init__(title=self.TITLE)
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.head = label(self.TITLE, "title")
        self.root.pack_start(self.head, False, False, 0)
        self.add(self.root)

    def start(self):
        self.show_all()

    def on_back(self):
        self.destroy()
        return True

    def scroller(self, child):
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(child)
        self.root.pack_start(sw, True, True, 0)
        return sw


# ----------------------------------------------------------------- calculator
class Calculator(AppWin):
    TITLE = "Calculator"

    def __init__(self):
        super().__init__()
        self.expr = ""
        self.disp = label("0", "clock", 1.0); self.disp.set_margin_end(18)
        self.sub = label("", "date", 1.0); self.sub.set_margin_end(18)
        self.root.pack_start(self.disp, False, False, 0); self.root.pack_start(self.sub, False, False, 0)
        g = Gtk.Grid(row_homogeneous=True, column_homogeneous=True, row_spacing=8, column_spacing=8)
        g.set_margin_start(12); g.set_margin_end(12); g.set_margin_bottom(12)
        keys = ["C", "(", ")", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "⌫", "="]
        for i, k in enumerate(keys):
            b = Gtk.Button(label=k); b.set_can_focus(False)
            ctx = b.get_style_context(); ctx.add_class("tile")
            if k in "÷×−+=":
                ctx.add_class("on")
            b.connect("clicked", self.press, k)
            g.attach(b, i % 4, i // 4, 1, 1)
        self.root.pack_start(g, True, True, 0)

    def press(self, _b, k):
        if k == "C":
            self.expr = ""
        elif k == "⌫":
            self.expr = self.expr[:-1]
        elif k == "=":
            r = self.evaluate(self.expr)
            if r is not None:
                self.sub.set_text(self.expr); self.expr = r
        else:
            self.expr += k
        self.disp.set_text(self.expr or "0")

    @staticmethod
    def evaluate(e):
        e = e.replace("÷", "/").replace("×", "*").replace("−", "-")
        if not e or any(c not in "0123456789+-*/.() " for c in e):
            return None
        try:
            v = eval(compile(e, "<calc>", "eval"), {"__builtins__": {}}, {})   # chars whitelisted above
            return ("%.10g" % v)
        except Exception:
            return None


# ------------------------------------------------------------------ notes
NOTES = os.path.expanduser("~/.local/share/n9/notes.json")


class Notes(AppWin):
    TITLE = "Notes"

    def __init__(self):
        super().__init__()
        try:
            self.notes = json.load(open(NOTES))
        except Exception:
            self.notes = []
        self.cur = None
        self.listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sw = self.scroller(self.listbox)
        self.new = Gtk.Button(label="New note"); self.new.get_style_context().add_class("pill")
        self.new.set_margin_start(16); self.new.set_margin_end(16); self.new.set_margin_bottom(10)
        self.new.connect("clicked", lambda *_: self.edit(None))
        self.root.pack_start(self.new, False, False, 0)
        self.tv = Gtk.TextView(); self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.tv.set_left_margin(16); self.tv.set_right_margin(16); self.tv.set_top_margin(10)
        self.esw = Gtk.ScrolledWindow(); self.esw.add(self.tv)
        self.root.pack_start(self.esw, True, True, 0)
        self.refresh()

    def refresh(self):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        for i, n in enumerate(self.notes):
            b = Gtk.Button(); b.get_style_context().add_class("row"); b.set_relief(Gtk.ReliefStyle.NONE)
            first = (n.strip().splitlines() or ["(empty)"])[0][:40]
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            v.pack_start(label(first), False, False, 0)
            b.add(v); b.connect("clicked", lambda _b, i=i: self.edit(i))
            self.listbox.pack_start(b, False, False, 0)
        if not self.notes:
            self.listbox.pack_start(label("No notes yet", "sub"), False, False, 16)
        self.listbox.show_all()
        self.sw.show(); self.new.show(); self.esw.hide(); self.cur = None

    def edit(self, i):
        self.cur = i
        self.tv.get_buffer().set_text("" if i is None else self.notes[i])
        self.sw.hide(); self.new.hide(); self.esw.show_all(); self.tv.grab_focus()

    def save(self):
        buf = self.tv.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if text.strip():
            if self.cur is None:
                self.notes.insert(0, text)
            else:
                self.notes[self.cur] = text
        elif self.cur is not None:
            del self.notes[self.cur]
        os.makedirs(os.path.dirname(NOTES), exist_ok=True)
        json.dump(self.notes, open(NOTES, "w"))

    def on_back(self):
        if self.esw.get_visible():
            self.save(); self.refresh()
        else:
            self.destroy()
        return True


# ------------------------------------------------------------------- files
class Files(AppWin):
    TITLE = "Files"

    def __init__(self):
        super().__init__()
        self.path = "/mnt/mydocs" if os.path.isdir("/mnt/mydocs") else os.path.expanduser("~")
        self.root_path = self.path
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.scroller(self.box)
        self.list()

    def list(self):
        self.head.set_text(os.path.basename(self.path.rstrip("/")) or "/")
        for c in self.box.get_children():
            self.box.remove(c)
        try:
            names = sorted(os.listdir(self.path), key=lambda n: (not os.path.isdir(os.path.join(self.path, n)), n.lower()))
        except OSError:
            names = []
        for n in names:
            if n.startswith("."):
                continue
            full = os.path.join(self.path, n); isd = os.path.isdir(full)
            b = Gtk.Button(); b.get_style_context().add_class("row"); b.set_relief(Gtk.ReliefStyle.NONE)
            h = Gtk.Box(spacing=12)
            h.pack_start(label("📁" if isd else "📄"), False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            v.pack_start(label(n[:38]), False, False, 0)
            if not isd:
                try:
                    v.pack_start(label("%.1f MB" % (os.path.getsize(full) / 1e6), "sub"), False, False, 0)
                except OSError:
                    pass
            h.pack_start(v, True, True, 0); b.add(h)
            b.connect("clicked", lambda _b, f=full: self.open(f))
            self.box.pack_start(b, False, False, 0)
        if not names:
            self.box.pack_start(label("Empty folder", "sub"), False, False, 16)
        self.box.show_all()

    def open(self, full):
        if os.path.isdir(full):
            self.path = full; self.list()
        else:
            subprocess.Popen(["xdg-open", full], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def on_back(self):
        if os.path.realpath(self.path) != os.path.realpath(self.root_path):
            self.path = os.path.dirname(self.path); self.list()
        else:
            self.destroy()
        return True


# ------------------------------------------------------------------- clock
class Clock(AppWin):
    TITLE = "Clock"

    def __init__(self):
        super().__init__()
        self.big = label("00:00:00", "clock", 0.5); self.big.set_margin_top(40)
        self.root.pack_start(self.big, False, False, 0)
        self.mode = "time"; self.t0 = None; self.acc = 0.0; self.timer_end = None
        row = Gtk.Box(spacing=8, homogeneous=True); row.set_margin_start(16); row.set_margin_end(16)
        for name in ("Stopwatch", "Timer 1m", "Timer 5m", "Reset"):
            b = Gtk.Button(label=name); b.get_style_context().add_class("pill"); b.get_style_context().add_class("dim")
            b.connect("clicked", self.on_btn, name); row.pack_start(b, True, True, 0)
        self.root.pack_start(row, False, False, 24)
        self.info = label("", "sub", 0.5); self.root.pack_start(self.info, False, False, 0)
        self.src = GLib.timeout_add(200, self.tick)
        self.connect("destroy", lambda *_: GLib.source_remove(self.src))
        self.tick()

    def on_btn(self, _b, name):
        now = time.time()
        if name == "Stopwatch":
            if self.mode == "sw" and self.t0:
                self.acc += now - self.t0; self.t0 = None
            else:
                self.mode = "sw"; self.t0 = now
            self.info.set_text("Stopwatch")
        elif name.startswith("Timer"):
            self.mode = "timer"; self.timer_end = now + (60 if "1m" in name else 300); self.info.set_text("Timer")
        else:
            self.mode = "time"; self.t0 = None; self.acc = 0.0; self.timer_end = None; self.info.set_text("")

    def tick(self):
        now = time.time()
        if self.mode == "sw":
            t = self.acc + ((now - self.t0) if self.t0 else 0)
            self.big.set_text("%02d:%02d.%d" % (t // 60, t % 60, int(t * 10) % 10))
        elif self.mode == "timer":
            left = max(0, self.timer_end - now)
            self.big.set_text("%02d:%02d" % (left // 60, left % 60))
            if left == 0:
                self.info.set_text("Time's up")
                subprocess.Popen(["sh", "-c", "paplay /usr/share/sounds/freedesktop/stereo/complete.oga 2>/dev/null"])
                self.mode = "time"
        else:
            self.big.set_text(time.strftime("%H:%M:%S"))
        return True


# ------------------------------------------------------------------ gallery
class Gallery(AppWin):
    TITLE = "Gallery"

    def __init__(self):
        super().__init__()
        self.fb = Gtk.FlowBox(); self.fb.set_selection_mode(Gtk.SelectionMode.NONE)
        self.fb.set_min_children_per_line(3); self.fb.set_max_children_per_line(3)
        self.fb.set_homogeneous(True); self.fb.set_row_spacing(4); self.fb.set_column_spacing(4)
        self.sw = self.scroller(self.fb)
        self.view = Gtk.Image(); self.vev = Gtk.EventBox(); self.vev.add(self.view)
        self.root.pack_start(self.vev, True, True, 0)
        self.vev.connect("button-release-event", lambda *a: self.on_back())
        self.files = []
        for d in ("/mnt/mydocs/DCIM", "/mnt/mydocs/Pictures", os.path.expanduser("~/Pictures")):
            for ext in ("jpg", "jpeg", "png", "JPG", "PNG"):
                self.files += glob.glob(d + "/**/*." + ext, recursive=True)
        self.files = sorted(set(self.files))[:120]
        GLib.idle_add(self.load_thumbs, iter(self.files))

    def load_thumbs(self, it):
        try:
            f = next(it)
        except StopIteration:
            if not self.files:
                self.fb.add(label("No photos found", "sub"))
                self.fb.show_all()
            return False
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 150, 150, True)
            b = Gtk.Button(); b.get_style_context().add_class("app")
            b.add(Gtk.Image.new_from_pixbuf(pb)); b.connect("clicked", lambda _b, f=f: self.show_photo(f))
            self.fb.add(b); b.show_all()
        except Exception:
            pass
        return True

    def show_photo(self, f):
        try:
            self.view.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 480, 700, True))
        except Exception:
            return
        self.sw.hide(); self.vev.show_all()

    def start(self):
        self.show_all(); self.vev.hide()

    def on_back(self):
        if self.vev.get_visible():
            self.vev.hide(); self.sw.show()
        else:
            self.destroy()
        return True


# -------------------------------------------------------------------- music
class Music(AppWin):
    TITLE = "Music"

    def __init__(self):
        super().__init__()
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.scroller(self.box)
        self.player = None
        files = []
        for d in ("/mnt/mydocs/Music", "/mnt/mydocs", os.path.expanduser("~/Music")):
            for ext in ("mp3", "ogg", "flac", "m4a", "wav", "opus"):
                files += glob.glob(d + "/**/*." + ext, recursive=True)
        self.files = sorted(set(files))[:300]
        for f in self.files:
            b = Gtk.Button(); b.get_style_context().add_class("row"); b.set_relief(Gtk.ReliefStyle.NONE)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            v.pack_start(label(os.path.splitext(os.path.basename(f))[0][:40]), False, False, 0)
            b.add(v); b.connect("clicked", lambda _b, f=f: self.play(f))
            self.box.pack_start(b, False, False, 0)
        if not self.files:
            self.box.pack_start(label("No music found in MyDocs/Music", "sub"), False, False, 16)
        self.stop = Gtk.Button(label="Stop"); self.stop.get_style_context().add_class("pill")
        self.stop.set_margin_start(16); self.stop.set_margin_end(16); self.stop.set_margin_bottom(10)
        self.stop.connect("clicked", lambda *_: self.halt())
        self.root.pack_start(self.stop, False, False, 0)

    def play(self, f):
        self.halt()
        self.head.set_text("♪ " + os.path.splitext(os.path.basename(f))[0][:24])
        self.player = subprocess.Popen(["mpv", "--no-video", "--really-quiet", f],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def halt(self):
        if self.player and self.player.poll() is None:
            self.player.terminate()
        self.player = None; self.head.set_text(self.TITLE)
