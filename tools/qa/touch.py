#!/usr/bin/env python3
"""Inject touches into the N9's real touchscreen device (same path as a finger). Run as root on the phone.
usage: n9-touch.py tap X Y | dtap X Y | swipe X1 Y1 X2 Y2 [ms] | hold X Y ms | sleep S ...   (several actions in a row)"""
import fcntl, os, struct, sys, time
DEV = "/dev/input/event0"
fd = os.open(DEV, os.O_RDWR)
def absinfo(code):
    b = bytearray(24); fcntl.ioctl(fd, 0x80184540 + code, b); return struct.unpack("6i", b)
MX, MY = absinfo(0x35)[2], absinfo(0x36)[2]
W, H = 480, 854
tid = [int(time.time()) % 30000]
def ev(*e):
    os.write(fd, b"".join(struct.pack("<iiHHi", 0, 0, t, c, v) for t, c, v in e) + struct.pack("<iiHHi", 0, 0, 0, 0, 0))
def pos(x, y):
    X, Y = int(x * (MX + 1) / W), int(y * (MY + 1) / H)
    return [(3, 0x35, X), (3, 0x36, Y), (3, 0, X), (3, 1, Y)]
def down(x, y):
    tid[0] += 1; ev((3, 0x2f, 0), (3, 0x39, tid[0]), *pos(x, y), (3, 0x3a, 60), (1, 0x14a, 1))
def up(): ev((3, 0x2f, 0), (3, 0x39, -1), (1, 0x14a, 0))
def tap(x, y): down(x, y); time.sleep(0.07); up()
a = sys.argv[1:]
while a:
    k = a.pop(0)
    if k == "tap": tap(float(a.pop(0)), float(a.pop(0)))
    elif k == "dtap": x, y = float(a.pop(0)), float(a.pop(0)); tap(x, y); time.sleep(0.15); tap(x, y)
    elif k == "hold": x, y, ms = (float(a.pop(0)) for _ in range(3)); down(x, y); time.sleep(ms / 1000); up()
    elif k == "sleep": time.sleep(float(a.pop(0)))
    elif k == "swipe":
        x1, y1, x2, y2 = (float(a.pop(0)) for _ in range(4))
        ms = float(a.pop(0)) if a and a[0].replace(".", "").isdigit() else 250
        n = max(4, int(ms / 12)); down(x1, y1)
        for i in range(1, n + 1):
            time.sleep(ms / 1000 / n); f = i / n; ev((3, 0x2f, 0), *pos(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f))
        up()
    else: sys.exit(__doc__)
