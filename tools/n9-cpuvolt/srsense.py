"""srsense.py [uV...]: on-die speed sensors (SmartReflex 1) against the factory targets, at the given VDD1 voltages"""
import mmap,os,struct,sys,time
fd=os.open("/dev/mem",os.O_RDWR|os.O_SYNC); M={}
def reg(a,v=None):
    b=a&~4095
    if b not in M: M[b]=mmap.mmap(fd,4096,offset=b)
    m=memoryview(M[b]).cast("I"); i=(a&4095)//4
    if v is None: return m[i]
    m[i]=v
SR=0x480C9000; CM=0x48004C00; PRM=0x48307200
old=reg(CM); reg(CM,old|1<<6); time.sleep(.01)
def tgt(n): return (1<<((n>>20&15)+8))/(n>>8&255 or 1),(1<<((n>>16&15)+8))/(n&255 or 1)
for name,a in (("300",0x384),("600",0x388),("800",0x390),("1000",0x380)):
    p,n=tgt(reg(0x48002000+a)); print(f"target {name} MHz: P {p:.0f} N {n:.0f}")
def bypass(uv):
    v=(-(-(uv-600000)//12500))<<16|0x12; reg(PRM+0x3c,v); reg(PRM+0x3c,v|1<<24); t=time.time()
    while reg(PRM+0x3c)>>24&1 and time.time()-t<.1: pass
    time.sleep(.003)
def sense():
    reg(SR+0,0); reg(SR+0x18,0)
    c=0x60<<12|1<<10|3; reg(SR+0,c|(0x1f4&0x3ff)<<22|1<<8); reg(SR+0,reg(SR)|1<<11); time.sleep(.05)
    L=[reg(SR+8) for _ in range(20) if not time.sleep(.004)]; reg(SR+0,0)
    p=[x>>16 for x in L]; n=[x&0xffff for x in L]; return f"P {sum(p)/20:.0f} ({min(p)}-{max(p)}) N {sum(n)/20:.0f} ({min(n)}-{max(n)})"
print("now",sense())
for u in map(int,sys.argv[1:]): bypass(u); print(u,sense())
reg(CM,old)
