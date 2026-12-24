G=$(ls -d /sys/bus/platform/devices/49054000.gpio); echo "gpio4 $(cat $G/power/runtime_status)"; echo on > $G/power/control; cat $G/power/runtime_status
(/root/n9-cam-test.sh 1 > /tmp/ct.log 2>&1 &) ; sleep 3
python3 -u -I - <<'P'
import mmap,os,ctypes,time,collections
f=os.open('/dev/mem',os.O_RDWR|os.O_SYNC)
def mp(a): return mmap.mmap(f,4096,mmap.MAP_SHARED,mmap.PROT_READ|mmap.PROT_WRITE,offset=a)
c=mp(0x48002000); g=mp(0x49054000)
din=ctypes.c_uint32.from_buffer(g,0x38); oe=ctypes.c_uint32.from_buffer(g,0x34)
phy=ctypes.c_uint32.from_buffer(c,0x560)
pads={'C:d2':(0x11a,101),'C:d3':(0x11c,102),'P1:d6':(0x122,105),'P1:d7':(0x124,106),'P1:d8':(0x126,107),'P1:d9':(0x128,108),'d0(dx2)':(0x116,99),'d1(dy2)':(0x118,100),'dx0':(0x134,112),'dy0':(0x136,113),'dx1':(0x138,114),'dy1':(0x13a,115)}
R={n:ctypes.c_uint16.from_buffer(c,o) for n,(o,_) in pads.items()}
old={n:r.value for n,r in R.items()}; op=phy.value
print('old',{n:hex(v) for n,v in old.items()},'phy',hex(op),'oe',hex(oe.value))
class M(ctypes.Structure): _fields_=[('a',ctypes.c_uint16),('f',ctypes.c_uint16),('l',ctypes.c_uint16),('b',ctypes.POINTER(ctypes.c_uint8))]
class D(ctypes.Structure): _fields_=[('m',ctypes.POINTER(M)),('n',ctypes.c_uint32)]
import fcntl
ii=os.open('/dev/i2c-1',os.O_RDWR)
def wr(*b):
    w=(ctypes.c_uint8*len(b))(*b); fcntl.ioctl(ii,0x0707,D((M*1)(M(0x10,0,len(b),w)),1))
def run(label):
    time.sleep(.02); c1=collections.Counter(); tr=collections.Counter(); last=None
    t=time.time()
    while time.time()-t<0.5:
        for _ in range(2000):
            v=din.value; c1[v]+=1 if False else 1
    print({hex(k):n for k,n in c1.most_common(5)}); tot=sum(c1.values()); print(label,tot,'samples; high% :',{n:round(100*sum(k for v,k in c1.items() if v>>(b-96)&1)/tot,2) for n,(_,b) in pads.items()})
try:
    for st in ('streaming','standby'):
        if st=='standby': wr(1,6,0); wr(1,0,0)
        if st=='streaming2': wr(1,0,1)
        time.sleep(.3)
        for pm in (0,0xf,0x8):
            phy.value=pm
            for nm,v in (("pulldown",0x10c),("nopull",0x104)):
                for r in R.values(): r.value=v
                run(f'din {din.value:08x} {st} phy{phy.value:x} {nm} rb{R["dx0"].value:x}')
finally:
    for n,r in R.items(): r.value=old[n]
    phy.value=op
P
echo auto > $G/power/control; sleep 5
echo === sensor off; python3 -u -I - <<'P'
import subprocess;print(subprocess.getoutput("grep -E 'vaux[23] ' /sys/kernel/debug/regulator/regulator_summary"))
P
