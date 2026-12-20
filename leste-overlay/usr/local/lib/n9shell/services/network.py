"""Wi-Fi state from rtnetlink events (link/address changes); signal is read on demand, never on a timer."""
import os, subprocess
from .base import Service
from .uevent import LinkWatch


def _rd(p, d=""):
    try:
        return open(p).read().strip()
    except OSError:
        return d


def signal_quality(proc="/proc/net/wireless", iface="wlan0"):
    """Link quality 0-100 from /proc/net/wireless, or None."""
    try:
        with open(proc) as f:
            lines = f.read().splitlines()[2:]
        for line in lines:
            name, rest = line.split(":", 1)
            if name.strip() == iface:
                return int(float(rest.split()[1]))
    except (OSError, ValueError, IndexError):
        pass
    return None


class Network(Service):
    ssid = ""
    connected = False
    enabled = True

    def __init__(self, iface="wlan0", sysroot="/sys/class/net"):
        super().__init__()
        self.iface, self.sysroot = iface, sysroot
        self.watch = LinkWatch(lambda: (self.refresh(), self.emit_soon(300)))
        self.refresh()

    def refresh(self):
        oper = _rd("%s/%s/operstate" % (self.sysroot, self.iface), "down")
        self.enabled = oper != "down" or os.path.exists("%s/%s" % (self.sysroot, self.iface))
        try:
            ssid = subprocess.run(["iwgetid", "-r", self.iface], capture_output=True, text=True, timeout=3).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            ssid = ""
        self.ssid, self.connected = ssid, bool(ssid) and oper in ("up", "unknown", "dormant")

    def quality(self):
        return signal_quality(iface=self.iface) if self.connected else None
