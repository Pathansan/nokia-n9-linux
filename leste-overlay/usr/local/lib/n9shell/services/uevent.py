"""Kernel uevent / rtnetlink listeners through GLib IO watches (no polling)."""
import os, socket, struct
from gi.repository import GLib

NETLINK_ROUTE, NETLINK_KOBJECT_UEVENT = 0, 15
RTMGRP_LINK, RTMGRP_IPV4_IFADDR = 0x1, 0x10


def parse_uevent(data):
    """Return dict of KEY=VALUE pairs from a kernel uevent datagram (b'add@/path\\0KEY=VAL\\0...')."""
    out = {}
    for part in data.split(b"\0")[1:]:
        if b"=" in part:
            k, v = part.split(b"=", 1)
            out[k.decode(errors="replace")] = v.decode(errors="replace")
    return out


class UeventWatch:
    """Calls fn(dict) for each kernel uevent whose SUBSYSTEM is in `subsystems`."""

    def __init__(self, subsystems, fn):
        self.subsystems, self.fn = set(subsystems), fn
        self.sock = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, NETLINK_KOBJECT_UEVENT)
        self.sock.bind((0, 1))                       # group 1 = kernel events
        self.sock.setblocking(False)
        self.src = GLib.io_add_watch(self.sock.fileno(), GLib.IO_IN, self._ready)

    def _ready(self, *_):
        try:
            while True:
                data = self.sock.recv(8192)
                ev = parse_uevent(data)
                if ev.get("SUBSYSTEM") in self.subsystems:
                    self.fn(ev)
        except BlockingIOError:
            pass
        return True

    def close(self):
        GLib.source_remove(self.src); self.sock.close()


class LinkWatch:
    """Calls fn() when a network link or IPv4 address changes (rtnetlink)."""

    def __init__(self, fn):
        self.fn = fn
        self.sock = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, NETLINK_ROUTE)
        self.sock.bind((os.getpid(), RTMGRP_LINK | RTMGRP_IPV4_IFADDR))
        self.sock.setblocking(False)
        self.src = GLib.io_add_watch(self.sock.fileno(), GLib.IO_IN, self._ready)

    def _ready(self, *_):
        try:
            while self.sock.recv(8192):
                pass
        except BlockingIOError:
            pass
        self.fn()
        return True

    def close(self):
        GLib.source_remove(self.src); self.sock.close()
