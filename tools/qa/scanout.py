import os,fcntl,struct,mmap,re,sys
def IOWR(nr,size): return (3<<30)|(size<<16)|(ord('d')<<8)|nr
fd=os.open('/dev/dri/card0',os.O_RDWR)
st=open('/sys/kernel/debug/dri/0/state').read()
m=re.search(r'plane\[32\].*?fb=(\d+)',st,re.S); fbid=int(m.group(1)); print('fb id',fbid,file=sys.stderr)
if fbid==0: sys.exit('no fb on plane')
b=bytearray(struct.pack('IIIIIII',fbid,0,0,0,0,0,0))
fcntl.ioctl(fd,IOWR(0xAD,28),b,True)
fb_id,w,h,pitch,bpp,depth,handle=struct.unpack('IIIIIII',bytes(b))
print('getfb',w,h,pitch,bpp,'handle',handle,file=sys.stderr)
p=bytearray(struct.pack('IIi',handle,os.O_RDWR|os.O_CLOEXEC,-1))
fcntl.ioctl(fd,IOWR(0x2d,12),p,True)
pfd=struct.unpack('IIi',bytes(p))[2]
mm=mmap.mmap(pfd,pitch*h,mmap.MAP_SHARED,mmap.PROT_READ)
sys.stdout.buffer.write(struct.pack('<III',w,h,pitch)+mm[:pitch*h])
