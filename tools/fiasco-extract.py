#!/usr/bin/env python3
"""List a Nokia FIASCO firmware file, or extract one image type from it.
   fiasco-extract.py main.bin [TYPE OUT]"""
import sys, struct
f = open(sys.argv[1], 'rb')
sig, hlen = struct.unpack('>BI', f.read(5)); assert sig == 0xb4, 'not a FIASCO file'
f.seek(5 + hlen)
while True:
    b = f.read(1)
    if not b or b != b'\x54': break
    n = f.read(1)[0]; assert f.read(5)[:2] == b'\x2e\x19' or True
    f.seek(-5, 1)
    head = f.read(2 + 3 + 2 + 12 + 4 + 4)
    assert head[:2] == b'\x2e\x19', head.hex()
    h = struct.unpack('>H', head[5:7])[0]; typ = head[7:19].split(b'\0')[0].decode()
    size = struct.unpack('>I', head[19:23])[0]
    for _ in range(n - 1):
        t, l = f.read(2); f.read(l)
    f.read(1)                                   # checksum
    off = f.tell()
    if len(sys.argv) == 2: print(typ, size, hex(off), n)
    elif typ == sys.argv[2]:
        d = f.read(size); x = 0
        for i in range(0, len(d) - 1, 2): x ^= d[i] << 8 | d[i+1]
        assert len(d) == size
        print(typ, size, 'hash', hex(h), 'computed', hex(x), hex((x >> 8) | (x & 255) << 8))
        open(sys.argv[3], 'wb').write(d); break
    f.seek(off + size)
