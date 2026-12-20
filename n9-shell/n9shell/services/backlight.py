"""Backlight through sysfs. Read on demand (there is no change event); writes go through the n9-ctl helper."""
import glob, subprocess


class Backlight:
    def __init__(self, root="/sys/class/backlight"):
        found = sorted(glob.glob(root + "/*"))
        self.path = found[0] if found else None

    def _rd(self, name, default=0):
        try:
            return int(open("%s/%s" % (self.path, name)).read())
        except (OSError, ValueError, TypeError):
            return default

    @property
    def max(self):
        return self._rd("max_brightness", 255)

    @property
    def value(self):
        return self._rd("brightness", 128)

    def set(self, value):
        """Asynchronous: sudo + n9-ctl write the sysfs file and remember the level for wake-up."""
        value = max(5, min(255, int(value)))
        subprocess.Popen(["sudo", "-n", "/usr/local/sbin/n9-ctl", "brightness", str(value)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
