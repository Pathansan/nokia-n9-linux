import fcntl, mmap, os, select, struct, sys, time
dev,W,H,N,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]
fcc=(sys.argv[6] if len(sys.argv)>6 else 'UYVY').encode()
S_FMT, REQBUFS, QUERYBUF, QBUF, DQBUF, STREAMON, STREAMOFF = 0xc0cc5605, 0xc0145608, 0xc0445609, 0xc044560f, 0xc0445611, 0x40045612, 0x40045613
fd=os.open(dev,os.O_RDWR); fmt=bytearray(204); struct.pack_into("<IIIIIIII",fmt,0,1,W,H,struct.unpack("<I",fcc)[0],1,0,0,0); fcntl.ioctl(fd,S_FMT,fmt)
_,w,h,pf,fld,bpl,size=struct.unpack_from("<IIIIIII",fmt,0); print("fmt",w,h,bpl,size)
NB=4 if size<4e6 else 2
rb=bytearray(20); struct.pack_into("<III",rb,0,NB,1,1); fcntl.ioctl(fd,REQBUFS,rb); bufs=[]
for i in range(NB):
    b=bytearray(68); struct.pack_into("<II",b,0,i,1); struct.pack_into("<I",b,48,1); fcntl.ioctl(fd,QUERYBUF,b)
    bufs.append(mmap.mmap(fd,struct.unpack_from("<I",b,56)[0],mmap.MAP_SHARED,mmap.PROT_READ|mmap.PROT_WRITE,offset=struct.unpack_from("<I",b,52)[0])); fcntl.ioctl(fd,QBUF,b)
t=time.time(); fcntl.ioctl(fd,STREAMON,struct.pack("<I",1)); t1=time.time(); ts=[]
try:
    for n in range(N):
        if not select.select([fd],[],[],4)[0]: print("TIMEOUT"); break
        b=bytearray(68); struct.pack_into("<II",b,0,0,1); struct.pack_into("<I",b,48,1); fcntl.ioctl(fd,DQBUF,b); ts.append(time.time())
        i=struct.unpack_from("<I",b,0)[0]
        if n==N-1: open(out,"wb").write(bufs[i][:size])
        fcntl.ioctl(fd,QBUF,b)
finally: fcntl.ioctl(fd,STREAMOFF,struct.pack("<I",1)); os.close(fd)
if len(ts)>3: print("streamon %.2fs first %.2fs fps %.2f"%(t1-t,ts[0]-t,(len(ts)-2)/(ts[-1]-ts[1])))
