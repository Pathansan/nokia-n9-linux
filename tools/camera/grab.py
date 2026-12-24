#!/usr/bin/python3
# grab.py SECONDS OUT [ROT]: run n9-cam's preview, count frames, keep the last whole one
import subprocess, struct, sys, time
p = subprocess.Popen(["n9-cam", "preview", sys.argv[3] if len(sys.argv) > 3 else "0"], stdout=subprocess.PIPE, stdin=subprocess.PIPE, bufsize=0)
t0 = time.time(); n = 0; last = None; first = None
def rd(k):
    b = bytearray(k); m = memoryview(b); i = 0
    while i < k:
        r = p.stdout.readinto(m[i:])
        if not r: return None
        i += r
    return b
while time.time() - t0 < float(sys.argv[1]):
    h = rd(16)
    if not h: break
    _, w, hh, bpp = struct.unpack("<4sIII", h); d = rd(w * hh * bpp)
    if d is None: break
    first = first or time.time(); n += 1; last = (h, d)
if last: open(sys.argv[2], "wb").write(last[0] + last[1])
p.terminate(); p.stdout.close(); p.wait()
print("first frame %.2f s, %d frames, %.1f/s" % (first - t0, n, (n - 1) / (time.time() - first)) if last else "nothing")
