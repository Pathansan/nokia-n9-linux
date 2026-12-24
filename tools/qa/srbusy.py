import mmap,os,time,sys
fd=os.open("/dev/mem",os.O_RDWR|os.O_SYNC); M={}
def reg(a,v=None):
    b=a&~4095
    if b not in M: M[b]=memoryview(mmap.mmap(fd,4096,offset=b)).cast("I")
    if v is None: return M[b][(a&4095)//4]
    M[b][(a&4095)//4]=v
SR=0x480C9000; CM=0x48004C00
reg(SR&~4095 if 0 else CM)
def spin(s):
    t=time.monotonic()
    while time.monotonic()-t<s: pass
def sample():
    reg(CM,reg(CM)|1<<6); spin(.002)
    reg(SR,0); reg(SR+0x18,0); reg(SR,0x60<<12|1<<10|3|(0x1f4<<22)|1<<8); reg(SR,reg(SR)|1<<11); spin(.003)
    v=reg(SR+8)>>16; reg(SR,0); reg(CM,reg(CM)&~(1<<6)); return v
mv=lambda p: 1325+(p-1902)/2.67
print("busy 200ms after wake:",end=" "); time.sleep(.3); r=[]
for i in range(12): r.append(sample()); spin(.012)
print([f"{mv(x):.0f}" for x in r])
r=[]
for i in range(10): time.sleep(.03); r.append(sample())
print("5ms after a nap:",[f"{mv(x):.0f}" for x in r])
