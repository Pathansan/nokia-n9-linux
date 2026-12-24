import os,ctypes,fcntl,time,sys,struct,mmap,select
class M(ctypes.Structure): _fields_=[('a',ctypes.c_uint16),('f',ctypes.c_uint16),('l',ctypes.c_uint16),('b',ctypes.POINTER(ctypes.c_uint8))]
class D(ctypes.Structure): _fields_=[('m',ctypes.POINTER(M)),('n',ctypes.c_uint32)]
ii=os.open('/dev/i2c-1',os.O_RDWR)
def rd(reg):
    w=(ctypes.c_uint8*1)(reg); b=(ctypes.c_uint8*1)(); fcntl.ioctl(ii,0x0707,D((M*2)(M(0xe,0,1,w),M(0xe,1,1,b)),2)); return b[0]
def wr(reg,v): fcntl.ioctl(ii,0x0707,D((M*1)(M(0xe,0,2,(ctypes.c_uint8*2)(reg,v))),1))
dev=sys.argv[1]; W,H=640,480
S_FMT, REQBUFS, QUERYBUF, QBUF, DQBUF, STREAMON, STREAMOFF = 0xc0cc5605, 0xc0145608, 0xc0445609, 0xc044560f, 0xc0445611, 0x40045612, 0x40045613
fd=os.open(dev,os.O_RDWR); fmt=bytearray(204); struct.pack_into("<IIIIIIII",fmt,0,1,W,H,struct.unpack("<I",b'UYVY')[0],1,0,0,0); fcntl.ioctl(fd,S_FMT,fmt)
rb=bytearray(20); struct.pack_into("<III",rb,0,4,1,1); fcntl.ioctl(fd,REQBUFS,rb); bufs=[]
for i in range(4):
    b=bytearray(68); struct.pack_into("<II",b,0,i,1); struct.pack_into("<I",b,48,1); fcntl.ioctl(fd,QUERYBUF,b)
    bufs.append(mmap.mmap(fd,struct.unpack_from("<I",b,56)[0],offset=struct.unpack_from("<I",b,52)[0])); fcntl.ioctl(fd,QBUF,b)
fcntl.ioctl(fd,STREAMON,struct.pack("<I",1))
def frame():
    select.select([fd],[],[],4); b=bytearray(68); struct.pack_into("<II",b,0,0,1); struct.pack_into("<I",b,48,1); fcntl.ioctl(fd,DQBUF,b); i=struct.unpack_from("<I",b,0)[0]; d=bufs[i][:W*H*2]; fcntl.ioctl(fd,QBUF,b); return d
def sharp(d):
    s=0
    for y in range(100,380,8):
        r=d[y*1280+1+320:y*1280+321+640:2]; s+=sum((a-b)*(a-b) for a,b in zip(r,r[2:]))
    return s//1000
try:
    for _ in range(3): frame()
    print('lens regs',[hex(rd(r)) for r in range(0x13)])
    best=(0,0)
    for pos in list(range(0,1024,64))+[1023]:
        wr(4,pos&255); wr(3,pos>>8); wr(6,rd(6)|1)
        for _ in range(5): d=frame()
        s=sharp(d); print(pos,s,end=' | ')
        if s>best[0]: best=(s,pos); open('/tmp/af_best.yuv','wb').write(d)
    print('\nbest',best,'status',hex(rd(0x12)))
    wr(4,0); wr(3,0); wr(6,rd(6)|1); time.sleep(.1)
finally: fcntl.ioctl(fd,STREAMOFF,struct.pack("<I",1)); os.close(fd)
