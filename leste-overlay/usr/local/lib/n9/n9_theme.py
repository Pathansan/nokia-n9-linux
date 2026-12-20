"""Wallpaper choices for the N9 shell. The choice is stored in ~/.config/n9/wallpaper and applied as extra CSS."""
import os
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

CONF = os.path.expanduser("~/.config/n9/wallpaper")
WALLS = {
    "Midnight": "linear-gradient(to bottom, #0a1628 0%, #05080f 45%, #000000 70%, #101a00 100%)",
    "Aurora":   "linear-gradient(to bottom, #0b2a3a 0%, #0a1f2e 35%, #05070d 70%, #1c2b00 100%)",
    "Dusk":     "linear-gradient(to bottom, #2a1034 0%, #14081c 45%, #05030a 75%, #261000 100%)",
    "Forest":   "linear-gradient(to bottom, #0c2a1a 0%, #071810 50%, #020805 100%)",
    "Plain black": "linear-gradient(to bottom, #000000, #000000)",
}
_provider = None


def current():
    try:
        n = open(CONF).read().strip()
        return n if n in WALLS else "Midnight"
    except OSError:
        return "Midnight"


def apply(name=None, save=False):
    """Apply a wallpaper to the running process (home screen + lock backdrop)."""
    global _provider
    name = name or current()
    css = ".wall { background-image: %s; }\n" % WALLS[name]
    for n, g in WALLS.items():                      # previews for the Settings picker
        css += ".swatch-%s { background-image: %s; border-radius: 10px; }\n" % (n.split()[0].lower(), g)
    css = css.encode()
    if _provider is None:
        _provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), _provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _provider.load_from_data(css)
    if save:
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        open(CONF, "w").write(name)
