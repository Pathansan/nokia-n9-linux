#!/usr/bin/env python3
"""Grab raw RG10 frames from a V4L2 capture node (ARM 32-bit ioctl numbers). usage: n9-cam-grab.py /dev/videoN W H [frames]"""
import fcntl, mmap, os, select, struct, sys, time
dev, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); N = int(sys.argv[4]) if len(sys.argv) > 4 else 1
S_FMT, REQBUFS, QUERYBUF, QBUF, DQBUF, STREAMON, STREAMOFF = 0xc0cc5605, 0xc0145608, 0xc0445609, 0xc044560f, 0xc0445611, 0x40045612, 0x40045613
CAP, MMAP = 1, 1
fd = os.open(dev, os.O_RDWR)
fmt = bytearray(204); struct.pack_into("<IIIIIIII", fmt, 0, CAP, W, H, struct.unpack("<I", b"RG10")[0], 1, 0, 0, 0)
fcntl.ioctl(fd, S_FMT, fmt)
_, w, h, pf, fld, bpl, size = struct.unpack_from("<IIIIIII", fmt, 0)
print("fmt", w, h, bpl, size)
rb = bytearray(20); struct.pack_into("<III", rb, 0, 2, CAP, MMAP); fcntl.ioctl(fd, REQBUFS, rb)
bufs = []
for i in range(2):
    b = bytearray(68); struct.pack_into("<II", b, 0, i, CAP); struct.pack_into("<I", b, 48, MMAP)
    fcntl.ioctl(fd, QUERYBUF, b)
    off, ln = struct.unpack_from("<I", b, 52)[0], struct.unpack_from("<I", b, 56)[0]
    bufs.append(mmap.mmap(fd, ln, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=off))
    fcntl.ioctl(fd, QBUF, b)
fcntl.ioctl(fd, STREAMON, struct.pack("<I", CAP))
def dump_csi2(tag):
    """Read CSI2a receiver registers (OMAP3630 TRM) to see why no frames arrive."""
    try:
        fdm = os.open("/dev/mem", os.O_RDONLY | os.O_SYNC)
        m = mmap.mmap(fdm, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=0x480BD000)
        regs = {"IRQSTATUS": 0x818, "CTRL": 0x840, "COMPLEXIO_CFG1": 0x850, "COMPLEXIO1_IRQSTATUS": 0x854,
                "COMPLEXIO1_IRQENABLE": 0x860, "DBG_P": 0x868, "TIMING": 0x86c, "CTX_CTRL1_0": 0x870, "CTX_IRQSTATUS_0": 0x890}
        print(tag, " ".join("%s=%08x" % (k, struct.unpack_from("<I", m, o)[0]) for k, o in regs.items()))
    except OSError as e:
        print("devmem failed", e)

got = 0
time.sleep(1); dump_csi2("csi2@1s")
try:
    for n in range(N):
        r, _, _ = select.select([fd], [], [], 6)
        if not r:
            print("TIMEOUT: no frame in 6 s"); break
        b = bytearray(68); struct.pack_into("<II", b, 0, 0, CAP); struct.pack_into("<I", b, 48, MMAP)
        fcntl.ioctl(fd, DQBUF, b)
        idx, used, seq = struct.unpack_from("<I", b, 0)[0], struct.unpack_from("<I", b, 8)[0], struct.unpack_from("<I", b, 44)[0]
        print("frame", n, "index", idx, "bytes", used, "seq", seq)
        data = bufs[idx][:used]
        open("/root/frame%d.raw" % n, "wb").write(data); got += 1
        fcntl.ioctl(fd, QBUF, b)
finally:
    fcntl.ioctl(fd, STREAMOFF, struct.pack("<I", CAP)); os.close(fd)
print("frames", got)
