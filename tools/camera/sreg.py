import os,ctypes,fcntl,time
class M(ctypes.Structure): _fields_=[('a',ctypes.c_uint16),('f',ctypes.c_uint16),('l',ctypes.c_uint16),('b',ctypes.POINTER(ctypes.c_uint8))]
class D(ctypes.Structure): _fields_=[('m',ctypes.POINTER(M)),('n',ctypes.c_uint32)]
i=os.open('/dev/i2c-1',os.O_RDWR)
def s(reg,n):
    w=(ctypes.c_uint8*2)(reg>>8,reg&255); b=(ctypes.c_uint8*n)(); fcntl.ioctl(i,0x0707,D((M*2)(M(0x10,0,2,w),M(0x10,1,n,b)),2)); return bytes(b).hex()
for k in ('0005:1','0100:1','0112:2','0200:6','0300:12','0340:16','0380:8','0400:6','0900:3','1700:16','1140:16','0820:4','1080:2','0005:1'):
    r,n=k.split(':'); print(r,s(int(r,16),int(n)),end=' ')
print()
