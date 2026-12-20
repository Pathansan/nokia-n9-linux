import os, re, subprocess
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk

BAR_TOP, BAR_BOT = 44, 72
THEME_CSS = os.environ.get("N9_THEME_CSS", "/usr/local/share/n9/theme.css")


def load_css(path=None):
    prov = Gtk.CssProvider()
    prov.load_from_path(path or THEME_CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return prov


def screen_size():
    d = Gdk.Display.get_default()
    m = d.get_monitor(0).get_geometry() if d.get_n_monitors() else None
    return (m.width, m.height) if m else (480, 854)


def set_strut(win, top=0, bottom=0, width=480):
    """Reserve screen edges for a dock window (EWMH struts), so maximised apps stay clear of it."""
    gw = win.get_window()
    if gw is None or not hasattr(gw, "get_xid"):
        return
    xid = gw.get_xid()
    partial = "0,0,%d,%d,0,0,0,0,0,0,0,%d" % (top, bottom, width - 1)
    for prop, val in (("_NET_WM_STRUT_PARTIAL", partial),
                      ("_NET_WM_STRUT", "0,0,%d,%d" % (top, bottom))):
        subprocess.run(["xprop", "-id", str(xid), "-f", prop, "32c", "-set", prop, val],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def icon_image(name, size=26):
    img = Gtk.Image(); img.set_pixel_size(size)
    img.set_from_icon_name(name, Gtk.IconSize.LARGE_TOOLBAR)
    return img
