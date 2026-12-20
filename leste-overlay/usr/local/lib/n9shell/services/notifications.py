"""org.freedesktop.Notifications server on the session bus (Gio, no dbus-python)."""
import time
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
from .base import Service

XML = """
<node>
 <interface name="org.freedesktop.Notifications">
  <method name="GetCapabilities"><arg direction="out" type="as"/></method>
  <method name="Notify">
   <arg direction="in" type="s"/><arg direction="in" type="u"/><arg direction="in" type="s"/>
   <arg direction="in" type="s"/><arg direction="in" type="s"/><arg direction="in" type="as"/>
   <arg direction="in" type="a{sv}"/><arg direction="in" type="i"/><arg direction="out" type="u"/>
  </method>
  <method name="CloseNotification"><arg direction="in" type="u"/></method>
  <method name="GetServerInformation">
   <arg direction="out" type="s"/><arg direction="out" type="s"/><arg direction="out" type="s"/><arg direction="out" type="s"/>
  </method>
  <signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
 </interface>
</node>"""


class Notifications(Service):
    """`items` is newest-first; each item: dict(id, app, summary, body, t). `new` is the latest arrival."""

    def __init__(self, bus_type=Gio.BusType.SESSION, limit=30):
        super().__init__()
        self.items, self.new, self.limit, self._next, self._conn = [], None, limit, 1, None
        self.owned = False
        self._owner = Gio.bus_own_name(bus_type, "org.freedesktop.Notifications",
                                       Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                                       self._acquired, self._name_acquired, self._name_lost)

    def _acquired(self, conn, name):
        self._conn = conn
        info = Gio.DBusNodeInfo.new_for_xml(XML)
        conn.register_object("/org/freedesktop/Notifications", info.interfaces[0], self._call, None, None)

    def _name_acquired(self, *_):
        self.owned = True

    def _name_lost(self, *_):
        self.owned = False

    def _call(self, conn, sender, path, iface, method, params, inv):
        if method == "GetCapabilities":
            inv.return_value(GLib.Variant("(as)", (["body", "persistence"],)))
        elif method == "GetServerInformation":
            inv.return_value(GLib.Variant("(ssss)", ("n9shell", "n9", "0.2", "1.2")))
        elif method == "Notify":
            app, rid, _icon, summary, body = params.unpack()[:5]
            inv.return_value(GLib.Variant("(u)", (self.add(rid, app, summary, body),)))
        elif method == "CloseNotification":
            self.remove(params.unpack()[0]); inv.return_value(None)

    def add(self, rid, app, summary, body):
        nid = rid or self._next
        if not rid:
            self._next += 1
        self.items = [i for i in self.items if i["id"] != nid]
        self.new = dict(id=nid, app=app, summary=summary, body=body, t=time.time())
        self.items.insert(0, self.new)
        del self.items[self.limit:]
        self.emit()
        return nid

    def remove(self, nid):
        self.items = [i for i in self.items if i["id"] != nid]
        self.new = None
        if self._conn:
            self._conn.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications",
                                   "NotificationClosed", GLib.Variant("(uu)", (nid, 3)))
        self.emit()

    def clear(self):
        for i in list(self.items):
            self.remove(i["id"])
