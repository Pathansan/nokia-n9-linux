"""App launcher: search field, scrollable icon grid, 4-app dock. Apps come from .desktop files via Gio."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gio, GLib

DOCK_DEFAULT = ("phone", "messages", "browser", "camera")   # matched against name / id / categories
HIDDEN_IDS = ("debian-", "hildon")


def list_apps(hidden_ids=HIDDEN_IDS):
    apps = []
    for a in Gio.AppInfo.get_all():
        if not a.should_show():
            continue
        if any((a.get_id() or "").lower().startswith(h) for h in hidden_ids):
            continue
        apps.append(a)
    return sorted(apps, key=lambda a: (a.get_display_name() or "").lower())


def filter_apps(apps, query):
    q = query.strip().lower()
    if not q:
        return list(apps)
    def score(a):
        n = (a.get_display_name() or "").lower()
        if n.startswith(q): return 0
        if q in n: return 1
        if q in (a.get_description() or "").lower() or q in " ".join(a.get_keywords() if hasattr(a, "get_keywords") else []).lower(): return 2
        return None
    scored = [(score(a), a) for a in apps]
    return [a for s, a in sorted((x for x in scored if x[0] is not None), key=lambda t: t[0])]


def pick_dock(apps, wanted=DOCK_DEFAULT, n=4):
    chosen = []
    for w in wanted:
        for a in apps:
            hay = ((a.get_id() or "") + " " + (a.get_display_name() or "")).lower()
            if w in hay and a not in chosen:
                chosen.append(a); break
    for a in apps:            # top up so the dock always has n entries
        if len(chosen) >= n: break
        if a not in chosen: chosen.append(a)
    return chosen[:n]


class AppTile(Gtk.Button):
    def __init__(self, app, on_launch, size=48):
        super().__init__(); self.app = app
        self.set_relief(Gtk.ReliefStyle.NONE); self.set_can_focus(False)
        self.get_style_context().add_class("ico")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        img = Gtk.Image(); img.set_pixel_size(size)
        ic = app.get_icon()
        img.set_from_gicon(ic, Gtk.IconSize.DIALOG) if ic else img.set_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
        img.set_pixel_size(size)
        lab = Gtk.Label(label=app.get_display_name()); lab.set_max_width_chars(10)
        lab.set_ellipsize(3)
        box.pack_start(img, False, False, 0); box.pack_start(lab, False, False, 0)
        self.add(box); self.set_size_request(96, 96)
        self.connect("clicked", lambda *_: on_launch(app))


class Launcher(Gtk.Box):
    def __init__(self, on_launch, apps=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.on_launch = on_launch
        self.apps = apps if apps is not None else list_apps()
        self.entry = Gtk.Entry(); self.entry.set_placeholder_text("Search apps")
        self.entry.set_size_request(-1, 52)
        self.entry.set_margin_start(12); self.entry.set_margin_end(12)
        self.entry.connect("changed", lambda e: self.refresh(e.get_text()))
        self.entry.connect("activate", self._first)
        self.flow = Gtk.FlowBox(); self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_homogeneous(True); self.flow.set_min_children_per_line(4); self.flow.set_max_children_per_line(8)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.add(self.flow)
        sw.set_kinetic_scrolling(True)
        self.dock = Gtk.Box(homogeneous=True); self.dock.get_style_context().add_class("dock")
        self.pack_start(self.entry, False, False, 0)
        self.pack_start(sw, True, True, 0)
        self.pack_start(self.dock, False, False, 0)
        for a in pick_dock(self.apps):
            self.dock.pack_start(AppTile(a, self._launch), True, True, 0)
        self.refresh("")

    def refresh(self, query):
        for c in self.flow.get_children():
            self.flow.remove(c)
        self.shown = filter_apps(self.apps, query)
        for a in self.shown:
            self.flow.add(AppTile(a, self._launch))
        self.flow.show_all()

    def _first(self, *_):
        if self.shown:
            self._launch(self.shown[0])

    def _launch(self, app):
        self.entry.set_text("")
        self.on_launch(app)
